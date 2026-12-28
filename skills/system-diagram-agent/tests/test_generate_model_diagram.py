import copy
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = SKILL_DIR / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import generate_model_diagram as MODULE  # noqa: E402
import generate_project_structure as STRUCTURE  # noqa: E402

SCRIPT = SCRIPTS_DIR / "generate_model_diagram.py"
TEXTS = STRUCTURE.load_texts("en")


def element(element_id: str, kind: str, name: str, **extra: str) -> dict:
    return {"id": element_id, "kind": kind, "name": name, **extra}


def flow(source: str, target: str, label: str, status: str = "verified") -> dict:
    item = {"from": source, "to": target, "label": label}
    if status:
        item["status"] = status
    if status == "verified":
        item["evidence"] = f"orders/{source}.py"
    return item


DFD = {
    "type": "dfd",
    "title": "Level 0 DFD: Store (current)",
    "elements": [
        element("buyer", "external", "Buyer"),
        element("payments", "external", "Payment gateway"),
        element("p1", "process", "Take order", number="1"),
        element("p2", "process", "Charge order", number="2"),
        element("p3", "process", "Confirm order", number="3"),
        element("orders", "store", "Orders"),
    ],
    "relationships": [
        flow("buyer", "p1", "Order details"),
        flow("p1", "orders", "Pending order"),
        flow("orders", "p2", "Amount due"),
        flow("p2", "payments", "Charge request"),
        flow("payments", "p2", "Charge result"),
        flow("p2", "orders", "Payment status"),
        flow("orders", "p3", "Paid order"),
        flow("p3", "buyer", "Order confirmation", "inferred"),
    ],
}

THREAT = {
    "type": "threat-dfd",
    "title": "Threat model: Store, level 0 DFD (current)",
    "elements": [
        element("buyer", "external", "Buyer"),
        element("payments", "external", "Payment gateway"),
        element("backend", "boundary", "Store backend"),
        element("p1", "process", "Take order", number="1", parent="backend"),
        element("p2", "process", "Charge order", number="2", parent="backend"),
        element("orders", "store", "Orders", parent="backend"),
    ],
    "relationships": [
        flow("buyer", "p1", "Order details"),
        flow("p1", "orders", "Pending order"),
        flow("orders", "p2", "Amount due"),
        flow("p2", "payments", "Charge request"),
        flow("payments", "p2", "Charge result"),
        flow("p2", "orders", "Payment status", "inferred"),
    ],
}


def seen(element_id: str, kind: str, name: str, **extra: str) -> dict:
    """An element with evidence, for the types that ask for it."""
    proof = {"status": "verified", "evidence": f"infra/{element_id}.yaml"}
    return element(element_id, kind, name, **{**proof, **extra})


NETWORK = {
    "type": "network",
    "title": "Logical network: Store (production)",
    "notes": ["No arrow: not allowed."],
    "elements": [
        element("internet", "external", "Internet"),
        element("office", "host", "Office network", detail="198.51.100.0/24"),
        element("vnet", "zone", "Virtual network 10.0.0.0/16"),
        element(
            "public",
            "zone",
            "Public subnet 10.0.1.0/24",
            parent="vnet",
            detail="default route: internet gateway",
        ),
        element("lb", "host", "Load balancer", parent="public"),
        element("nat", "host", "NAT gateway", parent="public"),
        element(
            "app",
            "zone",
            "Private subnet 10.0.2.0/24",
            parent="vnet",
            detail="default route: NAT gateway",
        ),
        element("api", "host", "API hosts", parent="app"),
        element(
            "data",
            "zone",
            "Private subnet 10.0.3.0/24",
            parent="vnet",
            detail="no default route",
        ),
        element("db", "host", "Database hosts", parent="data"),
    ],
    "relationships": [
        flow("internet", "lb", "TCP 443"),
        flow("office", "lb", "TCP 8443", "inferred"),
        flow("lb", "api", "TCP 8080"),
        flow("api", "db", "TCP 5432"),
        flow("app", "nat", "TCP 443"),
    ],
}

DEPLOYMENT = {
    "type": "deployment",
    "title": "Deployment: Store (production)",
    "elements": [
        seen("client", "device", "Buyer's computer"),
        seen("browser", "execution_environment", "Web browser", parent="client"),
        seen("spa", "artifact", "store-web.js", parent="browser"),
        seen("region", "node", "Cloud region"),
        seen("host", "device", "Application host (x2)", parent="region"),
        seen("engine", "execution_environment", "Docker Engine", parent="host"),
        seen("api", "artifact", "store-api image", parent="engine"),
        seen(
            "pg", "execution_environment", "Managed PostgreSQL 16", parent="region"
        ),
        seen("schema", "artifact", "orders schema", parent="pg"),
        seen("gateway", "node", "Payment gateway", detail="(external)"),
    ],
    "relationships": [
        flow("browser", "host", "HTTPS, 443"),
        flow("engine", "pg", "PostgreSQL, 5432"),
        flow("engine", "gateway", "HTTPS, 443", "inferred"),
    ],
}


def kube(element_id: str, object_type: str, name: str, parent: str) -> dict:
    return seen(element_id, "object", name, object_type=object_type, parent=parent)


INFRASTRUCTURE = {
    "type": "infrastructure",
    "title": "Kubernetes objects: Store (declared in overlays/production)",
    "elements": [
        seen("internet", "external", "Internet"),
        seen("cluster", "group", "Cluster"),
        seen("shop", "group", "Namespace: shop", parent="cluster"),
        kube("gw", "Gateway", "public", "shop"),
        kube("route", "HTTPRoute", "store", "shop"),
        kube("websvc", "Service", "web", "shop"),
        kube("web", "Deployment", "web (x3)", "shop"),
        kube("apisvc", "Service", "api", "shop"),
        kube("api", "Deployment", "api (x2)", "shop"),
        seen("data", "group", "Namespace: data", parent="cluster"),
        kube("dbsvc", "Service", "orders-db", "data"),
        kube("db", "StatefulSet", "orders-db (x1)", "data"),
    ],
    "relationships": [
        flow("internet", "gw", "HTTPS 443"),
        flow("gw", "route", "parentRefs"),
        flow("route", "websvc", "backendRefs, port 80"),
        flow("websvc", "web", "selector app=web"),
        flow("web", "apisvc", "HTTP 8080"),
        flow("apisvc", "api", "selector app=api"),
        flow("api", "dbsvc", "TCP 5432", "inferred"),
        flow("dbsvc", "db", "selector app=orders-db"),
    ],
}


