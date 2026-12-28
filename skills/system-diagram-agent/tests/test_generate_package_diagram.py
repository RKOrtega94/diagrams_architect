import contextlib
import csv
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
TYPES = ("Type", "Kind", "Abstract")
LINKS = ("Source", "Kind", "Name", "Target", "Container")
STORE_TYPES = (
    "com.store.Application",
    "com.store.order.Order",
    "com.store.order.Order$Line",
    "com.store.order.Order$1",
    "com.store.order.api.OrderController",
    "com.store.catalog.Product",
    "com.store.catalog.jpa.ProductEntity",
)
STORE_LINKS = (
    ("com.store.order.Order$Line", "com.store.catalog.Product"),
    ("com.store.order.Order", "com.store.catalog.Product"),
    ("com.store.order.Order", "com.store.catalog.jpa.ProductEntity"),
    ("com.store.catalog.Product", "com.store.order.Order"),
    ("com.store.order.api.OrderController", "com.store.order.Order"),
    ("com.store.order.Order$1", "com.store.Application"),
)

NODE = re.compile(r'^ +(p\d+)\["([^"]*)"\]$', re.M)
ARROW = re.compile(r'^  (p\d+) -\.->\|"(\d+)"\| (p\d+)$', re.M)


def arrows(text: str) -> list[tuple[str, str, int]]:
    names = {node: label.split("<br/>")[0] for node, label in NODE.findall(text)}
    return sorted(
        (names[source], names[target], int(count))
        for source, count, target in ARROW.findall(text)
    )


def labels(text: str) -> list[str]:
    return sorted(label for _, label in NODE.findall(text))


