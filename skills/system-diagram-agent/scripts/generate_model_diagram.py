#!/usr/bin/env python3
"""Draw a Mermaid flowchart from a JSON model written by whoever analyzed the system.

The script checks the rules of the reference of the diagram type and draws the
model; it does not discover anything, and it cannot tell whether the evidence is
true. The model format is in the references of the data flow, threat model,
network, deployment, infrastructure, C4, navigation, data pipeline and
event-driven diagrams.
"""

import argparse
import json
import re
import sys
from collections import Counter
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import Callable, NamedTuple, Optional

from generate_context_diagram import (
    STATUSES,
    ModelError,
    Relationship,
    read_items,
    read_json,
    read_text,
    reject_unknown_keys,
)
from generate_project_structure import (
    MERMAID_MAX_CHARACTERS,
    MERMAID_MAX_EDGES,
    add_extension,
    check_output,
    display_text,
    load_texts,
    markdown_table,
    mermaid_label,
    refuse_links,
    resolve_argument,
    safe_output,
    table_cell,
)

ALL_FORMATS = ("mmd", "md")
# The reference keeps six to nine processes in one data flow diagram.
MAX_PROCESSES = 9
# The reference keeps an infrastructure diagram to about twenty nodes.
MAX_INFRASTRUCTURE_NODES = 20
# The C4 reference splits a diagram with more than about ten elements inside.
MAX_C4_INSIDE = 10
# The data pipeline reference splits a lineage above about fifteen nodes.
MAX_LINEAGE_NODES = 15
# Drawing compares every element with every other one; no readable diagram is near this.
MAX_ELEMENTS = 5000
BOUNDARY_STYLE = "fill:none,stroke:#b00020,stroke-width:2px,stroke-dasharray:6 4"
BOX_STYLES = {"boundary": BOUNDARY_STYLE, "conditional_area": "stroke-dasharray: 5 5"}


class Kind(NamedTuple):
    shape: str  # "" for a kind that is only drawn as a box around others
    contains: tuple[str, ...] = ()
    required: tuple[str, ...] = ()  # extra keys of an element of this kind
    ref: str = ""  # prefix of its identifier in a numbered type
    optional: tuple[str, ...] = ()  # keys an element of this kind may have
    keyword: str = ""  # key in the fixed texts, written with the name
    tag: str = ""  # key of the C4 type written in brackets after the name
    nested: bool = False  # an element of this kind must be inside a box


class DiagramType(NamedTuple):
    kinds: dict[str, Kind]
    legend: str  # key in the fixed texts
    check: Callable[["Model"], list[str]]  # raises ModelError, returns warnings
    numbered: bool = False  # threat model identifiers E1, D1 and F1
    element_evidence: bool = False  # elements have 'status' and 'evidence'
    box_ends: bool = False  # an arrow may start or end at a box
    free_labels: bool = False  # an arrow may have no 'label'
    protocols: bool = False  # relationships may have 'technology'


# A named shape goes on its own line: a label inside "@{ }" is read as Markdown.
SHAPES = {
    "rect": '{id}["{label}"]',
    "circle": '{id}(("{label}"))',
    "datastore": '{id}["{label}"]\n{pad}{id}@{{ shape: datastore }}',
    "das": '{id}["{label}"]\n{pad}{id}@{{ shape: das }}',
    "st-rect": '{id}["{label}"]\n{pad}{id}@{{ shape: st-rect }}',
    "doc": '{id}["{label}"]\n{pad}{id}@{{ shape: doc }}',
    "round": '{id}("{label}")',
    "stadium": '{id}(["{label}"])',
    "cylinder": '{id}[("{label}")]',
    "slanted": '{id}[/"{label}"/]',
    "rhombus": '{id}{{"{label}"}}',
}


@dataclass(frozen=True)
class Element:
    node_id: str
    kind: str
    name: str
    parent: str
    number: str
    object_type: str
    detail: str
    status: str
    evidence: str
    technology: str


@dataclass(frozen=True)
class Link(Relationship):
    technology: str = ""


@dataclass(frozen=True)
class Model:
    spec: DiagramType
    title: str
    notes: tuple[str, ...]
    elements: dict[str, Element]
    relationships: tuple[Link, ...]