def mermaid(data: dict) -> str:
    return MODULE.render_mermaid(MODULE.parse_model(data), TEXTS)


def drawn(diagram: str) -> tuple[list, list]:
    """Return the nodes with their box and the arrows of a flowchart, by text."""
    node = re.compile(
        r'(\w+) ?(\(\(|\(\[|\[\(|\[/|\[|\(|\{)"(.*?)"(?:\)\)|\]\)|\)\]|/\]|\]|\)|\})'
    )
    boxes: list[str] = []
    texts: dict[str, str] = {}
    shapes: dict[str, str] = {}
    keys, lines = [], []
    for line in diagram.split("flowchart LR\n")[1].splitlines():
        line = re.sub(r"#(\d+);", lambda m: chr(int(m[1])), line.strip())
        named = re.fullmatch(r"(\w+)@\{ shape: ([\w-]+) \}", line)
        if named:
            shapes[named[1]] = named[2]
        for key, opener, text in node.findall(line):
            texts[key] = text
            shapes[key] = opener
            keys.append((key, boxes[-1] if boxes else ""))
        if line.startswith("subgraph "):
            boxes.append(texts[keys[-1][0]])
        elif line == "end":
            boxes.pop()
        lines.append(node.sub(r"\1", line))
    arrow = re.compile(r'(\w+) (-\.?->)(?:\|"(.*?)"\|)? (\w+)')
    ends = {key: (box, texts[key]) for key, box in keys}
    arrows = [
        (ends[source], kind, label or "", ends[target])
        for source, kind, label, target in (
            match.groups() for match in map(arrow.fullmatch, lines) if match
        )
    ]
    return sorted((texts[k], box, shapes[k]) for k, box in keys), sorted(arrows)


def reference(name: str, index: int = 0) -> dict:
    """Return a JSON model of the script section of a reference."""
    text = (SKILL_DIR / f"references/{name}.md").read_text(encoding="utf-8")
    section = text.split("## Generating the diagram with the script\n")[1]
    block = section.split("\n## ")[0].split("```json\n")[index + 1]
    return json.loads(block.split("```")[0])


def reference_diagram(name: str, heading: str, index: int = 0) -> str:
    text = (SKILL_DIR / f"references/{name}.md").read_text(encoding="utf-8")
    block = text.split(f"\n## {heading}\n")[1].split("```mermaid\n")[index + 1]
    return block.split("```")[0]


def by_id(data: dict, element_id: str) -> dict:
    return next(item for item in data["elements"] if item["id"] == element_id)


