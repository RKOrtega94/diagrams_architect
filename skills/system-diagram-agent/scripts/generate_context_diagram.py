#!/usr/bin/env python3
"""Render a system context diagram from a JSON model.

The model is written by whoever analyzed the system; this script validates and
draws it, it does not discover integrations. See references/context-diagrams.md.
"""

import argparse
import html
import json
import shutil
import subprocess
import sys
import textwrap
from dataclasses import dataclass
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

SYSTEM_ID = "system"
STATUSES = ("verified", "inferred", "unverified")
DOT_STYLES = {
    "system": 'style="filled" fillcolor="#0b4884" fontcolor="white" penwidth=3',
    "person": 'style="filled,rounded" fillcolor="#dbe9f6" fontcolor="black"',
    "external": 'style="filled" fillcolor="#e6e6e6" fontcolor="black"',
}
MERMAID_STYLES = (
    "classDef system fill:#0b4884,color:#fff,stroke:#000,stroke-width:3px",
    "classDef person fill:#dbe9f6,color:#000,stroke:#000",
    "classDef external fill:#e6e6e6,color:#000,stroke:#000",
)
ALL_FORMATS = ("svg", "png", "pdf", "mmd", "md")


class ModelError(ValueError):
    """The input model is invalid."""


@dataclass(frozen=True)
class Element:
    node_id: str
    kind: str
    name: str
    description: str


@dataclass(frozen=True)
class Relationship:
    source: Element
    target: Element
    label: str
    status: str
    evidence: str

    def display_label(self, texts: dict[str, str]) -> str:
        if self.status == "verified":
            return self.label
        return f"{self.label} ({texts[f'status_{self.status}']})"


@dataclass(frozen=True)
class ContextModel:
    elements: tuple[Element, ...]
    relationships: tuple[Relationship, ...]

    def title(self, texts: dict[str, str]) -> str:
        return texts["context_title"].replace("{name}", self.elements[0].name)


def read_text(item: dict, key: str, where: str, required: bool = True) -> str:
    value = item.get(key, "")
    if not isinstance(value, str):
        raise ModelError(f"{where}: '{key}' must be a string.")
    text = " ".join(value.split())
    if required and not text:
        raise ModelError(f"{where}: '{key}' is required.")
    if not text.isprintable():
        raise ModelError(f"{where}: '{key}' contains control characters.")
    return text


def read_items(data: dict, key: str) -> list[dict]:
    items = data.get(key, [])
    if not isinstance(items, list) or not all(isinstance(i, dict) for i in items):
        raise ModelError(f"'{key}' must be a list of objects.")
    return items


def reject_unknown_keys(item: dict, allowed: set[str], where: str) -> None:
    unknown = sorted(set(item) - allowed)
    if unknown:
        raise ModelError(f"{where}: unknown keys: {', '.join(unknown)}.")


def parse_elements(data: dict) -> dict[str, Element]:
    system = data.get("system")
    if not isinstance(system, dict):
        raise ModelError("'system' must be an object with 'name' and 'description'.")

    entries = [(SYSTEM_ID, "system", system, "system")]
    for key, kind in (("people", "person"), ("external_systems", "external")):
        for index, item in enumerate(read_items(data, key)):
            where = f"{key}[{index}]"
            entries.append((read_text(item, "id", where), kind, item, where))

    elements: dict[str, Element] = {}
    for index, (element_id, kind, item, where) in enumerate(entries):
        allowed = {"name", "description"} | (set() if kind == "system" else {"id"})
        reject_unknown_keys(item, allowed, where)
        if element_id in elements:
            raise ModelError(f"{where}: duplicate id '{element_id}'.")
        elements[element_id] = Element(
            node_id=f"n{index}",
            kind=kind,
            name=read_text(item, "name", where),
            description=read_text(item, "description", where),
        )
    return elements


