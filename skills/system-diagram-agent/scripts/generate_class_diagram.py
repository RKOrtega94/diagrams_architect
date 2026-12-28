#!/usr/bin/env python3
"""Draw the class diagram of chosen packages or classes of a code graph.

It reads the CSV reports that build_graph.py writes; it does not run Java.
See references/class-diagrams.md.
"""

import argparse
import json
import re
import sys
from collections import Counter
from dataclasses import dataclass
from difflib import get_close_matches
from pathlib import Path

from build_graph import read_rows, render_table, report_path
from generate_package_diagram import package_of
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
    "Types": ("Type", "Kind", "Abstract"),
    "Members": ("Type", "Kind", "Name", "Signature", "Visibility", "Static"),
    "TypeLinks": ("Source", "Kind", "Name", "Target", "Container"),
}
ALL_FORMATS = ("mmd", "md")
# "Outer$1", "Outer$1Local" and the classes of Kotlin lambdas.
ANONYMOUS = re.compile(r"\$\d")
# The reference recommends splitting a class diagram above this many types.
RECOMMENDED_TYPES = 15
COLLECTIONS = ("java.util.Collection", "java.util.List", "java.util.Set")
VISIBILITY = {"public": "+", "private": "-", "protected": "#", "default": "~"}
STEREOTYPES = {
    "interface": "interface",
    "enum": "enumeration",
    "record": "record",
    "annotation": "annotation",
}
SHAPES = {"extends": "<|--", "implements": "..|>", "association": "-->"}


@dataclass(frozen=True)
class Link:
    source: str
    target: str
    kind: str  # a key of SHAPES
    field: str = ""
    many: bool = False
    container: str = ""


@dataclass(frozen=True)
class ClassDiagram:
    subject: str
    types: dict[str, list[str]]  # type name: lines of its body
    links: tuple[Link, ...]


def is_generated(name: str) -> bool:
    """Anonymous and local types, and generated ones such as "Order$$serializer"."""
    return bool(ANONYMOUS.search(name)) or "$$" in name


def is_mangled(name: str) -> bool:
    return "$" in name or "-" in name


def short_name(name: str) -> str:
    return name.rpartition(".")[2].replace("$", ".")


def class_text(text: str) -> str:
    """Escape a name of a classDiagram, where Mermaid reads Markdown in members."""
    # An "_" inside a word is not emphasis; keeping it leaves names readable.
    label = mermaid_label(display_text(text))
    label = re.sub(r"(?<![^\W_])_|_(?![^\W_])", "#95;", label)
    # "~x~" is a generic and "()" turns an attribute into an operation.
    for char in "*~()":
        label = label.replace(char, f"#{ord(char)};")
    return label


def similar(wanted: str, names: set[str]) -> str:
    near = get_close_matches(wanted, sorted(names), 5)
    return f" Similar: {', '.join(near)}." if near else ""


def select_types(
    types: set[str], packages: list[str], classes: list[str]
) -> tuple[set[str], set[str]]:
    """Return the types to draw with members, and those asked for by --class."""
    selected: set[str] = set()
    for package in packages:
        found = {name for name in types if package_of(name) == package}
        if not found:
            hint = similar(package, {package_of(name) for name in types})
            raise ValueError(f"no types declared in package '{package}'.{hint}")
        selected |= found
    by_class: set[str] = set()
    for wanted in classes:
        found = {n for n in types if n == wanted or n.startswith(f"{wanted}$")}
        if wanted not in found:
            raise ValueError(f"no type '{wanted}'.{similar(wanted, types)}")
        by_class |= found
    return selected | by_class, by_class


def is_companion(name: str, kind: str) -> bool:
    """The field that Kotlin adds to hold a "companion object"."""
    return name == "Companion" and kind.endswith("$Companion")


def type_links(
    rows: list[dict[str, str]],
    selected: set[str],
    interfaces: set[str],
    arrays: set[tuple[str, str]],
) -> list[Link]:
    """Return the links that leave the selected types."""
    links = []
    for row in rows:
        source, target, kind, name = (row[k] for k in ("Source", "Target", "Kind", "Name"))
        if source not in selected or is_generated(target) or is_mangled(name):
            continue
        if is_companion(name, target):
            continue
        # In bytecode an interface "implements" the interface that it extends.
        if kind == "implements" and source in interfaces:
            kind = "extends"
        if kind in ("extends", "implements"):
            links.append(Link(source, target, kind))
        elif kind == "field":
            many = (source, name) in arrays
            links.append(Link(source, target, "association", name, many))
        elif kind == "argument":
            collection = row["Container"] in COLLECTIONS
            many = collection or (source, name) in arrays
            container = "" if collection else short_name(row["Container"])
            links.append(Link(source, target, "association", name, many, container))
    return links


def is_record_accessor(row: dict[str, str], fields: set[tuple[str, str]]) -> bool:
    returned = row["Signature"].split(" ", 1)[0]
    return row["Signature"].endswith("()") and (row["Name"], returned) in fields