class ModelTestCase(unittest.TestCase):
    def setUp(self) -> None:
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        self.root = Path(temp_dir.name)
        self.dfd = copy.deepcopy(DFD)
        self.threat = copy.deepcopy(THREAT)

    def run_cli(self, data: object, *args: str) -> subprocess.CompletedProcess:
        text = data if isinstance(data, str) else json.dumps(data)
        (self.root / "model.json").write_text(text, encoding="utf-8")
        return subprocess.run(
            [sys.executable, str(SCRIPT), "--input", "model.json", *args],
            cwd=self.root,
            capture_output=True,
            encoding="utf-8",
        )

    def assert_rejected(self, data: object, message: str) -> None:
        result = self.run_cli(data)
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertTrue(result.stderr.startswith("Error: "), result.stderr)
        self.assertIn(message, result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertEqual([p.name for p in self.root.iterdir()], ["model.json"])


class DataFlowTests(ModelTestCase):
    def test_cli_generates_mmd_and_md(self) -> None:
        self.dfd["notes"] = ["The <queue> is not drawn."]
        result = self.run_cli(self.dfd)

        self.assertEqual((result.returncode, result.stderr), (0, ""))
        diagram = (self.root / "model-diagram.mmd").read_text(encoding="utf-8")
        markdown = (self.root / "model-diagram.md").read_text(encoding="utf-8")
        self.assertIn(f"```mermaid\n{diagram}```", markdown)
        self.assertIn("# Level 0 DFD: Store (current)", markdown)
        self.assertIn(TEXTS["model_legend_dfd"], markdown)
        self.assertIn("- The &lt;queue&gt; is not drawn.", markdown)
        self.assertIn(
            "| Buyer | Order details | 1 Take order | verified | orders/buyer.py |",
            markdown,
        )
        self.assertIn(
            "| 3 Confirm order | Order confirmation | Buyer | inferred | - |",
            markdown,
        )
        self.assertNotIn(TEXTS["trust_boundary"].split("{")[0], markdown)

    def test_format_and_lang(self) -> None:
        result = self.run_cli(
            self.dfd, "--format", "md", "--lang", "es", "--output", "out/dfd.md"
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual([p.name for p in (self.root / "out").iterdir()], ["dfd.md"])
        markdown = (self.root / "out/dfd.md").read_text(encoding="utf-8")
        self.assertIn("## Relaciones", markdown)
        self.assertIn("(inferida)", markdown)

    def test_dfd_example_matches_the_guide_shapes(self) -> None:
        lines = mermaid(self.dfd).splitlines()

        self.assertIn('  n0["Buyer"]', lines)
        self.assertIn('  n2(("1<br/>Take order"))', lines)
        self.assertIn('  n5["Orders"]', lines)
        self.assertIn("  n5@{ shape: datastore }", lines)
        self.assertIn('  n0 -->|"Order details"| n2', lines)
        self.assertEqual(lines[1], 'title: "Level 0 DFD: Store (current)"')

    def test_named_shape_keeps_its_label_outside_the_shape_block(self) -> None:
        self.dfd["elements"][5]["name"] = "__init__"
        diagram = mermaid(self.dfd)

        self.assertIn('n5["__init__"]\n  n5@{ shape: datastore }\n', diagram)
        self.assertNotIn("label:", diagram)

    def test_unverified_is_the_default_dashed_and_named(self) -> None:
        self.dfd["relationships"][0] = flow("buyer", "p1", "Order", "")
        self.dfd["relationships"][1] = flow("p1", "orders", "Pending order", "inferred")
        diagram = mermaid(self.dfd)

        self.assertIn('n0 -.->|"Order (unverified)"| n2', diagram)
        self.assertIn('n2 -.->|"Pending order (inferred)"| n5', diagram)

    def test_look_classic_is_always_set(self) -> None:
        for data in (self.dfd, self.threat):
            self.assertIn("config:\n  look: classic\n---\nflowchart LR\n", mermaid(data))

    def test_rejects_flow_without_a_process(self) -> None:
        self.dfd["relationships"].append(flow("buyer", "orders", "Order"))
        self.assert_rejected(self.dfd, "needs a process")

    def test_rejects_flow_back_to_its_process(self) -> None:
        self.dfd["relationships"].append(flow("p1", "p1", "Order"))
        self.assert_rejected(self.dfd, "cannot return")

    def test_rejects_duplicate_process_number(self) -> None:
        self.dfd["elements"][3]["number"] = "1"
        self.assert_rejected(self.dfd, "number '1'")

    def test_rejects_process_without_number(self) -> None:
        del self.dfd["elements"][2]["number"]
        self.assert_rejected(self.dfd, "'number' is required")

    def test_rejects_unnamed_flow(self) -> None:
        del self.dfd["relationships"][0]["label"]
        self.assert_rejected(self.dfd, "'label' is required")

    def test_rejects_verified_relationship_without_evidence(self) -> None:
        del self.dfd["relationships"][0]["evidence"]
        self.assert_rejected(self.dfd, "needs 'evidence'")

    def test_element_evidence_is_an_unknown_key_in_a_dfd(self) -> None:
        self.dfd["elements"][0]["evidence"] = "orders/routes.py"
        self.assert_rejected(self.dfd, "unknown keys: evidence")

    def test_warns_about_process_without_output(self) -> None:
        del self.dfd["relationships"][7]
        result = self.run_cli(self.dfd)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            result.stderr, "Warning: process 'Confirm order' has no output.\n"
        )
        self.assertTrue((self.root / "model-diagram.mmd").is_file())

    def test_warns_about_external_without_a_flow(self) -> None:
        self.dfd["elements"].append(element("admin", "external", "Admin"))
        result = self.run_cli(self.dfd)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "Warning: external 'Admin' has no flow.\n")

    def test_process_number_is_digits_and_dots(self) -> None:
        for number in ("D1", "E1", "F1", "1.", ".1", "1..2", "-1", "\u0661"):
            with self.subTest(number=number):
                self.dfd["elements"][2]["number"] = number
                self.assert_rejected(self.dfd, "'number' must be digits")
        self.dfd["elements"][2]["number"] = "1.2.10"
        self.assertIn('n2(("1.2.10<br/>Take order"))', mermaid(self.dfd))

    def test_nine_processes_give_no_warning(self) -> None:
        for index in range(4, 10):
            key = f"p{index}"
            self.dfd["elements"].append(element(key, "process", key, number=str(index)))
            self.dfd["relationships"] += [
                flow("buyer", key, "In"),
                flow(key, "buyer", "Out"),
            ]

        self.assertEqual(MODULE.check_dfd(MODULE.parse_model(self.dfd)), [])

    def test_warns_about_missing_input_and_writer(self) -> None:
        self.dfd["elements"] += [
            element("p4", "process", "Report sales", number="4"),
            element("log", "store", "Log"),
        ]
        self.dfd["relationships"].append(flow("log", "p4", "Entries"))
        self.dfd["relationships"].append(flow("p4", "buyer", "Report"))
        del self.dfd["relationships"][-2]["evidence"]
        self.dfd["relationships"][-2]["status"] = "inferred"
        self.dfd["relationships"].append(flow("p4", "p1", "Totals"))
        self.dfd["elements"].append(element("p5", "process", "Purge", number="5"))
        self.dfd["relationships"].append(flow("p5", "buyer", "Notice"))

        self.assertEqual(
            MODULE.check_dfd(MODULE.parse_model(self.dfd)),
            ["store 'Log' has no writer", "process 'Purge' has no input"],
        )

    def test_markdown_title_is_escaped(self) -> None:
        self.dfd["title"] = "Store <b> | x"
        markdown = MODULE.render_markdown(MODULE.parse_model(self.dfd), TEXTS)

        self.assertTrue(markdown.startswith("# Store &lt;b&gt; \\| x\n"), markdown)

    def test_uses_the_shared_markdown_table(self) -> None:
        self.assertIs(MODULE.markdown_table, STRUCTURE.markdown_table)

    def test_warns_about_stores_and_too_many_processes(self) -> None:
        self.dfd["elements"].append(element("log", "store", "Log"))
        for index in range(4, 11):
            key = f"p{index}"
            self.dfd["elements"].append(
                element(key, "process", key, number=str(index))
            )
            self.dfd["relationships"] += [
                flow("buyer", key, "In"),
                flow(key, "buyer", "Out"),
            ]
        self.dfd["relationships"].append(flow("p1", "log", "Entry"))
        warnings = MODULE.check_dfd(MODULE.parse_model(self.dfd))

        self.assertEqual(
            warnings,
            [
                "store 'Log' has no reader",
                "10 processes; the reference keeps six to nine per diagram",
            ],
        )