def parse_relationship(
    item: dict, elements: dict[str, Element], where: str
) -> Relationship:
    reject_unknown_keys(item, {"from", "to", "label", "status", "evidence"}, where)
    source_id = read_text(item, "from", where)
    target_id = read_text(item, "to", where)
    for element_id in (source_id, target_id):
        if element_id not in elements:
            raise ModelError(f"{where}: unknown element '{element_id}'.")
    if (source_id == SYSTEM_ID) == (target_id == SYSTEM_ID):
        raise ModelError(
            f"{where}: exactly one end must be '{SYSTEM_ID}'; a context diagram "
            "shows only direct relationships."
        )

    status = item.get("status", "unverified")
    if not isinstance(status, str) or status not in STATUSES:
        raise ModelError(f"{where}: 'status' must be one of {', '.join(STATUSES)}.")
    evidence = read_text(item, "evidence", where, required=False)
    if status == "verified" and not evidence:
        raise ModelError(f"{where}: a verified relationship needs 'evidence'.")
    return Relationship(
        source=elements[source_id],
        target=elements[target_id],
        label=read_text(item, "label", where),
        status=status,
        evidence=evidence,
    )


def parse_model(data: object) -> ContextModel:
    if not isinstance(data, dict):
        raise ModelError("The model must be a JSON object.")
    reject_unknown_keys(
        data, {"system", "people", "external_systems", "relationships"}, "model"
    )
    elements = parse_elements(data)
    relationships = tuple(
        parse_relationship(item, elements, f"relationships[{index}]")
        for index, item in enumerate(read_items(data, "relationships"))
    )
    connected = {end for r in relationships for end in (r.source, r.target)}
    isolated = [e.name for e in elements.values() if e not in connected]
    if isolated:
        raise ModelError(f"Elements without relationships: {', '.join(isolated)}.")
    return ContextModel(tuple(elements.values()), relationships)


def unique_keys(pairs: list[tuple[str, object]]) -> dict:
    """Build a JSON object, rejecting a repeated key instead of keeping the last."""
    item: dict = {}
    for key, value in pairs:
        if key in item:
            raise ModelError(f"repeated key '{display_text(key)}'.")
        item[key] = value
    return item


def read_json(path: Path) -> object:
    try:
        text = path.read_text(encoding="utf-8")
        return json.loads(text, object_pairs_hook=unique_keys)
    except OSError as exc:
        raise ModelError(f"cannot read {path}: {exc.strerror}") from exc
    except (ValueError, RecursionError) as exc:
        raise ModelError(f"{path}: {exc}") from exc


def load_model(path: Path) -> ContextModel:
    data = read_json(path)
    try:
        return parse_model(data)
    except (ValueError, RecursionError) as exc:
        raise ModelError(f"{path}: {exc}") from exc


def render_mermaid(model: ContextModel, texts: dict[str, str]) -> str:
    # Mermaid titles do not decode entities and treat "<...>" as HTML.
    title = model.title(texts).replace("<", "‹").replace(">", "›")
    lines = [
        "---",
        f"title: {json.dumps(title, ensure_ascii=False)}",
        "---",
        "flowchart LR",
    ]
    for element in model.elements:
        label = "<br/>".join(
            mermaid_label(text)
            for text in (
                element.name,
                f"[{texts[f'type_{element.kind}']}]",
                element.description,
            )
        )
        opening, closing = ("(", ")") if element.kind == "person" else ("[", "]")
        lines.append(
            f'  {element.node_id}{opening}"{label}"{closing}:::{element.kind}'
        )
    for relationship in model.relationships:
        arrow = "-->" if relationship.status == "verified" else "-.->"
        lines.append(
            f"  {relationship.source.node_id} {arrow}"
            f'|"{mermaid_label(relationship.display_label(texts))}"| '
            f"{relationship.target.node_id}"
        )
    lines.extend(f"  {style}" for style in MERMAID_STYLES)
    return "\n".join(lines) + "\n"


def render_markdown(model: ContextModel, texts: dict[str, str]) -> str:
    rows = "\n".join(
        "| "
        + " | ".join(
            table_cell(cell)
            for cell in (
                r.source.name,
                r.label,
                r.target.name,
                texts[f"status_{r.status}"],
                r.evidence or "-",
            )
        )
        + " |"
        for r in model.relationships
    )
    columns = [
        table_cell(texts[f"column_{column}"])
        for column in ("source", "interaction", "target", "status", "evidence")
    ]
    return (
        f"# {table_cell(model.title(texts))}\n\n"
        f"```mermaid\n{render_mermaid(model, texts)}```\n\n"
        f"## {table_cell(texts['legend_title'])}\n\n"
        f"- {table_cell(texts['legend_elements'])}\n"
        f"- {table_cell(texts['legend_relationships'])}\n\n"
        f"## {table_cell(texts['interfaces_title'])}\n\n"
        f"| {' | '.join(columns)} |\n"
        "|---|---|---|---|---|\n"
        f"{rows}\n"
    )


