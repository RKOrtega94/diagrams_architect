#!/usr/bin/env python3
"""Draw the services, networks and published ports of a Compose project.

The input is the output of "docker compose config --format json". Arrows are
inferred from a service name used as a host in another service's environment;
only the variable name is kept, never its value. See
references/deployment-diagrams.md.
"""

import argparse
import ipaddress
import json
import re
import sys
from pathlib import Path
from typing import Optional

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
CONFIG_COMMAND = (
    "docker compose config --format json --no-interpolate "
    "--no-env-resolution > compose.json"
)
# A variable with one of these words in its name holds a credential.
SENSITIVE_SEGMENTS = frozenset(
    "PASSWORD PASS PWD SECRET TOKEN KEY USER USERNAME".split()
)
SERVICE_TYPES = {
    "image": (str,),
    "build": (dict, str),
    "ports": (list,),
    "networks": (dict, list),
    "environment": (dict, list),
    "depends_on": (dict, list),
    "profiles": (list,),
    "deploy": (dict,),
    "scale": (int, str),
    "network_mode": (str,),
}
# "${NAME}" or "${NAME:-default}".
VARIABLE = re.compile(r"\$\{(\w+)(?!\w)[^{}]*\}")
# The default of a variable, but not of one that follows ":" and may be a secret.
DEFAULT = re.compile(r"(?<!:)\$\{\w+:?-([^{}]*)\}")
# No two branches can read the same text, or a failed match backtracks exponentially.
PORT_VALUE = re.compile(r"(?:\$\{\w+\}|\$[A-Za-z_]\w*(?!\w)|\d|-)+")


class ComposeError(ValueError):
    """The input is not what "docker compose config" writes."""


def check_service(name: str, service: object) -> None:
    where = f"services.{display_text(name)}"
    if not isinstance(service, dict):
        raise ComposeError(f"{where} must be an object")
    for key, types in SERVICE_TYPES.items():
        value = service.get(key)
        if value is not None and not isinstance(value, types):
            raise ComposeError(f"{where}.{key} has an unexpected form")
    for key in ("networks", "depends_on", "profiles"):
        values = service.get(key)
        if isinstance(values, list) and not all(isinstance(v, str) for v in values):
            raise ComposeError(f"{where}.{key} has an unexpected form")
    replicas = (service.get("deploy") or {}).get("replicas")
    if replicas is not None and not isinstance(replicas, (int, str)):
        raise ComposeError(f"{where}.deploy.replicas has an unexpected form")


def strip_defaults(text: str) -> str:
    """Write every variable as "${NAME}": a default may hold a value."""
    previous = None
    while previous != text:  # inner variables first
        previous, text = text, VARIABLE.sub("\x01\\1\x02", text)
    return text.replace("\x01", "${").replace("\x02", "}")


def parse_port(entry: object) -> Optional[dict]:
    """Read one port: the long form, or "[[HOST:]PUBLISHED:]TARGET[/PROTOCOL]"."""
    if isinstance(entry, dict):
        return entry
    if not isinstance(entry, str):
        return None
    text, _, protocol = strip_defaults(entry).partition("/")
    parts = text.rsplit(":", 2)
    published = parts[-2] if len(parts) > 1 else ""
    values = (parts[-1], published) if published else (parts[-1],)
    if not all(PORT_VALUE.fullmatch(value) for value in values):
        return None
    return {
        "target": parts[-1],
        "published": published,
        "protocol": protocol,
        "host_ip": parts[0] if len(parts) == 3 else "",
    }


def read_service(name: str, service: object) -> dict:
    """Check a service and return it with its ports in the long form."""
    check_service(name, service)
    ports = [parse_port(entry) for entry in service.get("ports") or []]
    if None in ports:
        where = f"services.{display_text(name)}.ports"
        raise ComposeError(f"{where} has an unexpected form")
    return {**service, "ports": ports}


