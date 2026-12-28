#!/usr/bin/env python3
"""Build a code graph with jQAssistant and draw its module dependencies.

jQAssistant scans compiled Java and Kotlin classes into an embedded Neo4j
database. The rules in assets/graph-rules add the links it does not create and
write the CSV reports that this script draws. See references/code-graph.md.
"""

import argparse
import csv
import json
import os
import shutil
import subprocess
import sys
from collections import Counter
from dataclasses import dataclass
from fnmatch import fnmatch
from pathlib import Path

from generate_project_structure import (
    add_extension,
    check_output,
    display_text,
    load_texts,
    mermaid_label,
    refuse_links,
    resolve_argument,
    safe_output,
    table_cell,
)

RULES_DIR = Path(__file__).resolve().parent.parent / "assets" / "graph-rules"
REPORTS = ("Modules", "ModuleDependencies", "ModuleSystems")
# Not read by this script, so --skip-scan also draws a graph built without them.
CLASS_REPORTS = ("Types", "Members", "TypeLinks")
REPORT_DIR = Path("jqassistant") / "report" / "csv"
CONFIG_FILE = "build-graph.jqassistant.yml"
BUILD_DIRS = ("build", "target")
SKIPPED_DIRS = {"node_modules", "venv"}
ALL_FORMATS = ("mmd", "md")
COUNTS = ("classes", "routes", "tables", "tasks")
MERMAID_STYLES = (
    "classDef module fill:#dbe9f6,color:#000,stroke:#000",
    "classDef external fill:#e6e6e6,color:#000,stroke:#000",
)


@dataclass(frozen=True)
class Link:
    source: str
    target: str
    count: int
    example: str


@dataclass(frozen=True)
class ModuleMap:
    name: str
    modules: dict[str, Counter]
    dependencies: tuple[Link, ...]
    systems: tuple[Link, ...]
    omitted: tuple[str, ...]


def has_classes(directory: Path) -> bool:
    return next(directory.rglob("*.class"), None) is not None


def find_class_dirs(root: Path) -> tuple[list[Path], list[Path]]:
    """Return the main class directories to scan and those left out.

    Build directories with classes in an unknown layout, such as Android
    application modules, are left out. A Kotlin Multiplatform module compiles the same classes once per target, so
    only the target with most classes is scanned.
    """
    found: list[Path] = []
    skipped: list[Path] = []
    unknown: list[Path] = []
    real_root = Path(os.path.realpath(root))

    def scannable(directory: Path) -> bool:
        # A link in the project must not make the scan read outside of it.
        inside = Path(os.path.realpath(directory)).is_relative_to(real_root)
        if not has_classes(directory):
            return False
        if not inside:
            print(
                f"Warning: classes not scanned in {display_text(str(directory))}: "
                "a link leads outside --root. Use --classes to choose.",
                file=sys.stderr,
            )
        return inside

    for current, directories, _ in os.walk(root):
        path = Path(current)
        if path.name in BUILD_DIRS:
            main_dirs = [
                candidate
                for candidate in (
                    [path / "classes"]
                    if path.name == "target"
                    else sorted(path.glob("classes/*/main"))
                )
                if scannable(candidate)
            ]
            targets = sorted(
                filter(scannable, path.glob("classes/kotlin/*/main")),
                key=lambda target: -sum(1 for _ in target.rglob("*.class")),
            )
            if main_dirs or targets:
                directories.clear()
                found.extend([*main_dirs, *targets[:1]])
                skipped.extend(targets[1:])
                continue
            # Keep walking: a module can also be named "build" or "target".
            if has_classes(path):
                unknown.append(path)
        directories[:] = sorted(
            name
            for name in directories
            if not name.startswith(".") and name not in SKIPPED_DIRS
        )
    skipped.extend(
        path
        for path in unknown
        if not any(directory.is_relative_to(path) for directory in found)
    )
    return found, skipped


def module_name(class_dir: Path, root: Path, depth: int) -> str:
    """Name a class directory after the part of its path before the build output."""
    try:
        parts = class_dir.relative_to(root).parts
    except ValueError:
        return str(class_dir)
    builds = [i for i, part in enumerate(parts) if part in BUILD_DIRS]
    outputs = [i for i in builds if parts[i + 1 : i + 2] == ("classes",)]
    end = (outputs or builds or [len(parts)])[0]
    return "/".join(parts[:end][: depth or None]) or root.name