class BoundaryTests(ModelTestCase):
    def test_boundary_is_dashed_and_titled(self) -> None:
        diagram = mermaid(self.threat)

        self.assertIn('  subgraph n2["Trust boundary: Store backend"]\n', diagram)
        self.assertIn(
            "  style n2 fill:none,stroke:#b00020,stroke-width:2px,"
            "stroke-dasharray:6 4\n",
            diagram,
        )
        self.assertIn('    n5["D1 Orders"]\n    n5@{ shape: datastore }\n  end', diagram)

    def test_threat_identifiers_follow_the_model_order(self) -> None:
        self.threat["elements"].append(
            element("log", "store", "Log", parent="backend")
        )
        self.threat["relationships"].append(flow("p1", "log", "Entry"))
        diagram = mermaid(self.threat)

        for text in (
            '"E1 Buyer"',
            '"E2 Payment gateway"',
            '(("1<br/>Take order"))',
            '"D2 Log"',
            '|"F1 Order details"|',
            '|"F6 Payment status (inferred)"|',
            '|"F7 Entry"|',
        ):
            self.assertIn(text, diagram)
        markdown = MODULE.render_markdown(MODULE.parse_model(self.threat), TEXTS)
        self.assertIn("| E1 Buyer | F1 Order details | 1 Take order |", markdown)

    def test_element_has_one_parent_and_is_written_once(self) -> None:
        self.threat["elements"].append(element("edge", "boundary", "Edge"))
        self.threat["elements"][2]["parent"] = "edge"
        diagram = mermaid(self.threat)

        for node_id in ("n0", "n3", "n5"):
            self.assertEqual(diagram.count(f'{node_id}["') + diagram.count(f"{node_id}(("), 1)
        self.assertIn('  subgraph n6["Trust boundary: Edge"]\n    subgraph n2[', diagram)
        for node_id in ("n2", "n6"):
            self.assertIn(f"  style {node_id} {MODULE.BOUNDARY_STYLE}\n", diagram)
        self.threat["elements"][0]["parent"] = ["backend", "edge"]
        self.assert_rejected(self.threat, "'parent' must be a string")

    def test_threat_model_keeps_the_data_flow_rules(self) -> None:
        del self.threat["relationships"][4]
        del self.threat["relationships"][3]
        warnings = MODULE.check_threat(MODULE.parse_model(self.threat))
        self.assertEqual(warnings, ["external 'Payment gateway' has no flow"])
        self.threat["relationships"].append(flow("buyer", "orders", "Order"))
        self.assert_rejected(self.threat, "needs a process")

    def test_boundary_title_is_encoded(self) -> None:
        self.threat["elements"][2]["name"] = 'a"]b'
        title = STRUCTURE.mermaid_label('Trust boundary: a"]b')

        self.assertIn(f'subgraph n2["{title}"]\n', mermaid(self.threat))

    def test_threat_model_needs_a_boundary(self) -> None:
        self.dfd["type"] = "threat-dfd"
        self.assert_rejected(self.dfd, "at least one trust boundary")

    def test_dfd_has_no_boundaries(self) -> None:
        self.threat["type"] = "dfd"
        self.assert_rejected(self.threat, "'kind' must be one of")

    def test_rejects_empty_box(self) -> None:
        self.threat["elements"].append(element("edge", "boundary", "Edge"))
        self.assert_rejected(self.threat, "nothing inside")

    def test_rejects_unknown_parent_and_parent_cycle(self) -> None:
        self.threat["elements"][0]["parent"] = "nowhere"
        self.assert_rejected(self.threat, "unknown parent 'nowhere'")
        del self.threat["elements"][0]["parent"]
        self.threat["elements"].append(
            element("edge", "boundary", "Edge", parent="backend")
        )
        self.threat["elements"][2]["parent"] = "edge"
        self.assert_rejected(self.threat, "cycle")

    def test_rejects_kind_not_allowed_in_its_parent(self) -> None:
        self.threat["elements"][0]["parent"] = "p1"
        self.assert_rejected(self.threat, "kind 'external' is not allowed inside kind 'process'")

    def test_rejects_arrow_to_a_box(self) -> None:
        self.threat["relationships"].append(flow("p1", "backend", "Order"))
        self.assert_rejected(self.threat, "contains other elements")