def load_compose(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except OSError as exc:
        raise ComposeError(f"cannot read {path}: {exc.strerror}") from exc
    except (ValueError, RecursionError) as exc:
        raise ComposeError(f"{path} is not JSON; create it with: {CONFIG_COMMAND}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("services"), dict):
        raise ComposeError(f"{path} has no 'services'; create it with: {CONFIG_COMMAND}")
    if not data["services"]:
        raise ComposeError(f"{path} has no services")
    networks = data.get("networks")
    if networks is not None and not (
        isinstance(networks, dict)
        and all(isinstance(n, (dict, type(None))) for n in networks.values())
    ):
        raise ComposeError("networks has an unexpected form")
    services = {n: read_service(n, s) for n, s in data["services"].items()}
    return {**data, "services": services}


def image_name(image: str) -> str:
    """Drop the registry host, the account namespace and the digest."""
    # An image has no scheme; if one is written, it may come with credentials.
    image = re.sub(r"^\w+://(?:[^/@]*@)?", "", image)
    # A variable that holds another one, or is not closed: keep its name and drop the
    # rest.
    image = re.sub(r"(\$\{\w+)(?!\w)(?![^{}]*\}).*", r"\1}", image, flags=re.S)
    # A default with a "/" or "@" may name a registry or credentials: keep only
    # the variable.
    image = re.sub(r"\$\{(\w+)(?!\w)[^{}/@]*[/@][^{}]*\}", r"${\1}", image)
    # The digest last: without a scheme, "user:password@host/image" is cut at "/".
    return image.rsplit("/", 1)[-1].split("@", 1)[0]


def published_address(port: dict, texts: dict[str, str]) -> str:
    """Return the published port, with the host address it is bound to."""
    published = strip_defaults(str(port.get("published") or ""))
    published = published or texts["compose_any_port"]
    host = strip_defaults(str(port.get("host_ip") or "")).strip("[]")
    if host in ("", "0.0.0.0", "::"):
        return published
    if not VARIABLE.fullmatch(host):
        try:
            public = ipaddress.ip_address(host).is_global
        except ValueError:
            public = True
        # The diagram guides forbid copying real public addresses.
        host = texts["compose_public_address"] if public else host
    return f"[{host}]:{published}" if ":" in host else f"{host}:{published}"


def node_label(name: str, service: dict, texts: dict[str, str]) -> str:
    replicas = (service.get("deploy") or {}).get("replicas")
    if replicas is None:
        replicas = service.get("scale")
    if isinstance(replicas, str):
        replicas = strip_defaults(replicas)
    lines = [name + ("" if replicas in (None, 1) else f" (x{replicas})")]
    if service.get("image"):
        lines.append(image_name(service["image"]))
    elif service.get("build"):
        lines.append(texts["compose_built"])
    for port in service.get("ports") or []:
        values = {
            "{protocol}": str(port.get("protocol") or "tcp").upper(),
            "{published}": published_address(port, texts),
            "{target}": strip_defaults(str(port.get("target", ""))),
        }
        line = texts["compose_published"]
        for placeholder, value in values.items():
            line = line.replace(placeholder, value)
        lines.append(line)
    return "<br/>".join(node_text(line) for line in lines)


def node_text(line: str) -> str:
    return mermaid_label(display_text(line))


def environment(service: dict) -> dict[str, str]:
    values = service.get("environment") or {}
    if isinstance(values, list):
        values = dict(str(item).partition("=")[::2] for item in values)
    return {name: value for name, value in values.items() if isinstance(value, str)}


def used_ports(variable: str, value: str, target: str) -> list[str]:
    """Return the ports with which a value uses a service name as a host."""
    pattern = (
        rf"(?<![\w.-])(//|@)?{re.escape(target)}(?![\w.-])(:(\d+|\$\{{[^}}]*\}}))?"
    )
    previous = None
    while previous != value:
        previous, value = value, DEFAULT.sub(r"\1", value)
    if value == target and "HOST" in variable.upper():
        return [""]
    ports = []
    for match in re.finditer(pattern, value):
        # "//name:password@host" is a user name, not a host.
        if re.match(r"[^/?#\s,]*@", value[match.end() :]):
            continue
        if match[1] or match[2]:
            ports.append(match[3] if (match[3] or "").isdigit() else "")
    return ports


def inferred_connections(services: dict) -> dict[tuple[str, str, str], list[str]]:
    """Return {(source, target, port): [variable names]}."""
    found: dict[tuple[str, str, str], list[str]] = {}
    for source, service in services.items():
        for variable, value in environment(service).items():
            if SENSITIVE_SEGMENTS & set(re.split(r"[^A-Z0-9]+", variable.upper())):
                continue
            for target in services:
                if target == source:
                    continue
                for port in used_ports(variable, value, target):
                    names = found.setdefault((source, target, port), [])
                    if variable not in names:
                        names.append(variable)
    return dict(sorted(found.items()))


def network_group(service: dict, declared: dict, texts: dict[str, str]) -> str:
    """Return the title of the box of a service: the set of its networks."""
    names = sorted(service.get("networks") or [])
    if not names:
        mode = service.get("network_mode")
        return f"network_mode: {mode}" if mode else ""
    notes = [
        f"{name} ({texts['compose_internal']})"
        if (declared.get(name) or {}).get("internal")
        else name
        for name in names
    ]
    return texts["compose_network"].replace("{name}", ", ".join(notes))


def render_mermaid(
    data: dict, connections: dict, title: str, texts: dict[str, str]
) -> str:
    services, declared = data["services"], data.get("networks") or {}
    ids = {name: f"s{index}" for index, name in enumerate(sorted(services))}
    groups: dict[str, list[str]] = {}
    for name in sorted(services):
        group = network_group(services[name], declared, texts)
        groups.setdefault(group, []).append(name)
    # Mermaid titles do not decode entities and treat "<...>" as HTML.
    title = title.replace("<", "‹").replace(">", "›")
    lines = ["---", f"title: {json.dumps(title, ensure_ascii=False)}"]
    lines += ["config:", "  look: classic", "---", "flowchart LR"]
    for index, (group, members) in enumerate(sorted(groups.items())):
        nodes = [
            f'{ids[name]}["{node_label(name, services[name], texts)}"]'
            for name in members
        ]
        if group:
            lines.append(f'  subgraph g{index}["{mermaid_label(display_text(group))}"]')
            lines += [f"    {node}" for node in nodes]
            lines.append("  end")
        else:
            lines += [f"  {node}" for node in nodes]
    for source, target, port in connections:
        label = f"({texts['status_inferred']})"
        if port:
            label = f"{texts['column_port'].lower()} {port} {label}"
        lines.append(
            f'  {ids[source]} -.->|"{mermaid_label(label)}"| {ids[target]}'
        )
    return "\n".join(lines) + "\n"


def connection_rows(connections: dict, texts: dict[str, str]) -> list[tuple]:
    return [
        (
            source,
            target,
            port or "-",
            texts["status_inferred"],
            ", ".join(f"services.{source}.environment.{v}" for v in variables),
        )
        for (source, target, port), variables in connections.items()
    ]


def render_markdown(
    data: dict, connections: dict, title: str, diagram: str, texts: dict[str, str]
) -> str:
    text = f"# {table_cell(title)}\n\n```mermaid\n{diagram}```\n\n"
    text += f"## {table_cell(texts['legend_title'])}\n\n"
    for key in ("compose_legend", "compose_inferred_note"):
        text += f"- {table_cell(texts[key])}\n"
    if connections:
        names = ("source", "target", "port", "status", "evidence")
        columns = [texts[f"column_{name}"] for name in names]
        rows = connection_rows(connections, texts)
        text += f"\n## {table_cell(texts['interfaces_title'])}\n\n"
        text += markdown_table(columns, rows)
    names = ("service", "starts_after", "profiles")
    rows = [
        (
            name,
            ", ".join(sorted(service.get("depends_on") or [])) or "-",
            ", ".join(map(str, service.get("profiles") or [])) or "-",
        )
        for name, service in sorted(data["services"].items())
    ]
    text += f"\n## {table_cell(texts['compose_services'])}\n\n"
    return text + markdown_table([texts[f"column_{n}"] for n in names], rows)


def render_outputs(data: dict, source: str, texts: dict[str, str]) -> dict[str, str]:
    connections = inferred_connections(data["services"])
    if len(connections) > MERMAID_MAX_EDGES:
        raise RuntimeError(
            f"{len(connections)} connections and Mermaid draws at most "
            f"{MERMAID_MAX_EDGES} arrows"
        )
    name = display_text(str(data.get("name") or source))
    title = texts["compose_title"].replace("{name}", name)
    diagram = render_mermaid(data, connections, title, texts)
    if len(diagram) > MERMAID_MAX_CHARACTERS:
        raise RuntimeError(
            f"the diagram needs {len(diagram)} characters and Mermaid draws at most "
            f"{MERMAID_MAX_CHARACTERS} characters"
        )
    markdown = render_markdown(data, connections, title, diagram, texts)
    return {"mmd": diagram, "md": markdown}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Draw the services and networks of a Compose project."
    )
    parser.add_argument(
        "--input", required=True, help=f"JSON written by: {CONFIG_COMMAND}"
    )
    parser.add_argument(
        "--output",
        default="compose",
        help="Output path without extension, or an output filename, relative to the "
        "current directory.",
    )
    parser.add_argument("--format", default="all", choices=("all", *ALL_FORMATS))
    parser.add_argument(
        "--lang",
        default=None,
        help="Language of the fixed texts. Defaults to the one in assets/locales.json.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        check_output(args.output)
        texts = load_texts(args.lang)
        path = resolve_argument(args.input, "--input")
        outputs = render_outputs(load_compose(path), path.name, texts)
    except ValueError as exc:
        print(f"Error: {display_text(str(exc))}", file=sys.stderr)
        return 2
    except RuntimeError as exc:
        print(f"Error while generating diagram: {display_text(str(exc))}", file=sys.stderr)
        return 1

    try:
        output_path = safe_output(args.output, Path.cwd())
        formats = ALL_FORMATS if args.format == "all" else (args.format,)
        refuse_links(add_extension(output_path, name) for name in formats)
        for name in formats:
            output_file = add_extension(output_path, name)
            output_file.write_text(outputs[name], encoding="utf-8")
            print(f"Generated diagram: {display_text(str(output_file))}")
    except (OSError, RuntimeError) as exc:
        print(f"Error while generating diagram: {display_text(str(exc))}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