def is_omitted(row: dict[str, str], kind: str, own: list[dict[str, str]]) -> bool:
    """Say whether a method is one that the compiler or the language adds."""
    name = row["Name"]
    returned, _, params = row["Signature"].partition("(")
    params = params.rstrip(")")
    if name.startswith("get") and is_companion("Companion", returned.split(" ", 1)[0]):
        return True
    if (name, params) in (("equals", "java.lang.Object"), ("hashCode", ""), ("toString", "")):
        return True
    if kind == "enum" and (name, params) in (("values", ""), ("valueOf", "java.lang.String")):
        return True
    if kind == "record":
        fields = {
            (r["Name"], r["Signature"].split(" ", 1)[0])
            for r in own
            if r["Kind"] == "field" and r["Static"] != "true"
        }
        if is_record_accessor(row, fields):
            return True
    if re.fullmatch(r"component\d+", name) and not params:
        return True
    # Only a Kotlin data class, which has "component1", gets a generated "copy".
    return name == "copy" and any(r["Name"] == "component1" for r in own)


def attribute_line(row: dict[str, str]) -> str:
    static = "$" if row["Static"] == "true" else ""
    kind = class_text(short_name(row["Signature"].split(" ", 1)[0]))
    mark = VISIBILITY.get(row["Visibility"], "~")
    return f"{mark}{class_text(row['Name'])} : {kind}{static}"


def method_line(row: dict[str, str]) -> str:
    returned = row["Signature"].split(" ", 1)[0]
    params = row["Signature"].partition("(")[2].rstrip(")")
    # "Continuation" is the parameter that Kotlin adds to a suspend function.
    shown = ", ".join(
        class_text(short_name(p))
        for p in params.split(",")
        if p and p != "kotlin.coroutines.Continuation"
    )
    static = "$" if row["Static"] == "true" else ""
    name = class_text(row["Name"])
    return f"+{name}({shown}) {class_text(short_name(returned))}{static}"


def own_members(
    name: str, kind: str, own: list[dict[str, str]], linked: set[str], methods: bool
) -> list[str]:
    """Return the literals, attributes and operations of one type."""
    fields = sorted(
        (
            r
            for r in own
            if r["Kind"] == "field"
            and not is_mangled(r["Name"])
            and not is_companion(r["Name"], r["Signature"].split(" ", 1)[0])
        ),
        key=lambda r: r["Name"],
    )
    literals = [
        r
        for r in fields
        if kind == "enum" and r["Static"] == "true" and r["Signature"].split(" ")[0] == name
    ]
    lines = [class_text(r["Name"]) for r in literals]
    lines += [
        attribute_line(r) for r in fields if r not in literals and r["Name"] not in linked
    ]
    if methods:
        public = (
            r
            for r in own
            if r["Kind"] == "method"
            and r["Visibility"] == "public"
            and not is_mangled(r["Name"])
            and not is_omitted(r, kind, own)
        )
        lines += sorted(method_line(r) for r in public)
    return list(dict.fromkeys(lines))


def type_body(
    info: dict[str, str],
    own: list[dict[str, str]],
    links: list[Link],
    methods: bool,
    neighbor: bool,
) -> list[str]:
    """Return the stereotype of a type and, unless it is a neighbor, its members."""
    name, kind = info["Type"], info["Kind"]
    stereotype = STEREOTYPES.get(kind)
    if not stereotype and info["Abstract"] == "true":
        stereotype = "abstract"
    body = [f"<<{stereotype}>>"] if stereotype else []
    if neighbor:
        return body
    linked = {link.field for link in links if link.source == name and link.field}
    return body + own_members(name, kind, own, linked, methods)


def load_diagram(graph_dir: Path, args: argparse.Namespace) -> ClassDiagram:
    rows = {name: read_rows(graph_dir, name, columns) for name, columns in REPORTS.items()}
    info = {r["Type"]: r for r in rows["Types"] if not is_generated(r["Type"])}
    selected, by_class = select_types(set(info), args.package, args.classes)
    interfaces = {name for name, row in info.items() if row["Kind"] == "interface"}
    arrays = {
        (r["Type"], r["Name"])
        for r in rows["Members"]
        if r["Kind"] == "field" and r["Signature"].split(" ", 1)[0].endswith("[]")
    }
    links = type_links(rows["TypeLinks"], selected, interfaces, arrays)
    drawn = selected | {
        link.target for link in links if link.source in by_class and link.target in info
    }
    links = sorted(
        {link for link in links if link.target in drawn},
        key=lambda link: (link.source, link.kind, link.field, link.target),
    )
    members: dict[str, list[dict[str, str]]] = {}
    for row in rows["Members"]:
        members.setdefault(row["Type"], []).append(row)
    types = {
        name: type_body(
            info[name], members.get(name, []), links, args.methods, name not in selected
        )
        for name in sorted(drawn)
    }
    subject = ", ".join([*args.package, *map(short_name, args.classes)])
    return ClassDiagram(subject, types, tuple(links))


def shown_names(types: dict[str, list[str]]) -> dict[str, str]:
    """Return the name to write for each type: in full if the short one repeats."""
    counts = Counter(map(short_name, types))
    return {
        name: short_name(name) if counts[short_name(name)] == 1 else name.replace("$", ".")
        for name in types
    }