def check_dfd(model: Model) -> list[str]:
    for index, flow in enumerate(model.relationships):
        where = f"relationships[{index}]"
        if "process" not in (flow.source.kind, flow.target.kind):
            raise ModelError(f"{where}: a data flow needs a process on at least one end.")
        if flow.source is flow.target:
            raise ModelError(f"{where}: a flow cannot return to the process it leaves.")
    numbers: set[str] = set()
    for element in model.elements.values():
        if element.number in numbers:
            raise ModelError(f"Two processes have the number '{element.number}'.")
        if element.number:
            numbers.add(element.number)

    sources = {flow.source for flow in model.relationships}
    targets = {flow.target for flow in model.relationships}
    warnings = []
    for element in model.elements.values():
        if element.kind == "process":
            ends = (("input", targets), ("output", sources))
        elif element.kind == "store":
            ends = (("writer", targets), ("reader", sources))
        elif element.kind == "external":
            ends = (("flow", sources | targets),)
        else:
            continue
        warnings += [
            f"{element.kind} '{element.name}' has no {end}"
            for end, connected in ends
            if element not in connected
        ]
    if len(numbers) > MAX_PROCESSES:
        warnings.append(
            f"{len(numbers)} processes; the reference keeps six to nine per diagram"
        )
    return warnings


def check_threat(model: Model) -> list[str]:
    if not any(e.kind == "boundary" for e in model.elements.values()):
        raise ModelError("A threat model needs at least one trust boundary.")
    return check_dfd(model)


def check_nothing(model: Model) -> list[str]:
    """For the types whose reference has no rule beyond the common ones."""
    return []


def check_deployment(model: Model) -> list[str]:
    for element in model.elements.values():
        if element.kind == "artifact" and not element.parent:
            raise ModelError(f"artifact '{element.name}' must be inside a node.")
    for index, path in enumerate(model.relationships):
        if "artifact" in (path.source.kind, path.target.kind):
            raise ModelError(
                f"relationships[{index}]: a communication path joins nodes, not "
                "artifacts; connect the node that holds the artifact."
            )
    return []


def check_infrastructure(model: Model) -> list[str]:
    boxes = {element.parent for element in model.elements.values()}
    count = sum(key not in boxes for key in model.elements)
    if count <= MAX_INFRASTRUCTURE_NODES:
        return []
    return [f"{count} nodes; the reference keeps about twenty"]


def check_c4(model: Model, boundary: str) -> list[str]:
    parents = {element.parent for element in model.elements.values()}
    if (
        sum(e.kind == boundary and k in parents for k, e in model.elements.items())
        != 1
    ):
        raise ModelError(
            f"A C4 diagram needs exactly one {boundary} with elements inside it."
        )
    # Only what is inside the boundary has a kind that must be nested.
    inside = [  # in model order, so that the first error is always the same
        element
        for element in model.elements.values()
        if model.spec.kinds[element.kind].nested
        and model.spec.kinds[element.kind].shape
    ]
    for element in inside:
        if not element.detail:
            raise ModelError(
                f"{element.kind} '{element.name}' needs a 'description'."
            )
    check_protocols(model)
    linked = {f.source for f in model.relationships if f.target in inside}
    linked |= {f.target for f in model.relationships if f.source in inside}
    for key, element in model.elements.items():
        outside = model.spec.kinds[element.kind].shape and key not in parents
        if outside and element not in linked and element not in inside:
            raise ModelError(
                f"'{element.name}' is not connected to anything inside the boundary."
            )
    if len(inside) <= MAX_C4_INSIDE:
        return []
    return [f"{len(inside)} elements inside the boundary; split above about ten"]


def check_protocols(model: Model) -> None:
    # A component stands for its container.
    containers = ("component", "container", "database", "queue")
    for index, flow in enumerate(model.relationships):
        ends = (flow.source.kind, flow.target.kind)
        crosses = ends != ("component", "component") and set(ends) <= set(containers)
        if crosses and not flow.technology:
            raise ModelError(
                f"relationships[{index}]: a relationship between containers needs "
                "its 'technology'."
            )