class NetworkTests(ModelTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.network = copy.deepcopy(NETWORK)

    def test_arrow_can_start_at_a_zone(self) -> None:
        diagram = mermaid(self.network)

        self.assertIn(
            '    subgraph n6["Private subnet 10.0.2.0/24<br/>'
            'default route: NAT gateway"]\n',
            diagram,
        )
        self.assertIn('n6 -->|"TCP 443"| n5', diagram)
        self.network["relationships"].append(flow("nat", "data", "TCP 22"))
        self.assertIn('n5 -->|"TCP 22"| n8', mermaid(self.network))

    def test_detail_is_a_second_line(self) -> None:
        self.assertIn('  n1["Office network<br/>198.51.100.0/24"]\n', mermaid(self.network))

    def test_rejects_arrow_between_an_element_and_its_own_box(self) -> None:
        for source, target in (("vnet", "api"), ("api", "app"), ("app", "vnet")):
            with self.subTest(source=source, target=target):
                data = copy.deepcopy(NETWORK)
                data["relationships"].append(flow(source, target, "TCP 1"))
                self.assert_rejected(data, "nesting already joins them")

    def test_arrow_can_return_to_its_box(self) -> None:
        self.network["relationships"].append(flow("app", "app", "TCP 1"))

        self.assertIn('n6 -->|"TCP 1"| n6', mermaid(self.network))

    def test_network_elements_have_no_status(self) -> None:
        self.network["elements"][0]["status"] = "inferred"
        self.assert_rejected(self.network, "unknown keys: status")

    def test_new_boxes_are_not_dashed(self) -> None:
        for data in (NETWORK, DEPLOYMENT, INFRASTRUCTURE):
            self.assertNotIn("  style ", mermaid(data))


class DeploymentTests(ModelTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.deployment = copy.deepcopy(DEPLOYMENT)

    def test_rejects_path_that_ends_at_an_artifact(self) -> None:
        for source, target in (("browser", "api"), ("spa", "host")):
            with self.subTest(source=source, target=target):
                data = copy.deepcopy(DEPLOYMENT)
                data["relationships"].append(flow(source, target, "HTTPS"))
                self.assert_rejected(data, "joins nodes, not artifacts")

    def test_rejects_artifact_outside_a_node(self) -> None:
        del self.deployment["elements"][2]["parent"]
        self.deployment["elements"][1]["kind"] = "node"
        self.assert_rejected(self.deployment, "must be inside a node")

    def test_node_without_content_is_a_plain_node(self) -> None:
        self.deployment["elements"].append(seen("dns", "device", "DNS"))
        diagram = mermaid(self.deployment)

        self.assertIn('  n10["«device» DNS"]\n', diagram)
        self.assertIn('  n9["Payment gateway<br/>(external)"]\n', diagram)

    def test_unverified_element_is_named_in_its_text(self) -> None:
        for index in (0, 2, 9):
            del self.deployment["elements"][index]["status"]
        self.deployment["elements"][1]["status"] = "inferred"
        diagram = mermaid(self.deployment)

        for text in (
            'subgraph n0["«device» Buyer\'s computer (unverified)"]',
            'subgraph n1["«executionEnvironment» Web browser (inferred)"]',
            'n2["«artifact»<br/>store-web.js (unverified)"]',
            'n9["Payment gateway (unverified)<br/>(external)"]',
        ):
            self.assertIn(text, diagram)

    def test_rejects_verified_element_without_evidence(self) -> None:
        del self.deployment["elements"][0]["evidence"]
        self.assert_rejected(self.deployment, "a verified element needs 'evidence'")

    def test_element_table_lists_every_element(self) -> None:
        self.deployment["elements"][9]["status"] = "inferred"
        del self.deployment["elements"][9]["evidence"]
        markdown = MODULE.render_markdown(MODULE.parse_model(self.deployment), TEXTS)

        table = markdown.split("## Elements\n")[1].split("## Relationships")[0]
        self.assertEqual(table.count("| verified | infra/"), 9)
        self.assertIn("| Payment gateway | inferred | - |", table)
        network = MODULE.parse_model(NETWORK)
        self.assertNotIn("## Elements", MODULE.render_markdown(network, TEXTS))


class InfrastructureTests(ModelTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.infrastructure = copy.deepcopy(INFRASTRUCTURE)

    def test_object_type_is_the_first_line_and_names_the_row(self) -> None:
        del self.infrastructure["elements"][3]["status"]
        model = MODULE.parse_model(self.infrastructure)

        self.assertIn('n3["Gateway<br/>public (unverified)"]', mermaid(self.infrastructure))
        self.assertIn(
            "| Gateway public | parentRefs | HTTPRoute store |",
            MODULE.render_markdown(model, TEXTS),
        )

    def test_rejects_arrow_to_a_group(self) -> None:
        self.infrastructure["relationships"].append(flow("api", "data", "TCP 1"))
        self.assert_rejected(self.infrastructure, "contains other elements")

    def test_warns_above_twenty_infrastructure_nodes(self) -> None:
        # Nine drawn nodes; the three boxes are not counted.
        self.infrastructure["elements"] += [
            seen(f"x{i}", "object", f"x{i}") for i in range(11)
        ]
        check = MODULE.check_infrastructure
        self.assertEqual(check(MODULE.parse_model(self.infrastructure)), [])
        self.infrastructure["elements"].append(seen("y", "object", "y"))
        self.assertEqual(
            check(MODULE.parse_model(self.infrastructure)),
            ["21 nodes; the reference keeps about twenty"],
        )


class ReferenceExampleTests(unittest.TestCase):
    def test_new_reference_models_draw_the_reference_diagrams(self) -> None:
        for name, index, heading, block in (
            ("c4-diagrams", 0, "Examples", 0),
            ("c4-diagrams", 1, "Examples", 1),
            ("navigation-diagrams", 0, "Examples", 1),
            ("data-pipeline-diagrams", 0, "Example", 0),
            ("data-pipeline-diagrams", 1, "Example", 1),
            ("event-driven-diagrams", 0, "Examples", 1),
        ):
            with self.subTest(name=name, index=index):
                expected = reference_diagram(name, heading, block)
                diagram = mermaid(reference(name, index))
                if name == "event-driven-diagrams":
                    # The script wraps no label and writes the status by itself.
                    expected = expected.replace("<br/>(idempotent", " (idempotent")
                    expected = expected.replace("(consumer inferred)", "(inferred)")
                    expected, diagram = (
                        re.sub(r'\|"[^"]*"\|', lambda m: m[0].replace("<br/>", " "), t)
                        for t in (expected, diagram)
                    )
                self.assertEqual(drawn(diagram), drawn(expected))


class C4Tests(ModelTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.containers = reference("c4-diagrams")
        self.components = reference("c4-diagrams", 1)

    def test_brackets_are_written_as_entities(self) -> None:
        diagram = mermaid(self.containers)

        self.assertRegex(diagram, r'subgraph n\d\["Store #91;Software system#93;"\]')
        self.assertIn("#91;Container: PostgreSQL schema#93;", diagram)
        self.assertIn('"Places orders in<br/>#91;HTTPS#93;"', diagram)
        markdown = MODULE.render_markdown(MODULE.parse_model(self.containers), TEXTS)
        self.assertIn("Places orders in \\[HTTPS\\]", markdown)
        self.assertIn("## Elements", markdown)

    def test_rejects_container_without_technology(self) -> None:
        for data, key in ((self.containers, "api"), (self.components, "svc")):
            with self.subTest(key=key):
                del by_id(data, key)["technology"]
                self.assert_rejected(data, "'technology'")

    def test_rejects_relationship_between_containers_without_protocol(self) -> None:
        item = next(r for r in self.containers["relationships"] if r["to"] == "db")
        del item["technology"]
        self.assert_rejected(self.containers, "needs its 'technology'")

    def test_rejects_two_boundaries(self) -> None:
        self.containers["elements"] += [
            element("other", "system", "Other"),
            element(
                "x", "container", "X", parent="other", technology="Go", description="x"
            ),
        ]
        self.assert_rejected(self.containers, "exactly one system")
        self.components["elements"] += [
            element("other", "container", "Other", technology="Go"),
            element("y", "component", "Y", parent="other", technology="Go"),
        ]
        self.assert_rejected(self.components, "exactly one container")

    def test_rejects_component_in_a_container_diagram(self) -> None:
        by_id(self.containers, "worker")["kind"] = "component"
        self.assert_rejected(self.containers, "'kind' must be one of")

    def test_rejects_container_outside_the_system(self) -> None:
        del by_id(self.containers, "db")["parent"]
        self.assert_rejected(self.containers, "must be inside a box")

    def test_rejects_outside_element_not_connected_to_the_inside(self) -> None:
        self.containers["elements"].append(element("crm", "external", "CRM"))
        self.containers["relationships"].append(flow("buyer", "crm", "Writes to"))
        self.assert_rejected(self.containers, "'CRM' is not connected")

    def test_rejects_inside_element_without_description(self) -> None:
        for data, key in ((self.containers, "api"), (self.components, "svc")):
            with self.subTest(key=key):
                del by_id(data, key)["description"]
                self.assert_rejected(data, "needs a 'description'")

    def test_warns_above_ten_elements_inside(self) -> None:
        check = MODULE.TYPES["c4-container"].check
        for index in range(6):
            key = f"x{index}"
            self.containers["elements"].append(
                element(
                    key,
                    "container",
                    key,
                    parent="store",
                    technology="Go",
                    description="d",
                )
            )
        warnings = check(MODULE.parse_model(self.containers))
        self.assertEqual(len(warnings), 1)
        self.assertIn("11 elements inside", warnings[0])

    def test_module_is_an_inner_frame_of_the_container(self) -> None:
        data = self.components
        data["elements"].append(
            element("orders", "module", "orders", parent="api", status="verified")
        )
        data["elements"][-1]["evidence"] = "settings.gradle"
        by_id(data, "svc")["parent"] = "orders"
        diagram = mermaid(data)

        self.assertRegex(diagram, r'    subgraph n\d+\["orders #91;Module#93;"\]')
        del by_id(data, "orders")["parent"]
        self.assert_rejected(data, "must be inside a box")


class NavigationTests(ModelTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.navigation = reference("navigation-diagrams")

    def test_conditional_area_has_a_dashed_border(self) -> None:
        self.assertRegex(
            mermaid(self.navigation), r"\n  style n\d+ stroke-dasharray: 5 5\n"
        )
        by_id(self.navigation, "members")["kind"] = "area"
        self.assertNotIn("style ", mermaid(self.navigation))

    def test_rejects_arrow_to_an_area(self) -> None:
        self.navigation["relationships"].append(flow("cart", "members", "Go"))
        self.assert_rejected(self.navigation, "contains other elements")

    def test_rejects_repeated_page_name(self) -> None:
        by_id(self.navigation, "done")["name"] = "Cart"
        self.assert_rejected(self.navigation, "two pages are named 'Cart'")

    def test_arrow_label_is_optional(self) -> None:
        item = self.navigation["relationships"][0]
        del item["label"]
        self.assertRegex(mermaid(self.navigation), r"\n  n\d+ --> n\d+\n")
        del item["status"], item["evidence"]
        self.assertIn(' -.->|"(unverified)"| ', mermaid(self.navigation))

    def test_page_can_point_to_itself(self) -> None:
        self.assertRegex(mermaid(self.navigation), r"(n\d+) -->\|[^|]*\| \1\n")

    def test_stack_and_file_keep_their_text_outside_the_shape(self) -> None:
        self.navigation["elements"] += [
            seen("list", "pagestack", "__init__"),
            seen("pdf", "file", "*x*"),
        ]
        diagram = mermaid(self.navigation)

        for name, shape in (("__init__", "st-rect"), ("*x*", "doc")):
            self.assertRegex(
                diagram,
                rf'(n\d+)\["{re.escape(name)}"\]\n  \1@\{{ shape: {shape} \}}',
            )


class LineageTests(ModelTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.lineage = reference("data-pipeline-diagrams")
        self.columns = reference("data-pipeline-diagrams", 1)

    def test_rejects_arrow_between_two_jobs(self) -> None:
        self.lineage["elements"].append(element("other", "job", "other"))
        self.lineage["relationships"].append(flow("load", "other", "then"))
        self.assert_rejected(self.lineage, "joins two jobs")

    def test_rejects_arrow_from_a_consumer(self) -> None:
        self.lineage["relationships"].append(flow("dash", "fct_orders", "x"))
        self.assert_rejected(self.lineage, "starts at a consumer")

    def test_inferred_derivation_without_label_shows_only_the_status(self) -> None:
        self.assertIn(' -.->|"(inferred)"| ', mermaid(self.lineage))

    def test_warns_above_fifteen_lineage_nodes(self) -> None:
        check = MODULE.TYPES["lineage"].check
        self.lineage["elements"] += [
            element(f"x{i}", "dataset", f"x{i}") for i in range(8)
        ]
        self.assertEqual(check(MODULE.parse_model(self.lineage)), [])
        self.lineage["elements"].append(element("y", "dataset", "y"))
        self.assertEqual(
            check(MODULE.parse_model(self.lineage)),
            ["16 nodes; the reference splits above about fifteen"],
        )

    def test_column_needs_a_table(self) -> None:
        del by_id(self.columns, "o_status")["parent"]
        self.assert_rejected(self.columns, "must be inside a box")

    def test_two_columns_with_the_same_name_are_two_nodes(self) -> None:
        diagram = mermaid(self.columns)

        keys = re.findall(r'(n\d+)\["order_id"\]', diagram)
        self.assertEqual(len(set(keys)), 2)

    def test_topic_is_a_horizontal_cylinder(self) -> None:
        events = reference("event-driven-diagrams")
        self.assertRegex(
            mermaid(events),
            r'(n\d+)\["order-events<br/>[^"]*"\]\n  \1@\{ shape: das \}',
        )


class SafetyTests(ModelTestCase):
    def test_rejects_unknown_type_kind_and_keys(self) -> None:
        cases = (
            (("type",), "mindmap", "'type' must be one of"),
            (("type",), ["dfd"], "'type' must be a string"),
            (("extra",), 1, "unknown keys: extra"),
            (("notes",), "text", "'notes' must be a list"),
            (("notes",), [1], "must be a string"),
            (("elements",), {}, "'elements' must be a list"),
            (("elements",), [], "'elements' is empty"),
            (("elements", 0, "kind"), "actor", "'kind' must be one of"),
            (("elements", 0, "id"), "p1", "duplicate id 'p1'"),
            (("elements", 0, "name"), 3, "'name' must be a string"),
            (("elements", 2, "number"), 1, "'number' must be a string"),
            (("relationships", 0, "status"), [], "'status' must be one of"),
            (("relationships", 0, "from"), "x", "unknown element 'x'"),
            (("relationships", 0, "technology"), "x", "unknown keys: technology"),
        )
        for path, value, message in cases:
            with self.subTest(path=path, value=value):
                data = copy.deepcopy(DFD)
                target = data
                for key in path[:-1]:
                    target = target[key]
                target[path[-1]] = value
                self.assert_rejected(data, message)

    def test_cli_reports_invalid_model_with_exit_code_2(self) -> None:
        for text in ("[1]", "not json", "[" * 100_000):
            with self.subTest(text=text[:10]):
                self.assert_rejected(text, "")
        self.assert_rejected('{"\\ud800": 1}', "unknown keys")
        self.assert_rejected('{"a\\u001b[2J": 1}', "unknown keys: a\ufffd[2J")
        result = self.run_cli(self.dfd, "--output", "out/")
        self.assertEqual(result.returncode, 2)

    def test_special_characters_are_encoded(self) -> None:
        name = 'a"<b>[]{}|`%#\\ end $$x$$'
        self.dfd["elements"][0]["name"] = name
        self.dfd["relationships"][0]["label"] = name
        self.dfd["title"] = 'Store "<b>"'
        diagram = mermaid(self.dfd)

        encoded = STRUCTURE.mermaid_label(name)
        self.assertIn(f'n0["{encoded}"]', diagram)
        self.assertIn(f'|"{encoded}"|', diagram)
        self.assertIn('title: "Store \\"‹b›\\""', diagram)

    def test_markdown_cells_cannot_open_links_or_lines(self) -> None:
        self.dfd["elements"][0]["name"] = "[x](http://a) | <b>"
        self.dfd["relationships"][0]["evidence"] = "a\n| b"
        markdown = MODULE.render_markdown(MODULE.parse_model(self.dfd), TEXTS)

        row = "| \\[x\\](http://a) \\| &lt;b&gt; | Order details | 1 Take order |"
        self.assertIn(f"{row} verified | a \\| b |", markdown)

    def test_rejects_a_repeated_json_key(self) -> None:
        self.assert_rejected(
            '{"type": "dfd", "type": "dfd"}', "repeated key 'type'"
        )
        self.assert_rejected(
            '{"a": [{"b\\u001b": 1, "b\\u001b": 2}]}', "repeated key 'b\ufffd'"
        )

    def test_500_relationships_are_accepted(self) -> None:
        self.dfd["relationships"] += [flow("buyer", "p1", "x")] * 492
        outputs = MODULE.render_outputs(MODULE.parse_model(self.dfd), TEXTS)

        self.assertEqual(outputs["mmd"].count("|\""), 500)

    def test_edge_limit_is_exit_code_1(self) -> None:
        self.dfd["relationships"] += [flow("buyer", "p1", "x")] * 493
        result = self.run_cli(self.dfd)

        self.assertEqual(result.returncode, 1)
        self.assertIn("501 relationships", result.stderr)
        self.assertEqual([p.name for p in self.root.iterdir()], ["model.json"])

    def test_character_limit_and_deep_nesting_are_exit_code_1(self) -> None:
        self.dfd["elements"][0]["name"] = "x" * 50_000
        deep = copy.deepcopy(THREAT)
        for index in range(3000):
            deep["elements"].append(
                element(f"b{index}", "boundary", "b", parent=f"b{index + 1}")
            )
        deep["elements"].append(element("b3000", "boundary", "b"))
        deep["elements"][2]["parent"] = "b0"
        for data, message in (
            (self.dfd, "characters and Mermaid draws at most"),
            (deep, "the boxes are nested too deeply"),
        ):
            result = self.run_cli(data)
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertIn(message, result.stderr)
            self.assertNotIn("Traceback", result.stderr)

    def test_cli_rejects_an_output_that_is_a_link(self) -> None:
        target = self.root / "target"
        target.write_text("keep", encoding="utf-8")
        (self.root / "model-diagram.md").symlink_to(target)
        result = self.run_cli(self.dfd)

        self.assertEqual(result.returncode, 1)
        self.assertIn("symbolic link", result.stderr)
        self.assertEqual(target.read_text(encoding="utf-8"), "keep")
        self.assertFalse((self.root / "model-diagram.mmd").exists())

    def test_every_language_has_the_model_texts(self) -> None:
        locales = json.loads(STRUCTURE.LOCALES_PATH.read_text(encoding="utf-8"))
        keys = (
            "model_legend_dfd",
            "model_legend_threat",
            "model_legend_network",
            "model_legend_deployment",
            "model_legend_infrastructure",
            "keyword_device",
            "keyword_execution_environment",
            "keyword_artifact",
            "elements_title",
            "column_element",
            "trust_boundary",
            "relationships_title",
            "column_from",
            "column_label",
            "column_to",
            "model_legend_c4",
            "model_legend_navigation",
            "model_legend_lineage",
            "model_legend_column_lineage",
            "model_legend_events",
            "type_software_system",
            "type_container",
            "type_component",
            "type_module",
        )
        for language, texts in locales["languages"].items():
            with self.subTest(language=language):
                self.assertLessEqual(set(keys), set(texts))
                self.assertIn("{name}", texts["trust_boundary"])

    def test_reference_models_are_the_tested_ones(self) -> None:
        for name, expected in (
            ("data-flow-diagrams.md", DFD),
            ("threat-model-diagrams.md", THREAT),
            ("network-diagrams.md", NETWORK),
            ("deployment-diagrams.md", DEPLOYMENT),
            ("infrastructure-diagrams.md", INFRASTRUCTURE),
        ):
            text = (SKILL_DIR / "references" / name).read_text(encoding="utf-8")
            block = text.split("## Generating the diagram with the script")[1]
            data = json.loads(block.split("```json\n")[1].split("```")[0])
            self.assertEqual(mermaid(data), mermaid(copy.deepcopy(expected)), name)

    def test_reference_models_draw_the_reference_diagrams(self) -> None:
        for name in ("network", "deployment", "infrastructure"):
            with self.subTest(name=name):
                text = (SKILL_DIR / f"references/{name}-diagrams.md").read_text(
                    encoding="utf-8"
                )
                example = text.split("## Example\n")[1]
                block = example.split("```mermaid\n")[1].split("```")[0]
                script = text.split("## Generating the diagram with the script")[1]
                data = json.loads(script.split("```json\n")[1].split("```")[0])
                self.assertEqual(drawn(mermaid(data)), drawn(block))


class ReviewRuleTests(ModelTestCase):
    def test_execution_environment_holds_nodes_and_devices(self) -> None:
        data = copy.deepcopy(DEPLOYMENT)
        data["elements"] += [
            seen("vm", "node", "VM", parent="engine"),
            seen("tpm", "device", "TPM", parent="engine"),
        ]
        nodes = drawn(mermaid(data))[0]

        box = "«executionEnvironment» Docker Engine"
        self.assertIn(("VM", box, "["), nodes)
        self.assertIn(("«device» TPM", box, "["), nodes)

    def test_column_lineage_needs_a_label(self) -> None:
        columns = reference("data-pipeline-diagrams", 1)
        del columns["relationships"][0]["label"]
        self.assert_rejected(columns, "'label' is required")

    def test_repeated_names_show_their_box_in_the_tables(self) -> None:
        columns = reference("data-pipeline-diagrams", 1)
        markdown = MODULE.render_markdown(MODULE.parse_model(columns), TEXTS)

        self.assertIn(
            r"| order\_id (stg\_orders) | identity | order\_id (fct\_orders) |", markdown
        )
        self.assertIn(r"| amount | aggregation: SUM | total\_paid |", markdown)

        data = copy.deepcopy(INFRASTRUCTURE)
        data["elements"].append(kube("web2", "Service", "web", "data"))
        data["relationships"].append(flow("web2", "db", "x"))
        markdown = MODULE.render_markdown(MODULE.parse_model(data), TEXTS)
        for text in (
            "| Service web (Namespace: shop) | verified |",
            "| Service web (Namespace: data) | verified |",
            "| Service web (Namespace: data) | x | StatefulSet orders-db (x1) |",
        ):
            self.assertIn(text, markdown)

    def test_same_box_or_no_box_is_told_apart_by_id(self) -> None:
        data = copy.deepcopy(INFRASTRUCTURE)
        data["elements"] += [
            kube("web2", "Service", "web", "shop"),
            seen("net2", "external", "Internet"),
        ]
        markdown = MODULE.render_markdown(MODULE.parse_model(data), TEXTS)

        for text in (
            "| Service web (Namespace: shop) (websvc) |",
            "| Service web (Namespace: shop) (web2) |",
            "| Internet (internet) |",
            "| Internet (net2) |",
        ):
            self.assertIn(text, markdown)

    def test_name_that_looks_like_an_added_id_is_still_told_apart(self) -> None:
        data = copy.deepcopy(INFRASTRUCTURE)
        data["elements"] += [
            seen("v1", "external", "API"),
            seen("v2", "external", "API"),
            seen("old", "external", "API (v1)"),
        ]
        names = MODULE.element_names(MODULE.parse_model(data))

        self.assertEqual(
            sorted(name for name in names.values() if name.startswith("API")),
            ["API (v1) (old)", "API (v1) (v1)", "API (v2)"],
        )

    def test_object_type_and_name_that_read_alike_show_their_box(self) -> None:
        data = copy.deepcopy(INFRASTRUCTURE)
        data["elements"] += [
            seen("a", "group", "a", parent="cluster"),
            seen("b", "group", "b", parent="cluster"),
            kube("s1", "Service", "web", "a"),
            seen("s2", "object", "Service web", parent="b"),
        ]
        names = MODULE.element_names(MODULE.parse_model(data)).values()

        self.assertIn("Service web (a)", names)
        self.assertIn("Service web (b)", names)

    def test_component_protocol_across_its_container(self) -> None:
        for source in ("web", "repo"):
            with self.subTest(source=source):
                data = reference("c4-diagrams", 1)
                item = next(r for r in data["relationships"] if r["from"] == source)
                del item["technology"]
                self.assert_rejected(data, "needs its 'technology'")

    def test_protocol_to_a_queue(self) -> None:
        data = reference("c4-diagrams")
        item = next(r for r in data["relationships"] if r["to"] == "events")
        del item["technology"]
        self.assert_rejected(data, "needs its 'technology'")

    def test_ten_elements_inside_give_no_warning(self) -> None:
        data = reference("c4-diagrams")
        data["elements"] += [
            element(
                f"x{i}",
                "container",
                f"x{i}",
                parent="store",
                technology="Go",
                description="d",
            )
            for i in range(5)
        ]

        self.assertEqual(
            MODULE.TYPES["c4-container"].check(MODULE.parse_model(data)), []
        )

    def test_module_needs_no_description(self) -> None:
        data = reference("c4-diagrams", 1)
        data["elements"].append(element("orders", "module", "orders", parent="api"))
        by_id(data, "svc")["parent"] = "orders"

        self.assertEqual(self.run_cli(data).returncode, 0)

    def test_too_many_items_are_exit_code_1_before_they_are_read(self) -> None:
        self.dfd["elements"] += [
            element(f"e{i}", "external", "E")
            for i in range(5000 - len(self.dfd["elements"]))
        ]
        self.assertEqual(len(MODULE.parse_model(self.dfd).elements), 5000)
        self.dfd["elements"].append({})
        unread = copy.deepcopy(DFD)
        unread["relationships"] += [{}] * 493
        for data, message in (
            (self.dfd, "5001 elements"),
            (unread, "501 relationships"),
        ):
            result = self.run_cli(data)
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertIn(message, result.stderr)
            self.assertNotIn("Traceback", result.stderr)
            self.assertEqual([p.name for p in self.root.iterdir()], ["model.json"])

    def test_messages_are_short_and_printable(self) -> None:
        result = self.run_cli({"a\u202e\u2028b": 1})
        self.assertIn("unknown keys: a\ufffd\ufffdb.", result.stderr)

        result = self.run_cli({"k" * 5000: 1})
        self.assertEqual(result.returncode, 2)
        self.assertEqual(len(result.stderr), len("Error: ") + 2000 + len("\n"))

    def test_empty_box_message_needs_no_article(self) -> None:
        data = reference("navigation-diagrams")
        data["elements"].append(seen("empty", "area", "Empty"))
        self.assert_rejected(data, "kind 'area' with nothing inside")

    def test_external_stays_outside_the_boxes(self) -> None:
        for data, key, box in (
            (NETWORK, "internet", "vnet"),
            (INFRASTRUCTURE, "internet", "cluster"),
        ):
            with self.subTest(box=box):
                data = copy.deepcopy(data)
                by_id(data, key)["parent"] = box
                self.assert_rejected(data, "kind 'external' is not allowed")

    def test_status_is_translated_in_the_box_and_the_table(self) -> None:
        data = copy.deepcopy(DEPLOYMENT)
        data["elements"][1]["status"] = "inferred"
        model = MODULE.parse_model(data)
        markdown = MODULE.render_markdown(model, STRUCTURE.load_texts("es"))

        self.assertIn('Web browser (inferida)"]', markdown)
        self.assertIn("| Web browser | inferida |", markdown)

    def test_repeated_stack_and_file_names_but_not_decisions(self) -> None:
        for kind in ("pagestack", "file"):
            with self.subTest(kind=kind):
                data = reference("navigation-diagrams")
                data["elements"].append(seen("again", kind, "Cart"))
                self.assert_rejected(data, "two pages are named 'Cart'")
        data = reference("navigation-diagrams")
        data["elements"] += [
            seen("d1", "decision", "Signed in?"),
            seen("d2", "decision", "Signed in?"),
        ]
        model = MODULE.parse_model(data)
        self.assertEqual(MODULE.check_navigation(model), [])

    def test_events_need_a_label(self) -> None:
        data = reference("event-driven-diagrams")
        del data["relationships"][0]["label"]
        self.assert_rejected(data, "'label' is required")

    def test_boxes_hold_decisions_and_jobs(self) -> None:
        navigation = reference("navigation-diagrams")
        navigation["elements"] += [
            seen("ask", "decision", "Member?", parent="members"),
            seen("open", "area", "Public"),
            seen("new", "decision", "New?", parent="open"),
        ]
        nodes = drawn(mermaid(navigation))[0]
        self.assertIn(("Member?", "Requires sign-in", "{"), nodes)
        self.assertIn(("New?", "Public", "{"), nodes)
        lineage = reference("data-pipeline-diagrams")
        by_id(lineage, "load")["parent"] = "staging"
        self.assertIn(("load_shop<br/>Airflow, daily 02:00", "Staging", "(["),
                      drawn(mermaid(lineage))[0])


if __name__ == "__main__":
    unittest.main()