def title_of(diagram: ClassDiagram, texts: dict[str, str]) -> str:
    return texts["classes_title"].replace("{name}", display_text(diagram.subject))


def render_class(node: str, name: str, body: list[str]) -> list[str]:
    head = f'  class {node}["{class_text(name)}"]'
    if not body:
        return [head]
    return [head + " {", *(f"    {line}" for line in body), "  }"]


def render_link(link: Link, ids: dict[str, str]) -> str:
    source, target = ids[link.source], ids[link.target]
    if link.kind == "extends":  # the triangle points to the general type
        return f"  {target} <|-- {source}"
    if link.kind == "implements":
        return f"  {source} ..|> {target}"
    role = f"{'* ' if link.many else ''}{class_text(link.field)}"
    container = f" : {class_text(link.container)}" if link.container else ""
    return f'  {source} --> "{role}" {target}{container}'


def render_mermaid(diagram: ClassDiagram, texts: dict[str, str]) -> str:
    ids = {name: f"c{i}" for i, name in enumerate(diagram.types)}
    lines = [
        "---",
        f"title: {json.dumps(title_of(diagram, texts), ensure_ascii=False)}",
        # The default look draws a crossed "..|>" solid, that is, as inheritance.
        "config:",
        "  look: classic",
        "---",
        "classDiagram",
        "  direction LR",
    ]
    names = shown_names(diagram.types)
    for name, body in diagram.types.items():
        lines += render_class(ids[name], names[name], body)
    lines += [render_link(link, ids) for link in diagram.links]
    return "\n".join(lines) + "\n"


def render_markdown(diagram: ClassDiagram, texts: dict[str, str]) -> str:
    sections = [
        f"# {table_cell(title_of(diagram, texts))}",
        f"```mermaid\n{render_mermaid(diagram, texts)}```",
        table_cell(texts["classes_note"]),
    ]
    if diagram.links:
        columns = ("column_class", "column_relationship", "column_target", "column_field")
        names = shown_names(diagram.types)
        rows = [
            [
                display_text(names[link.source]),
                texts[f"relationship_{link.kind}"],
                display_text(names[link.target]),
                display_text(link.field),
            ]
            for link in diagram.links
        ]
        sections.append(render_table([texts[column] for column in columns], rows))
    return "\n\n".join(sections) + "\n"


def check_size(diagram: ClassDiagram, text: str) -> None:
    edges = len(diagram.links)
    if edges > MERMAID_MAX_EDGES or len(text) > MERMAID_MAX_CHARACTERS:
        raise RuntimeError(
            f"{edges} links and {len(text)} characters; Mermaid 12.4.1 draws at most "
            f"{MERMAID_MAX_EDGES} and {MERMAID_MAX_CHARACTERS} by default. Narrow "
            "--package, choose with --class or leave out --methods."
        )
    if len(diagram.types) > RECOMMENDED_TYPES:
        print(
            f"Warning: {len(diagram.types)} types; above {RECOMMENDED_TYPES} the "
            "diagram is hard to read.",
            file=sys.stderr,
        )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Draw the class diagram of packages or classes of a code graph."
    )
    parser.add_argument(
        "--graph", required=True, help="Graph directory written by build_graph.py."
    )
    parser.add_argument(
        "--output",
        default="class-diagram",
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
        action="append",
        default=[],
        help="Draw the types declared in exactly this package. Repeatable.",
    )
    parser.add_argument(
        "--class",
        dest="classes",
        action="append",
        default=[],
        help="Draw this type, its nested types and the names of what it extends, "
        "implements or holds in a field. Repeatable.",
    )
    parser.add_argument("--methods", action="store_true", help="Draw public methods.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        graph_dir = resolve_argument(args.graph, "--graph")
        check_output(args.output)
        texts = load_texts(args.lang)
        if not args.package and not args.classes:
            raise ValueError("give at least one --package or --class.")
        if not all(report_path(graph_dir, name).is_file() for name in REPORTS):
            raise ValueError(f"no type reports in {graph_dir}. Run build_graph.py again.")
        diagram = load_diagram(graph_dir, args)
    except ValueError as exc:
        print(f"Error: {display_text(str(exc))}", file=sys.stderr)
        return 2
    except RuntimeError as exc:
        print(f"Error while generating diagram: {display_text(str(exc))}", file=sys.stderr)
        return 1

    try:
        mermaid = render_mermaid(diagram, texts)
        check_size(diagram, mermaid)
        output_path = safe_output(args.output, Path.cwd())
        formats = ALL_FORMATS if args.format == "all" else (args.format,)
        refuse_links(add_extension(output_path, name) for name in formats)
        for name in formats:
            text = mermaid if name == "mmd" else render_markdown(diagram, texts)
            output_file = add_extension(output_path, name)
            output_file.write_text(text, encoding="utf-8")
            print(f"Generated diagram: {display_text(str(output_file))}")
    except (OSError, RuntimeError) as exc:
        print(f"Error while generating diagram: {display_text(str(exc))}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