def check_navigation(model: Model) -> list[str]:
    names: set[str] = set()
    for element in model.elements.values():
        if element.kind in ("page", "pagestack", "file"):
            if element.name in names:
                raise ModelError(f"two pages are named '{element.name}'.")
            names.add(element.name)
    return []


def check_lineage(model: Model) -> list[str]:
    for index, flow in enumerate(model.relationships):
        if flow.source.kind == flow.target.kind == "job":
            raise ModelError(
                f"relationships[{index}]: an arrow joins two jobs; that is the order "
                "of the tasks, not lineage."
            )
        if flow.source.kind == "consumer":
            raise ModelError(f"relationships[{index}]: an arrow starts at a consumer.")
    count = sum(element.kind != "layer" for element in model.elements.values())
    if count <= MAX_LINEAGE_NODES:
        return []
    return [f"{count} nodes; the reference splits above about fifteen"]


DFD_KINDS = {
    "process": Kind("circle", required=("number",)),
    "store": Kind("datastore", ref="D"),
    "external": Kind("rect", ref="E"),
}
DETAIL = ("detail",)
NODE_CONTENTS = ("node", "device", "execution_environment", "artifact")
NETWORK_KINDS = {
    "zone": Kind("", contains=("zone", "host"), optional=DETAIL),
    "host": Kind("rect", optional=DETAIL),
    "external": Kind("circle", optional=DETAIL),
}
DEPLOYMENT_KINDS = {
    "node": Kind("rect", contains=NODE_CONTENTS, optional=DETAIL),
    "device": Kind(
        "rect", contains=NODE_CONTENTS, optional=DETAIL, keyword="keyword_device"
    ),
    "execution_environment": Kind(
        "rect",
        contains=NODE_CONTENTS,
        optional=DETAIL,
        keyword="keyword_execution_environment",
    ),
    "artifact": Kind("rect", optional=DETAIL, keyword="keyword_artifact"),
}
INFRASTRUCTURE_KINDS = {
    "group": Kind("", contains=("group", "object"), optional=DETAIL),
    "object": Kind("rect", optional=("object_type", *DETAIL)),
    "external": Kind("circle", optional=DETAIL),
}
TECHNOLOGY = ("technology",)
DESCRIPTION = ("description",)
STORE = Kind(
    "cylinder", required=TECHNOLOGY, optional=DESCRIPTION, tag="type_container"
)
QUEUE = STORE._replace(shape="das")
C4_OUTSIDE = {
    "person": Kind("round", optional=DESCRIPTION, tag="type_person"),
    "external": Kind("rect", optional=DESCRIPTION, tag="type_external"),
}
CONTAINER = STORE._replace(shape="rect")
C4_CONTAINER_KINDS = {
    "system": Kind(
        "", contains=("container", "database", "queue"), tag="type_software_system"
    ),
    "container": CONTAINER._replace(nested=True),
    "database": STORE._replace(nested=True),
    "queue": QUEUE._replace(nested=True),
    **C4_OUTSIDE,
}
C4_COMPONENT_KINDS = {
    "container": CONTAINER._replace(contains=("component", "module")),
    "module": Kind("", contains=("component",), tag="type_module", nested=True),
    "component": CONTAINER._replace(tag="type_component", nested=True),
    "database": STORE,
    "queue": QUEUE,
    **C4_OUTSIDE,
}
PAGES = ("page", "pagestack", "file", "decision")
NAVIGATION_KINDS = {
    "page": Kind("rect"),
    "pagestack": Kind("st-rect"),
    "file": Kind("doc"),
    "decision": Kind("rhombus"),
    "area": Kind("", contains=PAGES),
    "conditional_area": Kind("", contains=PAGES),
}
LINEAGE_KINDS = {
    "dataset": Kind("cylinder", optional=DETAIL),
    "job": Kind("stadium", optional=DETAIL),
    "consumer": Kind("slanted", optional=DETAIL),
    "layer": Kind("", contains=("dataset", "job")),
}
COLUMN_KINDS = {
    "table": Kind("", contains=("column",)),
    "column": Kind("rect", nested=True),
}
EVENT_KINDS = {
    "service": Kind("rect", optional=DETAIL),
    "store": Kind("cylinder", optional=DETAIL),
    "topic": Kind("das", optional=DETAIL),
}