def dot_lines(text: str, width: int) -> str:
    return "<br/>".join(html.escape(line) for line in textwrap.wrap(text, width))


def render_dot(model: ContextModel, texts: dict[str, str]) -> str:
    legend = "<br/>".join(
        dot_lines(texts[key], 110) for key in ("legend_elements", "legend_relationships")
    )
    lines = [
        "digraph context {",
        '  graph [rankdir=LR nodesep=0.6 ranksep=1.4 labelloc=t fontname="Helvetica"',
        f'    label=<<font point-size="20"><b>{dot_lines(model.title(texts), 70)}</b></font>'
        f'<br/><font point-size="11">{legend}</font><br/> >];',
        '  node [shape=box margin="0.25,0.18" fontname="Helvetica" fontsize=11];',
        '  edge [fontname="Helvetica" fontsize=10];',
    ]
    for element in model.elements:
        lines.append(
            f"  {element.node_id} [{DOT_STYLES[element.kind]} label=<"
            f'<font point-size="14"><b>{dot_lines(element.name, 28)}</b></font><br/>'
            f"[{html.escape(texts[f'type_{element.kind}'])}]<br/><br/>"
            f"{dot_lines(element.description, 34)}>];"
        )
    for relationship in model.relationships:
        style = "solid" if relationship.status == "verified" else "dashed"
        lines.append(
            f"  {relationship.source.node_id} -> {relationship.target.node_id} "
            f"[style={style} label=<{dot_lines(relationship.display_label(texts), 26)}>];"
        )
    return "\n".join([*lines, "}"]) + "\n"


def run_dot(source: str, output_format: str, output_file: Path) -> None:
    if shutil.which("dot") is None:
        raise RuntimeError(
            "Missing Graphviz executable 'dot'. Install Graphviz and ensure it is "
            "available in PATH."
        )
    try:
        result = subprocess.run(
            ["dot", f"-T{output_format}", "-o", str(output_file)],
            input=source,
            capture_output=True,
            encoding="utf-8",
            timeout=300,
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("Graphviz timed out after 300 seconds") from exc
    if result.returncode != 0:
        raise RuntimeError(f"Graphviz failed: {result.stderr.strip()}")


def write_diagram(
    model: ContextModel, output_path: Path, output_format: str, texts: dict[str, str]
) -> Path:
    output_file = add_extension(output_path, output_format)
    if output_format == "mmd":
        output_file.write_text(render_mermaid(model, texts), encoding="utf-8")
    elif output_format == "md":
        output_file.write_text(render_markdown(model, texts), encoding="utf-8")
    else:
        run_dot(render_dot(model, texts), output_format, output_file)
    return output_file


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Render a system context diagram from a JSON model."
    )
    parser.add_argument("--input", required=True, help="JSON model to render.")
    parser.add_argument(
        "--output",
        default="context-diagram",
        help="Output path without extension, or an output filename, relative to the "
        "current directory. Only a final format extension is removed; other dots stay "
        "in the name.",
    )
    parser.add_argument("--format", default="all", choices=("all", *ALL_FORMATS))
    parser.add_argument(
        "--lang",
        default=None,
        help="Language of the fixed texts. Defaults to the one in assets/locales.json. "
        "Names, descriptions and labels are drawn as written in the model.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        check_output(args.output)
        texts = load_texts(args.lang)
        model = load_model(resolve_argument(args.input, "--input"))
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    for relationship in model.relationships:
        if len(relationship.label.split()) == 1:
            print(
                f"Warning: label '{relationship.label}' is a single word; "
                "describe the intent of the relationship.",
                file=sys.stderr,
            )

    try:
        output_path = safe_output(args.output, Path.cwd())
        formats = ALL_FORMATS if args.format == "all" else (args.format,)
        refuse_links(add_extension(output_path, name) for name in formats)
        for output_format in formats:
            output_file = write_diagram(model, output_path, output_format, texts)
            print(f"Generated diagram: {display_text(str(output_file))}")
    except (OSError, RuntimeError) as exc:
        print(f"Error while generating diagram: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