class PackageDiagramTests(unittest.TestCase):
    def setUp(self) -> None:
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        self.root = Path(temp_dir.name)
        self.reports = self.root / "graph" / "jqassistant" / "report" / "csv"
        self.reports.mkdir(parents=True)
        self.graph(STORE_TYPES, STORE_LINKS)

    def report(self, name: str, columns: tuple, rows: list) -> None:
        path = self.reports / f"graph_{name}.csv"
        with path.open("w", encoding="utf-8", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(columns)
            writer.writerows(rows)

    def graph(self, types: tuple, links: tuple) -> None:
        self.report("Types", TYPES, [(name, "class", "false") for name in types])
        self.report("TypeLinks", LINKS, [(a, "depends", "", b, "") for a, b in links])

    def run_cli(self, *args: str) -> subprocess.CompletedProcess:
        script = str(SCRIPTS_DIR / "generate_package_diagram.py")
        return subprocess.run(
            [sys.executable, "-B", script, "--graph", "graph", *args],
            cwd=self.root,
            capture_output=True,
            text=True,
            timeout=60,
        )

    def draw(self, *args: str) -> tuple[str, str]:
        result = self.run_cli(*args)
        self.assertEqual(result.returncode, 0, result.stderr)
        output = self.root / "package-dependencies"
        return tuple(
            Path(f"{output}.{name}").read_text(encoding="utf-8")
            for name in ("mmd", "md")
        )

    def fails(self, code: int, message: str, *args: str) -> None:
        result = self.run_cli(*args)
        self.assertEqual(result.returncode, code, result.stderr)
        self.assertIn(message, result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertEqual(list(self.root.glob("package-dependencies.md")), [])

    def test_default_prefix_and_grouping(self) -> None:
        mmd, _ = self.draw()
        self.assertIn('subgraph root["com.store"]', mmd)
        self.assertIn("look: classic", mmd)
        # The default layout of Mermaid 12.4.1 draws no head on the arrows of a cycle.
        self.assertIn("layout: dagre", mmd)
        self.assertEqual(
            labels(mmd),
            [
                "catalog<br/>Classes: 2",
                "com.store<br/>Classes: 1",
                "order<br/>Classes: 2",
            ],
        )
        # Order$Line counts as Order; two pairs of outer classes, not three.
        self.assertEqual(
            arrows(mmd),
            [
                ("catalog", "order", 1),
                ("order", "catalog", 2),
                ("order", "com.store", 1),
            ],
        )

    def test_cycle_and_evidence_table(self) -> None:
        _, md = self.draw()
        self.assertIn(
            "| com.store.order | com.store.catalog | 2 "
            "| com.store.order.Order -&gt; com.store.catalog.Product |",
            md,
        )
        self.assertIn("| com.store.catalog | com.store.order | 1 |", md)
        self.assertIn("last build", md)

    def test_anonymous_types_count_as_their_outer_class(self) -> None:
        self.graph(
            (*STORE_TYPES, "com.store.order.Order$make$1"),
            (
                *STORE_LINKS,
                ("com.store.order.Order$make$1", "com.store.Application"),
                ("com.store.order.Order$1", "com.store.order.Order"),
            ),
        )
        mmd, md = self.draw()
        self.assertNotIn("Order$", mmd + md)
        self.assertIn(("order", "com.store", 1), arrows(mmd))
        self.assertIn("com.store<br/>Classes: 1", labels(mmd))
        self.assertNotIn(("order", "order"), [a[:2] for a in arrows(mmd)])
        self.assertIn("com.store.order.Order -&gt; com.store.Application", md)

    def test_no_dependencies(self) -> None:
        self.graph(("com.store.a.A", "com.store.b.B"), ())
        mmd, md = self.draw()
        self.assertIn("flowchart LR", mmd)
        self.assertIn("direction LR", mmd)
        self.assertIn("No dependencies between the drawn packages.", md)
        self.graph(STORE_TYPES, STORE_LINKS)
        mmd, md = self.draw()
        self.assertIn("flowchart TB", mmd)
        self.assertNotIn("No dependencies", md)

    def test_control_characters_reach_no_output(self) -> None:
        odd = "com.store.a\x1bb"
        self.graph(
            (f"{odd}.A\x1b", "com.store.z.B", "com.store.x\x1b.C"),
            ((f"{odd}.A\x1b", "com.store.z.B"),),
        )
        mmd, md = self.draw("--exclude", "com.store.x*")
        self.assertNotIn("\x1b", mmd + md)
        result = self.run_cli("--package", "com.store.y")
        self.assertEqual(result.returncode, 2)
        self.assertIn("Similar packages", result.stderr)
        self.assertNotIn("\x1b", result.stderr)

    def test_output_name_that_is_not_utf_8(self) -> None:
        result = self.run_cli("--output", "o\udcff")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_over_the_character_limit(self) -> None:
        types = tuple(f"com.store.{'long_name_' * 20}{i}.A" for i in range(300))
        self.graph(types, ())
        self.fails(1, "50000")

    def test_depth(self) -> None:
        mmd, _ = self.draw("--depth", "2")
        self.assertIn("order.api<br/>Classes: 1", labels(mmd))
        self.assertIn(("order.api", "order", 1), arrows(mmd))
        self.assertIn(("order", "catalog.jpa", 1), arrows(mmd))

    def test_package_counts_the_types_outside(self) -> None:
        mmd, md = self.draw("--package", "com.store.order")
        self.assertEqual(
            labels(mmd),
            ["api<br/>Classes: 1", "com.store.order<br/>Classes: 1"],
        )
        self.assertIn("Types outside the package, not drawn: 3", md)

    def test_exclude_is_reported(self) -> None:
        mmd, md = self.draw("--exclude", "*.catalog")
        self.assertEqual(arrows(mmd), [("order", "com.store", 1)])
        self.assertIn("Omitted packages: com.store.catalog", md)

    def test_no_common_prefix_has_no_subgraph(self) -> None:
        self.graph(("com.store.A", "org.mail.B"), (("com.store.A", "org.mail.B"),))
        mmd, _ = self.draw()
        self.assertNotIn("subgraph", mmd)
        self.assertEqual(arrows(mmd), [("com", "org", 1)])

    def test_labels_are_encoded(self) -> None:
        odd = 'com.store.a"[b]|c'
        self.graph(
            (f"{odd}.A", "com.store.__init__.B"),
            ((f"{odd}.A", "com.store.__init__.B"),),
        )
        mmd, md = self.draw()
        self.assertIn("a#34;#91;b#93;#124;c<br/>", mmd)
        self.assertIn("__init__<br/>", mmd)
        self.assertIn('a"\\[b\\]\\|c', md)

    def test_spanish(self) -> None:
        mmd, md = self.draw("--lang", "es", "--package", "com.store.order")
        self.assertIn("Clases: 1", mmd)
        self.assertIn("Dependencias entre paquetes: com.store.order", md)
        self.assertIn("Tipos fuera del paquete, sin dibujar: 3", md)

    def test_one_format(self) -> None:
        result = self.run_cli("--format", "mmd", "--output", "out/p.mmd")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            [path.name for path in (self.root / "out").iterdir()], ["p.mmd"]
        )

    def test_argument_errors(self) -> None:
        self.fails(2, "--depth", "--depth", "0")
        self.fails(2, "--output", "--output", "out/")
        self.fails(2, "unknown language", "--lang", "xx")
        self.fails(2, "com.store.catalog", "--package", "com.store.cat")

    def test_graph_without_reports(self) -> None:
        (self.reports / "graph_TypeLinks.csv").unlink()
        self.fails(2, "Run build_graph.py again.")

    def test_empty_report_names_the_columns(self) -> None:
        (self.reports / "graph_TypeLinks.csv").write_bytes(b"")
        self.fails(1, "expected the columns")

    def test_oversized_field_is_an_error(self) -> None:
        self.graph(("com.store." + "a" * 200_000,), ())
        self.fails(1, "graph_Types.csv")

    def test_malformed_reports(self) -> None:
        links = self.reports / "graph_TypeLinks.csv"
        for content in (b"Source,Kind\n", b"Source,Kind,Name,Target,Container\nx\n", b"\xff"):
            with self.subTest(content=content):
                links.write_bytes(content)
                self.fails(1, "graph_TypeLinks.csv")

    def test_nothing_left_to_draw(self) -> None:
        self.fails(1, "--exclude", "--exclude", "*")

    def test_output_link_is_refused(self) -> None:
        target = self.root / "target"
        target.write_text("keep", encoding="utf-8")
        with contextlib.suppress(OSError):
            (self.root / "package-dependencies.mmd").symlink_to(target)
            self.fails(1, "symbolic link")
            self.assertEqual(target.read_text(encoding="utf-8"), "keep")

    def test_over_the_mermaid_limit(self) -> None:
        types = tuple(f"com.store.p{i}.A" for i in range(30))
        self.graph(types, tuple((a, b) for a in types for b in types if a != b))
        self.fails(1, "--depth")


if __name__ == "__main__":
    unittest.main()