def c4_type(kinds: dict[str, Kind], boundary: str) -> DiagramType:
    return DiagramType(
        kinds,
        "model_legend_c4",
        partial(check_c4, boundary=boundary),
        element_evidence=True,
        protocols=True,
    )


TYPES = {
    "dfd": DiagramType(DFD_KINDS, "model_legend_dfd", check_dfd),
    "threat-dfd": DiagramType(
        {
            **DFD_KINDS,
            "boundary": Kind("", contains=(*DFD_KINDS, "boundary")),
        },
        "model_legend_threat",
        check_threat,
        numbered=True,
    ),
    "network": DiagramType(
        NETWORK_KINDS, "model_legend_network", check_nothing, box_ends=True
    ),
    "deployment": DiagramType(
        DEPLOYMENT_KINDS,
        "model_legend_deployment",
        check_deployment,
        element_evidence=True,
        box_ends=True,
    ),
    "infrastructure": DiagramType(
        INFRASTRUCTURE_KINDS,
        "model_legend_infrastructure",
        check_infrastructure,
        element_evidence=True,
    ),
    "c4-container": c4_type(C4_CONTAINER_KINDS, "system"),
    "c4-component": c4_type(C4_COMPONENT_KINDS, "container"),
    "navigation": DiagramType(
        NAVIGATION_KINDS,
        "model_legend_navigation",
        check_navigation,
        element_evidence=True,
        free_labels=True,
    ),
    "lineage": DiagramType(
        LINEAGE_KINDS, "model_legend_lineage", check_lineage, free_labels=True
    ),
    "column-lineage": DiagramType(
        COLUMN_KINDS, "model_legend_column_lineage", check_nothing
    ),
    "events": DiagramType(EVENT_KINDS, "model_legend_events", check_nothing),
}


def read_status(item: dict, where: str, noun: str) -> tuple[str, str]:
    status = item.get("status", "unverified")
    if not isinstance(status, str) or status not in STATUSES:
        raise ModelError(f"{where}: 'status' must be one of {', '.join(STATUSES)}.")
    evidence = read_text(item, "evidence", where, required=False)
    if status == "verified" and not evidence:
        raise ModelError(f"{where}: a verified {noun} needs 'evidence'.")
    return status, evidence


def parse_element(item: dict, index: int, spec: DiagramType) -> tuple[str, Element]:
    where = f"elements[{index}]"
    kind_name = read_text(item, "kind", where)
    kind = spec.kinds.get(kind_name)
    if kind is None:
        raise ModelError(f"{where}: 'kind' must be one of {', '.join(spec.kinds)}.")
    proof = ("status", "evidence") if spec.element_evidence else ()
    keys = {"id", "kind", "name", "parent", *kind.required, *kind.optional, *proof}
    reject_unknown_keys(item, keys, where)
    extra = {key: read_text(item, key, where) for key in kind.required}
    for key in kind.optional:
        extra[key] = read_text(item, key, where, required=False)
    status, evidence = read_status(item, where, "element") if proof else ("", "")
    # Anything else, such as "D1", could be taken for a threat model identifier.
    if "number" in extra and not re.fullmatch(
        r"\d+(\.\d+)*", extra["number"], re.ASCII
    ):
        raise ModelError(f"{where}: 'number' must be digits, such as 2 or 2.1.")
    element = Element(
        node_id=f"n{index}",
        kind=kind_name,
        name=read_text(item, "name", where),
        parent=read_text(item, "parent", where, required=False),
        number=extra.get("number", ""),
        object_type=extra.get("object_type", ""),
        detail=extra.get("detail") or extra.get("description", ""),
        status=status,
        evidence=evidence,
        technology=extra.get("technology", ""),
    )
    return read_text(item, "id", where), element


def parse_elements(data: dict, spec: DiagramType) -> dict[str, Element]:
    elements: dict[str, Element] = {}
    for index, item in enumerate(read_items(data, "elements")):
        key, element = parse_element(item, index, spec)
        if key in elements:
            raise ModelError(f"elements[{index}]: duplicate id '{key}'.")
        elements[key] = element
    if not elements:
        raise ModelError("'elements' is empty.")
    check_parents(elements, spec)
    return elements