def run_jqassistant(executable: str, graph_dir: Path, *args: str) -> None:
    result = subprocess.run(
        [executable, *args],
        cwd=graph_dir,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        # jQAssistant writes the reports in the default charset of the JVM.
        env={
            **os.environ,
            "JAVA_TOOL_OPTIONS": f"{os.environ.get('JAVA_TOOL_OPTIONS', '')} "
            "-Dfile.encoding=UTF-8",
        },
    )
    if result.returncode != 0:
        output = (result.stdout + result.stderr).strip().splitlines()
        errors = [line for line in output if "ERROR" in line] or output
        raise RuntimeError(f"jQAssistant {args[0]} failed: " + "\n".join(errors[-5:]))


def printable(message: str) -> str:
    """display_text() for a message of several lines."""
    return "\n".join(map(display_text, message.split("\n")))


def build_graph(jqassistant: str, graph_dir: Path, class_dirs: list[Path]) -> None:
    executable = shutil.which(jqassistant)
    if executable is None:
        raise RuntimeError(
            f"Missing jQAssistant executable '{jqassistant}'. Install the command line "
            "distribution (https://jqassistant.org) and pass its path with --jqassistant."
        )
    store = graph_dir / "jqassistant" / "store"
    if store.exists():
        if not (graph_dir / CONFIG_FILE).is_file():
            raise RuntimeError(
                f"{store} was not created by this script. Choose another --graph."
            )
        # A scan does not empty the store, and rules already applied do not run again.
        shutil.rmtree(store)
    graph_dir.mkdir(parents=True, exist_ok=True)
    # A failed run must not leave the reports of an earlier one behind.
    for report in (*REPORTS, *CLASS_REPORTS):
        report_path(graph_dir, report).unlink(missing_ok=True)
    # Paths go in a file because Windows limits and reinterprets command lines.
    files = [f"java:classpath::{directory.as_posix()}" for directory in class_dirs]
    config = {
        "scan": {"include": {"files": files}},
        "analyze": {
            "rule": {"directory": RULES_DIR.as_posix()},
            "groups": ["graph:Default"],
            # The HTML copy of the reports takes minutes and nothing reads it.
            "report": {"properties": {"xml.report.transform-to-html": "false"}},
        },
    }
    # JSON is valid YAML.
    (graph_dir / CONFIG_FILE).write_text(
        json.dumps({"jqassistant": config}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    for task in ("scan", "analyze"):
        run_jqassistant(
            os.path.abspath(executable),
            graph_dir,
            task,
            "-configurationLocations",
            CONFIG_FILE,
        )


def check_graph_links(graph_dir: Path) -> None:
    """Refuse links where this script or jQAssistant writes or deletes."""
    state = graph_dir / "jqassistant"
    refuse_links([graph_dir / CONFIG_FILE, state])
    for current, directories, files in os.walk(state):
        refuse_links(Path(current, name) for name in (*directories, *files))


def report_path(graph_dir: Path, report: str) -> Path:
    return graph_dir / REPORT_DIR / f"graph_{report}.csv"


def read_report(graph_dir: Path, report: str) -> list[dict[str, str]]:
    with report_path(graph_dir, report).open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def read_rows(
    graph_dir: Path, report: str, columns: tuple[str, ...]
) -> list[dict[str, str]]:
    """Return a report with the expected columns, or raise RuntimeError."""
    path = report_path(graph_dir, report)
    try:
        with path.open(encoding="utf-8", newline="") as file:
            reader = csv.DictReader(file)
            fieldnames, rows = reader.fieldnames or (), list(reader)
        if not set(columns) <= set(fieldnames) or any(
            row[column] is None for row in rows for column in columns
        ):
            raise ValueError(f"expected the columns {', '.join(columns)}")
    except (OSError, ValueError, csv.Error) as exc:
        raise RuntimeError(f"cannot read {path}: {exc}") from exc
    return rows


def merge_links(rows: list[tuple[str, str, int, str]]) -> tuple[Link, ...]:
    counts: Counter = Counter()
    examples: dict[tuple[str, str], str] = {}
    for source, target, count, example in rows:
        counts[source, target] += count
        examples.setdefault((source, target), example)
    return tuple(
        Link(source, target, count, examples[source, target])
        for (source, target), count in sorted(counts.items())
    )


def load_module_map(
    graph_dir: Path, root: Path, depth: int, exclude: list[str]
) -> ModuleMap:
    def name(artifact: str) -> str:
        return module_name(Path(artifact), root, depth)

    modules: dict[str, Counter] = {}
    for row in read_report(graph_dir, "Modules"):
        modules.setdefault(name(row["Artifact"]), Counter()).update(
            {count: int(row[count.capitalize()]) for count in COUNTS}
        )
    dependencies = merge_links(
        [
            (name(r["Source"]), name(r["Target"]), int(r["Dependencies"]), r["Example"])
            for r in read_report(graph_dir, "ModuleDependencies")
            if name(r["Source"]) != name(r["Target"])
        ]
    )
    systems = merge_links(
        [
            (name(r["Artifact"]), r["System"], int(r["Methods"]), r["Example"])
            for r in read_report(graph_dir, "ModuleSystems")
        ]
    )
    omitted = {
        module for module in modules if any(fnmatch(module, p) for p in exclude)
    }
    if omitted == set(modules):
        raise RuntimeError("no modules to draw; check --exclude and --graph.")
    return ModuleMap(
        root.name,
        {module: modules[module] for module in sorted(modules.keys() - omitted)},
        tuple(link for link in dependencies if not {link.source, link.target} & omitted),
        tuple(link for link in systems if link.source not in omitted),
        tuple(sorted(omitted)),
    )


def render_mermaid(module_map: ModuleMap, texts: dict[str, str]) -> str:
    modules = {name: f"m{i}" for i, name in enumerate(module_map.modules)}
    names = sorted({link.target for link in module_map.systems})
    systems = {name: f"s{i}" for i, name in enumerate(names)}
    lines = ["flowchart LR"]
    for name, node_id in modules.items():
        counts = module_map.modules[name]
        label = "<br/>".join(
            [mermaid_label(name)]
            + [
                f"{mermaid_label(texts[f'count_{count}'])}: {counts[count]}"
                for count in COUNTS
                if counts[count]
            ]
        )
        lines.append(f'  {node_id}["{label}"]:::module')
    for name, node_id in systems.items():
        lines.append(f'  {node_id}(["{mermaid_label(name)}"]):::external')
    for link in module_map.dependencies:
        lines.append(
            f'  {modules[link.source]} -->|"{link.count}"| {modules[link.target]}'
        )
    for link in module_map.systems:
        lines.append(f"  {modules[link.source]} --> {systems[link.target]}")
    lines.extend(f"  {style}" for style in MERMAID_STYLES)
    return "\n".join(lines) + "\n"


def render_table(columns: list[str], rows: list[list[str]]) -> str:
    return "\n".join(
        "| " + " | ".join(table_cell(cell) for cell in row) + " |"
        for row in [columns, ["---"] * len(columns), *rows]
    )


def render_links(links: tuple[Link, ...], columns: list[str]) -> str:
    return render_table(
        columns,
        [[link.source, link.target, str(link.count), link.example] for link in links],
    )


def render_markdown(module_map: ModuleMap, texts: dict[str, str]) -> str:
    omitted = ", ".join(module_map.omitted)
    title = texts["modules_title"].replace("{name}", module_map.name)
    sections = [
        f"# {table_cell(title)}",
        f"```mermaid\n{render_mermaid(module_map, texts)}```",
        table_cell(texts["modules_note"]),
        *(
            [table_cell(texts["modules_omitted"].replace("{names}", omitted))]
            if omitted
            else []
        ),
        f"## {table_cell(texts['modules_heading'])}",
        render_table(
            [texts["column_module"], *(texts[f"count_{count}"] for count in COUNTS)],
            [
                [name, *(str(counts[count]) for count in COUNTS)]
                for name, counts in module_map.modules.items()
            ],
        ),
    ]
    for heading, links, columns in (
        (
            "dependencies_heading",
            module_map.dependencies,
            ("column_module", "column_depends_on", "count_dependencies"),
        ),
        (
            "systems_heading",
            module_map.systems,
            ("column_module", "type_external", "count_methods"),
        ),
    ):
        if links:
            header = [texts[column] for column in (*columns, "column_example")]
            sections += [f"## {table_cell(texts[heading])}", render_links(links, header)]
    return "\n\n".join(sections) + "\n"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build a code graph from compiled Java and Kotlin classes and "
        "draw its module dependencies."
    )
    parser.add_argument("--root", default=".", help="Root of the compiled project.")
    parser.add_argument(
        "--graph",
        required=True,
        help="Directory for the graph database. Its previous graph is replaced.",
    )
    parser.add_argument(
        "--output",
        default="module-dependencies",
        help="Output path without extension, or an output filename, relative to the "
        "current directory. Only a final format extension is removed; other dots stay "
        "in the name.",
    )
    parser.add_argument("--format", default="all", choices=("all", *ALL_FORMATS))
    parser.add_argument(
        "--classes",
        action="append",
        help="Class directory to scan, relative to --root. Repeatable. Replaces the "
        "search for Gradle and Maven output.",
    )
    parser.add_argument(
        "--module-depth",
        type=int,
        default=0,
        help="Group modules by this many path components. 0 keeps the full path.",
    )
    parser.add_argument(
        "--exclude",
        action="append",
        default=[],
        help="Pattern of grouped module names to leave out, such as 'libs/*'. "
        "Repeatable. The Markdown report lists the omitted modules.",
    )
    parser.add_argument(
        "--skip-scan",
        action="store_true",
        help="Draw the graph already in --graph instead of scanning again.",
    )
    parser.add_argument(
        "--jqassistant", default="jqassistant", help="jQAssistant executable."
    )
    parser.add_argument(
        "--lang",
        default=None,
        help="Language of the fixed texts. Defaults to the one in assets/locales.json.",
    )
    return parser.parse_args()


def select_class_dirs(root: Path, classes: list[str] | None) -> list[Path]:
    """Return the class directories to scan, or raise ValueError."""
    if classes:
        class_dirs = [
            resolve_argument(str(root / directory), "--classes")
            for directory in classes
        ]
        for directory in class_dirs:
            if not has_classes(directory):
                raise ValueError(f"no compiled classes in {directory}.")
    else:
        class_dirs, skipped = find_class_dirs(root)
        for directory in skipped:
            print(
                f"Warning: classes not scanned in {display_text(str(directory))} (unknown layout, or another "
                "target has more classes). Use --classes to choose.",
                file=sys.stderr,
            )
    if not class_dirs:
        raise ValueError(f"no compiled classes under {root}. Compile the project first.")
    if any("," in str(directory) for directory in class_dirs):
        raise ValueError("jQAssistant cannot scan paths that contain a comma.")
    return class_dirs


def main() -> int:
    args = parse_args()
    try:
        root = resolve_argument(args.root, "--root")
        graph_dir = resolve_argument(args.graph, "--graph")
        check_output(args.output)
        texts = load_texts(args.lang)
        if not root.is_dir():
            raise ValueError(f"--root is not a directory: {root}")
        if args.module_depth < 0:
            raise ValueError("--module-depth cannot be negative.")
        if not args.skip_scan:
            class_dirs = select_class_dirs(root, args.classes)
        elif not all(report_path(graph_dir, report).is_file() for report in REPORTS):
            raise ValueError(f"no graph in {graph_dir}. Run without --skip-scan first.")
    except ValueError as exc:
        print(f"Error: {printable(str(exc))}", file=sys.stderr)
        return 2

    try:
        # Before the scan, so that a refused path leaves everything as it was.
        output_path = safe_output(args.output, Path.cwd())
        formats = ALL_FORMATS if args.format == "all" else (args.format,)
        refuse_links(add_extension(output_path, name) for name in formats)
        if not args.skip_scan:
            check_graph_links(graph_dir)
            print(f"Scanning {len(class_dirs)} class directories; it can take minutes.")
            build_graph(args.jqassistant, graph_dir, class_dirs)
        elif not any(
            Path(row["Artifact"]).is_relative_to(root)
            for row in read_report(graph_dir, "Modules")
        ):
            raise RuntimeError(f"the graph has no classes of --root {root}.")
        module_map = load_module_map(graph_dir, root, args.module_depth, args.exclude)
        for output_format in formats:
            render = render_mermaid if output_format == "mmd" else render_markdown
            output_file = add_extension(output_path, output_format)
            output_file.write_text(render(module_map, texts), encoding="utf-8")
            print(f"Generated diagram: {display_text(str(output_file))}")
    except (OSError, RuntimeError, ValueError, KeyError) as exc:
        print(f"Error while building graph: {printable(str(exc))}", file=sys.stderr)
        return 1
    print(f"Graph: {display_text(str(graph_dir))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
