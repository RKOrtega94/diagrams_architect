#!/usr/bin/env python3
"""Draw the dependencies between the packages of a code graph.

It reads the CSV reports that build_graph.py writes; it does not run Java.
See references/package-diagrams.md.
"""

import argparse
import json
import os
import sys
from collections import Counter
from dataclasses import dataclass
from fnmatch import fnmatchcase
from pathlib import Path

from build_graph import read_rows, render_table, report_path
from generate_project_structure import (
    MERMAID_MAX_CHARACTERS,
    MERMAID_MAX_EDGES,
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

REPORTS = {
    "Types": ("Type",),
    "TypeLinks": ("Source", "Target"),
}
ALL_FORMATS = ("mmd", "md")


@dataclass(frozen=True)
class PackageMap:
    prefix: str
    classes: dict[str, int]  # drawn package: number of outer classes
    links: dict[tuple[str, str], list[tuple[str, str]]]  # pairs of classes
    omitted: tuple[str, ...]
    outside: int


def outer_class(name: str) -> str:
    return name.split("$")[0]


def package_of(name: str) -> str:
    return outer_class(name).rpartition(".")[0]


def is_below(package: str, prefix: str) -> bool:
    return not prefix or package == prefix or package.startswith(f"{prefix}.")


def select_prefix(packages: set[str], wanted: str | None) -> str:
    """Return the package to draw: the wanted one or the longest common one."""
    if wanted is None:
        common = os.path.commonprefix([package.split(".") for package in packages])
        return ".".join(common)
    if any(is_below(package, wanted) for package in packages):
        return wanted
    shared = {name: len(os.path.commonprefix([name, wanted])) for name in packages}
    near = sorted((name for name in packages if shared[name]), key=lambda n: (-shared[n], n))
    hint = f" Similar packages: {', '.join(near[:5])}." if near else ""
    raise ValueError(f"no types in package '{wanted}'.{hint}")


def group_of(package: str, prefix: str, depth: int) -> str:
    size = len(prefix.split(".")) if prefix else 0
    return ".".join(package.split(".")[: size + depth])


def load_package_map(
    graph_dir: Path, wanted: str | None, depth: int, exclude: list[str]
) -> PackageMap:
    rows = {name: read_rows(graph_dir, name, columns) for name, columns in REPORTS.items()}
    types = {row["Type"] for row in rows["Types"]}
    if not types:
        raise RuntimeError(f"no types in {graph_dir}.")
    prefix = select_prefix({package_of(name) for name in types}, wanted)
    groups: dict[str, str] = {}
    outside = set()
    for name in types:
        if is_below(package_of(name), prefix):
            groups[outer_class(name)] = group_of(package_of(name), prefix, depth)
        else:
            outside.add(outer_class(name))
    omitted = {g for g in groups.values() if any(fnmatchcase(g, p) for p in exclude)}
    groups = {name: group for name, group in groups.items() if group not in omitted}
    if not groups:
        raise RuntimeError("no packages to draw; check --exclude.")
    pairs = sorted(
        {
            (outer_class(row["Source"]), outer_class(row["Target"]))
            for row in rows["TypeLinks"]
            if row["Source"] in types and row["Target"] in types
        }
    )
    links: dict[tuple[str, str], list[tuple[str, str]]] = {}
    for source, target in pairs:
        key = groups.get(source), groups.get(target)
        if None not in key and key[0] != key[1]:
            links.setdefault(key, []).append((source, target))
    return PackageMap(
        prefix,
        dict(sorted(Counter(groups.values()).items())),
        dict(sorted(links.items())),
        tuple(sorted(omitted)),
        len(outside),
    )


def flow_text(text: str) -> str:
    # A flowchart reads "_", "*" and "~" as they are; package names have no "$".
    return mermaid_label(display_text(text))


def title_of(package_map: PackageMap, texts: dict[str, str]) -> str:
    name = display_text(package_map.prefix or "*")
    return texts["packages_title"].replace("{name}", name)


def node_name(package: str, prefix: str) -> str:
    if prefix and package != prefix:
        return package.removeprefix(f"{prefix}.")
    return package or "."


def render_mermaid(package_map: PackageMap, texts: dict[str, str]) -> str:
    ids = {package: f"p{i}" for i, package in enumerate(package_map.classes)}
    # Without arrows, "TB" would draw one long row.
    direction = "TB" if package_map.links else "LR"
    lines = [
        "---",
        f"title: {json.dumps(title_of(package_map, texts), ensure_ascii=False)}",
        "config:",
        "  look: classic",
        # The default layout of 12.4.1 loses the head of the arrows of a cycle.
        "  layout: dagre",
        "---",
        f"flowchart {direction}",
    ]
    indent = "    " if package_map.prefix else "  "
    if package_map.prefix:
        lines.append(f'  subgraph root["{flow_text(package_map.prefix)}"]')
        lines.append(f"    direction {direction}")
    for package, count in package_map.classes.items():
        name = flow_text(node_name(package, package_map.prefix))
        classes = f"{flow_text(texts['count_classes'])}: {count}"
        lines.append(f'{indent}{ids[package]}["{name}<br/>{classes}"]')
    if package_map.prefix:
        lines.append("  end")
    lines.extend(
        f'  {ids[source]} -.->|"{len(pairs)}"| {ids[target]}'
        for (source, target), pairs in package_map.links.items()
    )
    return "\n".join(lines) + "\n"


def render_markdown(package_map: PackageMap, texts: dict[str, str]) -> str:
    sections = [
        f"# {table_cell(title_of(package_map, texts))}",
        f"```mermaid\n{render_mermaid(package_map, texts)}```",
        table_cell(texts["packages_note"]),
    ]
    if package_map.omitted:
        names = display_text(", ".join(package_map.omitted))
        sections.append(table_cell(texts["packages_omitted"].replace("{names}", names)))
    if package_map.outside:
        count = str(package_map.outside)
        sections.append(table_cell(texts["packages_outside"].replace("{count}", count)))
    if not package_map.links:
        sections.append(table_cell(texts["packages_none"]))
    else:
        columns = ("column_package", "column_depends_on", "count_dependencies", "column_example")
        rows = [
            [source, target, str(len(pairs)), " -> ".join(pairs[0])]
            for (source, target), pairs in package_map.links.items()
        ]
        rows = [[display_text(cell) for cell in row] for row in rows]
        sections.append(render_table([texts[column] for column in columns], rows))
    return "\n\n".join(sections) + "\n"


def check_size(edges: int, diagram: str) -> None:
    if edges > MERMAID_MAX_EDGES or len(diagram) > MERMAID_MAX_CHARACTERS:
        raise RuntimeError(
            f"{edges} arrows and {len(diagram)} characters; Mermaid 12.4.1 draws at "
            f"most {MERMAID_MAX_EDGES} and {MERMAID_MAX_CHARACTERS} by default. Lower "
            "--depth, narrow --package or use --exclude."
        )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Draw the dependencies between the packages of a code graph."
    )
    parser.add_argument(
        "--graph", required=True, help="Graph directory written by build_graph.py."
    )
    parser.add_argument(
        "--output",
        default="package-dependencies",
        help="Output path without extension, or an output filename, relative to the "
        "current directory.",
    )
    parser.add_argument("--format", default="all", choices=("all", *ALL_FORMATS))
    parser.add_argument(
        "--lang",
        default=None,
        help="Language of the fixed texts. Defaults to the one in assets/locales.json.",
    )
    parser.add_argument(
        "--package",
        help="Draw this package and those below it. Default: the longest package "
        "common to all types.",
    )
    parser.add_argument(
        "--depth", type=int, default=1, help="Package levels below --package."
    )
    parser.add_argument(
        "--exclude",
        action="append",
        default=[],
        help="Pattern of grouped package names to leave out, such as '*.util'. "
        "Repeatable.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        graph_dir = resolve_argument(args.graph, "--graph")
        check_output(args.output)
        texts = load_texts(args.lang)
        if args.depth < 1:
            raise ValueError("--depth must be at least 1.")
        if not all(report_path(graph_dir, name).is_file() for name in REPORTS):
            raise ValueError(f"no type reports in {graph_dir}. Run build_graph.py again.")
        package_map = load_package_map(graph_dir, args.package, args.depth, args.exclude)
    except ValueError as exc:
        print(f"Error: {display_text(str(exc))}", file=sys.stderr)
        return 2
    except RuntimeError as exc:
        print(f"Error while generating diagram: {display_text(str(exc))}", file=sys.stderr)
        return 1

    try:
        diagram = render_mermaid(package_map, texts)
        check_size(len(package_map.links), diagram)
        output_path = safe_output(args.output, Path.cwd())
        formats = ALL_FORMATS if args.format == "all" else (args.format,)
        refuse_links(add_extension(output_path, name) for name in formats)
        for name in formats:
            text = diagram if name == "mmd" else render_markdown(package_map, texts)
            output_file = add_extension(output_path, name)
            output_file.write_text(text, encoding="utf-8")
            print(f"Generated diagram: {display_text(str(output_file))}")
    except (OSError, RuntimeError) as exc:
        print(f"Error while generating diagram: {display_text(str(exc))}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