def check_parents(elements: dict[str, Element], spec: DiagramType) -> None:
    for key, element in elements.items():
        if not element.parent:
            if spec.kinds[element.kind].nested:
                raise ModelError(f"'{key}': a {element.kind} must be inside a box.")
            continue
        parent = elements.get(element.parent)
        if parent is None:
            raise ModelError(f"'{key}': unknown parent '{element.parent}'.")
        if element.kind not in spec.kinds[parent.kind].contains:
            raise ModelError(
                f"'{key}': kind '{element.kind}' is not allowed inside kind "
                f"'{parent.kind}'."
            )
    rooted: set[str] = set()  # keys whose chain of parents is known to end
    for key in elements:
        chain: set[str] = set()
        current = key
        while current and current not in rooted:
            if current in chain:
                raise ModelError(f"'{current}': its parents form a cycle.")
            chain.add(current)
            current = elements[current].parent
        rooted |= chain
    parents = {element.parent for element in elements.values()}
    for key, element in elements.items():
        if not spec.kinds[element.kind].shape and key not in parents:
            raise ModelError(
                f"'{key}': kind '{element.kind}' with nothing inside is drawn as "
                "loose text; add its content or remove it."
            )


def encloses(box: str, key: str, elements: dict[str, Element]) -> bool:
    while key:
        key = elements[key].parent
        if key == box:
            return True
    return False


def parse_relationship(
    item: dict, elements: dict[str, Element], spec: DiagramType, where: str
) -> Link:
    protocol = ("technology",) if spec.protocols else ()
    known = {"from", "to", "label", "status", "evidence", *protocol}
    reject_unknown_keys(item, known, where)
    keys = []
    for key in ("from", "to"):
        element_id = read_text(item, key, where)
        if element_id not in elements:
            raise ModelError(f"{where}: unknown element '{element_id}'.")
        is_box = not spec.kinds[elements[element_id].kind].shape or any(
            element.parent == element_id for element in elements.values()
        )
        if is_box and not spec.box_ends:
            raise ModelError(
                f"{where}: '{element_id}' contains other elements; connect one of them."
            )
        keys.append(element_id)
    first, second = keys
    if encloses(first, second, elements) or encloses(second, first, elements):
        raise ModelError(
            f"{where}: '{first}' and '{second}' are one inside the other; nesting "
            "already joins them."
        )
    ends = [elements[first], elements[second]]
    status, evidence = read_status(item, where, "relationship")
    label = read_text(item, "label", where, required=not spec.free_labels)
    technology = read_text(item, "technology", where, required=False)
    return Link(ends[0], ends[1], label, status, evidence, technology)


def parse_model(data: object) -> Model:
    if not isinstance(data, dict):
        raise ModelError("The model must be a JSON object.")
    reject_unknown_keys(
        data, {"type", "title", "notes", "elements", "relationships"}, "model"
    )
    spec = TYPES.get(read_text(data, "type", "model"))
    if spec is None:
        raise ModelError(f"'type' must be one of {', '.join(TYPES)}.")
    limits = (("elements", MAX_ELEMENTS), ("relationships", MERMAID_MAX_EDGES))
    for key, limit in limits:
        count = len(read_items(data, key))
        if count > limit:
            raise RuntimeError(
                f"{count} {key}; at most {limit} are drawn; split the model"
            )
    notes = data.get("notes", [])
    if not isinstance(notes, list):
        raise ModelError("'notes' must be a list of strings.")
    elements = parse_elements(data, spec)
    relationships = tuple(
        parse_relationship(item, elements, spec, f"relationships[{index}]")
        for index, item in enumerate(read_items(data, "relationships"))
    )
    return Model(
        spec=spec,
        title=read_text(data, "title", "model"),
        notes=tuple(
            read_text({"note": note}, "note", f"notes[{index}]")
            for index, note in enumerate(notes)
        ),
        elements=elements,
        relationships=relationships,
    )


def identifiers(model: Model) -> dict[Element, str]:
    """Return the E and D identifiers of a numbered type, in model order."""
    counts: dict[str, int] = {}
    refs: dict[Element, str] = {}
    for element in model.elements.values():
        prefix = model.spec.kinds[element.kind].ref
        if model.spec.numbered and prefix:
            counts[prefix] = counts.get(prefix, 0) + 1
            refs[element] = f"{prefix}{counts[prefix]}"
    return refs


def flow_labels(model: Model) -> list[str]:
    if not model.spec.numbered:
        return [flow.label for flow in model.relationships]
    return [f"F{i} {flow.label}" for i, flow in enumerate(model.relationships, 1)]


def element_label(
    element: Element,
    model: Model,
    refs: dict[Element, str],
    texts: dict[str, str],
    is_box: bool,
) -> str:
    kind = model.spec.kinds[element.kind]
    name = f"{refs[element]} {element.name}" if element in refs else element.name
    keyword = texts[kind.keyword] if kind.keyword else ""
    if element.kind == "boundary":
        name = texts["trust_boundary"].replace("{name}", name)
    elif keyword and kind.contains:
        # A node keeps its keyword on the line of its name; an artifact does not.
        name, keyword = f"{keyword} {name}", ""
    if element.status and element.status != "verified":
        name = f"{name} ({texts[f'status_{element.status}']})"
    tag = texts[kind.tag] if kind.tag else ""
    if tag:
        tag = f"[{tag}: {element.technology}]" if element.technology else f"[{tag}]"
    if tag and is_box:
        name, tag = f"{name} {tag}", ""
    parts = (element.number, keyword, element.object_type, name, tag, element.detail)
    return "<br/>".join(mermaid_label(part) for part in parts if part)


def element_lines(
    element: Element,
    model: Model,
    refs: dict[Element, str],
    texts: dict[str, str],
    pad: str,
) -> list[str]:
    children = [
        child
        for child in model.elements.values()
        if model.elements.get(child.parent) is element
    ]
    label = element_label(element, model, refs, texts, bool(children))
    if not children:
        shape = SHAPES[model.spec.kinds[element.kind].shape]
        return [pad + shape.format(id=element.node_id, label=label, pad=pad)]
    lines = [f'{pad}subgraph {element.node_id}["{label}"]']
    for child in children:
        lines += element_lines(child, model, refs, texts, pad + "  ")
    return [*lines, f"{pad}end"]


def render_mermaid(model: Model, texts: dict[str, str]) -> str:
    # Mermaid titles do not decode entities and treat "<...>" as HTML.
    title = model.title.replace("<", "‹").replace(">", "›")
    lines = ["---", f"title: {json.dumps(title, ensure_ascii=False)}"]
    lines += ["config:", "  look: classic", "---", "flowchart LR"]
    refs = identifiers(model)
    for element in model.elements.values():
        if not element.parent:
            lines += element_lines(element, model, refs, texts, "  ")
    for flow, label in zip(model.relationships, flow_labels(model)):
        arrow = "-->" if flow.status == "verified" else "-.->"
        protocol = f"[{flow.technology}]" if flow.technology else ""
        text = "<br/>".join(mermaid_label(p) for p in (label, protocol) if p)
        if flow.status != "verified":
            status = mermaid_label(f"({texts[f'status_{flow.status}']})")
            text = f"{text} {status}" if text else status
        if text:
            arrow = f'{arrow}|"{text}"|'
        lines.append(f"  {flow.source.node_id} {arrow} {flow.target.node_id}")
    lines += [
        f"  style {element.node_id} {BOX_STYLES[element.kind]}"
        for element in model.elements.values()
        if element.kind in BOX_STYLES
    ]
    return "\n".join(lines) + "\n"


def element_names(model: Model) -> dict[Element, str]:
    """Return the text that names each element in the tables."""
    refs = identifiers(model)
    names = {}
    for key, element in model.elements.items():
        parts = (refs.get(element, element.number), element.object_type, element.name)
        names[key] = " ".join(part for part in parts if part)
    # A repeated text is told apart by the box of the element, and then by its id.
    counts = Counter(names.values())
    for key, element in model.elements.items():
        if counts[names[key]] > 1 and element.parent:
            names[key] += f" ({model.elements[element.parent].name})"
    # A name may already read like another one with its id. The bound ends the
    # loop even for ids written to keep colliding.
    for _ in model.elements:
        counts = Counter(names.values())
        repeated = [key for key, name in names.items() if counts[name] > 1]
        if not repeated:
            break
        for key in repeated:
            names[key] += f" ({key})"
    return {element: names[key] for key, element in model.elements.items()}


def relationship_rows(model: Model, texts: dict[str, str]) -> list[tuple]:
    names = element_names(model)
    return [
        (
            names[flow.source],
            (f"{label} [{flow.technology}]" if flow.technology else label) or "-",
            names[flow.target],
            texts[f"status_{flow.status}"],
            flow.evidence or "-",
        )
        for flow, label in zip(model.relationships, flow_labels(model))
    ]


def markdown_section(
    title: str, names: tuple[str, ...], rows: list, texts: dict[str, str]
) -> str:
    columns = [texts[f"column_{name}"] for name in names]
    return f"\n## {table_cell(texts[title])}\n\n" + markdown_table(columns, rows)


def render_markdown(model: Model, texts: dict[str, str]) -> str:
    text = f"# {table_cell(model.title)}\n\n"
    text += f"```mermaid\n{render_mermaid(model, texts)}```\n\n"
    text += f"## {table_cell(texts['legend_title'])}\n\n"
    for line in (texts[model.spec.legend], *model.notes):
        text += f"- {table_cell(line)}\n"
    if model.spec.element_evidence:
        rows = [
            (name, texts[f"status_{element.status}"], element.evidence or "-")
            for element, name in element_names(model).items()
        ]
        columns = ("element", "status", "evidence")
        text += markdown_section("elements_title", columns, rows, texts)
    columns = ("from", "label", "to", "status", "evidence")
    rows = relationship_rows(model, texts)
    return text + markdown_section("relationships_title", columns, rows, texts)


def render_outputs(model: Model, texts: dict[str, str]) -> dict[str, str]:
    try:
        diagram = render_mermaid(model, texts)
    except RecursionError as exc:
        raise RuntimeError("the boxes are nested too deeply") from exc
    if len(diagram) > MERMAID_MAX_CHARACTERS:
        raise RuntimeError(
            f"the diagram needs {len(diagram)} characters and Mermaid draws at most "
            f"{MERMAID_MAX_CHARACTERS}; split the model"
        )
    return {"mmd": diagram, "md": render_markdown(model, texts)}


def load_model(path: Path) -> Model:
    data = read_json(path)
    try:
        return parse_model(data)
    except ValueError as exc:
        raise ModelError(f"{path}: {exc}") from exc


def report(prefix: str, message: object) -> None:
    # A message can quote the model: line breaks, U+202E or a lone surrogate.
    safe = "".join(c if c.isprintable() else "\ufffd" for c in str(message)[:2000])
    print(f"{prefix}: {safe}", file=sys.stderr)


def parse_args(argv: Optional[list[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Draw a Mermaid flowchart from a JSON model."
    )
    parser.add_argument("--input", required=True, help="JSON model to draw.")
    parser.add_argument(
        "--output",
        default="model-diagram",
        help="Output path without extension, or an output filename, relative to the "
        "current directory.",
    )
    parser.add_argument("--format", default="all", choices=("all", *ALL_FORMATS))
    parser.add_argument(
        "--lang",
        default=None,
        help="Language of the fixed texts. Defaults to the one in assets/locales.json. "
        "The texts of the model are drawn as written.",
    )
    return parser.parse_args(argv)


def main() -> int:
    args = parse_args()
    try:
        check_output(args.output)
        texts = load_texts(args.lang)
        model = load_model(resolve_argument(args.input, "--input"))
        warnings = model.spec.check(model)
    except ValueError as exc:
        report("Error", exc)
        return 2
    except RuntimeError as exc:
        report("Error while generating diagram", exc)
        return 1
    for warning in warnings:
        report("Warning", f"{warning}.")

    try:
        outputs = render_outputs(model, texts)
        output_path = safe_output(args.output, Path.cwd())
        formats = ALL_FORMATS if args.format == "all" else (args.format,)
        refuse_links(add_extension(output_path, name) for name in formats)
        for name in formats:
            output_file = add_extension(output_path, name)
            output_file.write_text(outputs[name], encoding="utf-8")
            print(f"Generated diagram: {display_text(str(output_file))}")
    except (OSError, RuntimeError) as exc:
        report("Error while generating diagram", exc)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
