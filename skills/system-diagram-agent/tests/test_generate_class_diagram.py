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
MEMBERS = ("Type", "Kind", "Name", "Signature", "Visibility", "Static", "Abstract", "Line")
LINKS = ("Source", "Kind", "Name", "Target", "Container")

ORDER = "com.store.order.Order"
LINE = "com.store.order.Order$Line"
STATUS = "com.store.order.Status"
REPOSITORY = "com.store.order.Repository"
MEMORY = "com.store.order.MemoryRepository"
ENTITY = "com.store.shared.Entity"
PRODUCT = "com.store.catalog.Product"
STORE_TYPES = (
    (ORDER, "class", "false"),
    (LINE, "record", "false"),
    (STATUS, "enum", "false"),
    (REPOSITORY, "interface", "false"),
    (MEMORY, "class", "false"),
    ("com.store.order.Order$1", "class", "false"),
    ("com.store.order.Order$$serializer", "class", "false"),
    (ENTITY, "class", "true"),
    (PRODUCT, "class", "false"),
)

CLASS = re.compile(r'^  class (c\d+)\["([^"]*)"\](?: \{\n(.*?)^  \})?$', re.M | re.S)
LINK = re.compile(r'^  (c\d+) (<\|--|\.\.\|>|-->) (?:"([^"]*)" )?(c\d+)(?: : (.*))?$', re.M)


def classes(text: str) -> dict[str, list[str]]:
    return {
        label: [line.strip() for line in body.splitlines()]
        for _, label, body in CLASS.findall(text)
    }


def links(text: str) -> list[tuple[str, str, str, str, str]]:
    names = {node: label for node, label, _ in CLASS.findall(text)}
    return sorted(
        (names[left], shape, names[right], role, container)
        for left, shape, role, right, container in LINK.findall(text)
    )


def field(owner: str, name: str, kind: str, static: str = "false", shown: str = "private"):
    return (owner, "field", name, f"{kind} {name}", shown, static, "false", "0")


def method(owner: str, signature: str, shown: str = "public", static: str = "false"):
    name = signature.split("(")[0].split()[-1]
    return (owner, "method", name, signature, shown, static, "false", "1")


class ClassDiagramTests(unittest.TestCase):
    def setUp(self) -> None:
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        self.root = Path(temp_dir.name)
        self.reports = self.root / "graph" / "jqassistant" / "report" / "csv"
        self.reports.mkdir(parents=True)
        self.graph()

    def report(self, name: str, columns: tuple, rows: list) -> None:
        path = self.reports / f"graph_{name}.csv"
        with path.open("w", encoding="utf-8", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(columns)
            writer.writerows(rows)

    def graph(self, types: tuple = STORE_TYPES, members: tuple = (), links: tuple = ()) -> None:
        self.report("Types", TYPES, list(types))
        self.report("Members", MEMBERS, list(members))
        self.report("TypeLinks", LINKS, list(links))

    def run_cli(self, *args: str) -> subprocess.CompletedProcess:
        script = str(SCRIPTS_DIR / "generate_class_diagram.py")
        return subprocess.run(
            [sys.executable, "-B", script, "--graph", "graph", *args],
            cwd=self.root,
            capture_output=True,
            text=True,
            timeout=60,
        )

    def draw(self, *args: str) -> tuple[str, str]:
        result = self.run_cli(*(args or ("--package", "com.store.order")))
        self.assertEqual(result.returncode, 0, result.stderr)
        output = self.root / "class-diagram"
        return tuple(
            Path(f"{output}.{name}").read_text(encoding="utf-8")
            for name in ("mmd", "md")
        )

    def fails(self, code: int, message: str, *args: str) -> None:
        result = self.run_cli(*(args or ("--package", "com.store.order")))
        self.assertEqual(result.returncode, code, result.stderr)
        self.assertIn(message, result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertEqual(list(self.root.glob("class-diagram.md")), [])

    def test_package_types_without_anonymous_and_generated(self) -> None:
        mmd, _ = self.draw()
        self.assertEqual(
            sorted(classes(mmd)),
            ["MemoryRepository", "Order", "Order.Line", "Repository", "Status"],
        )
        self.assertIn("direction LR", mmd)
        # The default look draws a crossed "..|>" solid, that is, as inheritance.
        self.assertIn("  look: classic", mmd)
        self.assertEqual(classes(mmd)["Repository"], ["<<interface>>"])
        self.assertEqual(classes(mmd)["Order"], [])

    def test_attributes(self) -> None:
        self.graph(
            members=(
                field(ORDER, "total", "long[]", shown="public"),
                field(ORDER, "id", "java.util.UUID", shown="protected"),
                field(ORDER, "entry", "java.util.Map$Entry", shown="default"),
                field(ORDER, "NONE", ORDER, static="true"),
                method(ORDER, "void pay()"),
            )
        )
        mmd, _ = self.draw()
        self.assertEqual(
            classes(mmd)["Order"],
            [
                "-NONE : Order$",
                "~entry : Map.Entry",
                "#id : UUID",
                "+total : long#91;#93;",
            ],
        )

    def test_enum_literals(self) -> None:
        self.graph(
            members=(
                field(STATUS, "PAID", STATUS, static="true", shown="public"),
                field(STATUS, "NEW", STATUS, static="true", shown="public"),
                method(STATUS, f"{STATUS}[] values()", static="true"),
                method(STATUS, f"{STATUS} valueOf(java.lang.String)", static="true"),
            )
        )
        mmd, _ = self.draw("--package", "com.store.order", "--methods")
        self.assertEqual(classes(mmd)["Status"], ["<<enumeration>>", "NEW", "PAID"])

    def test_generated_members_are_left_out(self) -> None:
        self.graph(
            members=(
                field(LINE, "amount", "int"),
                field(LINE, "$stable", "int", static="true"),
                method(LINE, "int amount()"),
                method(LINE, "long amount(long)"),
                method(LINE, "int component1()"),
                method(LINE, f"{LINE} copy(int)"),
                method(LINE, "java.lang.String getId-abc123()"),
                method(LINE, "boolean equals(java.lang.Object)"),
                method(LINE, "int hashCode()"),
                method(LINE, "java.lang.String toString()"),
                method(LINE, "java.lang.String toString(int)"),
                method(LINE, "void secret()", shown="private"),
                # Without component1 it is not a data class: "copy" is its own.
                method(ORDER, f"{ORDER} copy()", static="true"),
                method(ORDER, "int values()"),
            )
        )
        mmd, _ = self.draw("--package", "com.store.order", "--methods")
        self.assertEqual(
            classes(mmd)["Order.Line"],
            [
                "<<record>>",
                "-amount : int",
                "+amount(long) long",
                "+toString(int) String",
            ],
        )
        self.assertEqual(classes(mmd)["Order"], ["+copy() Order$", "+values() int"])

    def test_generalization_and_realization(self) -> None:
        self.graph(
            links=(
                (ORDER, "extends", "", ENTITY, ""),
                (MEMORY, "implements", "", REPOSITORY, ""),
                (MEMORY, "depends", "", ORDER, ""),
            )
        )
        mmd, md = self.draw("--package", "com.store.order", "--class", ENTITY)
        self.assertEqual(
            links(mmd),
            [
                ("Entity", "<|--", "Order", "", ""),
                ("MemoryRepository", "..|>", "Repository", "", ""),
            ],
        )
        self.assertIn("| Order | Extends | Entity |  |", md)
        self.assertIn("| MemoryRepository | Implements | Repository |  |", md)

    def test_associations_have_no_invented_multiplicity(self) -> None:
        self.graph(
            members=(
                field(ORDER, "status", STATUS),
                field(ORDER, "lines", "java.util.List"),
                field(ORDER, "byName", "java.util.Map"),
                field(ORDER, "products", "java.util.List"),
            ),
            links=(
                (ORDER, "field", "status", STATUS, ""),
                (ORDER, "argument", "lines", LINE, "java.util.List"),
                (ORDER, "argument", "byName", LINE, "java.util.Map"),
                # Product is not drawn: the field stays an attribute.
                (ORDER, "argument", "products", PRODUCT, "java.util.List"),
            ),
        )
        mmd, md = self.draw()
        self.assertEqual(
            links(mmd),
            [
                ("Order", "-->", "Order.Line", "* lines", ""),
                ("Order", "-->", "Order.Line", "byName", "Map"),
                ("Order", "-->", "Status", "status", ""),
            ],
        )
        self.assertEqual(classes(mmd)["Order"], ["-products : List"])
        self.assertIn("| Order | Association | Status | status |", md)
        self.assertIn("unknown", md)

    def test_neighbors_of_a_class_have_no_members(self) -> None:
        self.graph(
            members=(field(PRODUCT, "name", "java.lang.String"),),
            links=(
                (ORDER, "argument", "products", PRODUCT, "java.util.Set"),
                (ORDER, "depends", "", MEMORY, ""),
                (PRODUCT, "extends", "", ENTITY, ""),
            ),
        )
        mmd, _ = self.draw("--class", ORDER)
        # The class, its nested type and the type it holds; not what that one extends.
        self.assertEqual(classes(mmd), {"Order": [], "Order.Line": ["<<record>>"], "Product": []})
        self.assertEqual(links(mmd), [("Order", "-->", "Product", "* products", "")])

    def test_abstract_class(self) -> None:
        mmd, _ = self.draw("--class", ENTITY)
        self.assertEqual(classes(mmd), {"Entity": ["<<abstract>>"]})

    def test_names_that_mermaid_reads_as_formatting(self) -> None:
        self.graph(
            members=(
                field(ORDER, "_x_", "int"),
                field(ORDER, "a_b", "int"),
                field(ORDER, "**y** ~z~ (w)", "int"),
                method(ORDER, "void __init__()"),
            )
        )
        mmd, _ = self.draw("--package", "com.store.order", "--methods")
        self.assertEqual(
            classes(mmd)["Order"],
            [
                "-#42;#42;y#42;#42; #126;z#126; #40;w#41; : int",
                "-#95;x#95; : int",
                "-a_b : int",
                "+#95;#95;init#95;#95;() void",
            ],
        )

    def test_spanish(self) -> None:
        mmd, md = self.draw("--package", "com.store.order", "--lang", "es")
        self.assertIn('title: "Clases: com.store.order"', mmd)
        self.assertIn("desconocida", md)

    def test_many_types_warn(self) -> None:
        self.graph(tuple((f"com.store.order.C{i}", "class", "false") for i in range(16)))
        result = self.run_cli("--package", "com.store.order")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("16 types", result.stderr)

    def test_interface_that_extends_another_is_a_generalization(self) -> None:
        sub = "com.store.order.Sub"
        self.graph(
            (*STORE_TYPES, (sub, "interface", "false")),
            links=((sub, "implements", "", REPOSITORY, ""),),
        )
        mmd, md = self.draw()
        self.assertEqual(links(mmd), [("Repository", "<|--", "Sub", "", "")])
        self.assertIn("| Sub | Extends | Repository |  |", md)

    def test_an_array_holds_many(self) -> None:
        self.graph(
            members=(
                field(ORDER, "array", f"{LINE}[]"),
                field(ORDER, "matrix", f"{LINE}[][]"),
                field(ORDER, "one", LINE),
                field(ORDER, "maybe", "java.util.Optional"),
                field(ORDER, "keyed", "java.util.Map[]"),
            ),
            links=(
                (ORDER, "field", "array", LINE, ""),
                (ORDER, "field", "matrix", LINE, ""),
                (ORDER, "field", "one", LINE, ""),
                (ORDER, "argument", "maybe", LINE, "java.util.Optional"),
                (ORDER, "argument", "keyed", LINE, "java.util.Map"),
            ),
        )
        mmd, _ = self.draw()
        self.assertEqual(
            [link[3:] for link in links(mmd)],
            [
                ("* array", ""),
                ("* keyed", "Map"),
                ("* matrix", ""),
                ("maybe", "Optional"),
                ("one", ""),
            ],
        )

    def test_kotlin_companion_and_continuation_are_left_out(self) -> None:
        companion = f"{ORDER}$Companion"
        self.graph(
            (*STORE_TYPES, (companion, "class", "false")),
            members=(
                field(ORDER, "Companion", companion, static="true", shown="public"),
                method(ORDER, f"{companion} getCompanion()", static="true"),
                method(ORDER, "java.lang.Object load(int,kotlin.coroutines.Continuation)"),
            ),
            links=((ORDER, "field", "Companion", companion, ""),),
        )
        mmd, md = self.draw("--package", "com.store.order", "--methods")
        self.assertEqual(classes(mmd)["Order"], ["+load(int) Object"])
        self.assertEqual(links(mmd), [])
        self.assertNotIn("Companion |", md)

    def test_repeated_short_names_are_written_in_full(self) -> None:
        other = "com.store.catalog.Order"
        self.graph(
            (*STORE_TYPES, (other, "class", "false")),
            links=((ORDER, "field", "source", other, ""),),
        )
        mmd, md = self.draw("--class", ORDER)
        self.assertIn(ORDER, classes(mmd))
        self.assertIn(other, classes(mmd))
        self.assertIn("Order.Line", classes(mmd))
        self.assertIn(f"| {ORDER} | Association | {other} | source |", md)

    def test_neighbors_keep_their_stereotype(self) -> None:
        self.graph(
            links=((MEMORY, "implements", "", REPOSITORY, ""),),
            members=(method(REPOSITORY, "void save()"),),
        )
        mmd, _ = self.draw("--class", MEMORY, "--methods")
        self.assertEqual(classes(mmd)["Repository"], ["<<interface>>"])

    def test_package_does_not_include_subpackages(self) -> None:
        self.graph((*STORE_TYPES, ("com.store.order.api.Api", "class", "false")))
        mmd, _ = self.draw()
        self.assertNotIn("Api", mmd)

    def test_only_static_fields_are_literals_or_hide_accessors(self) -> None:
        self.graph(
            members=(
                field(STATUS, "next", STATUS),
                field(LINE, "of", "int", static="true"),
                method(LINE, "int of()"),
            )
        )
        mmd, _ = self.draw("--package", "com.store.order", "--methods")
        self.assertEqual(classes(mmd)["Status"], ["<<enumeration>>", "-next : Status"])
        self.assertIn("+of() int", classes(mmd)["Order.Line"])

    def test_compiler_names_and_repeated_rows(self) -> None:
        self.graph(
            members=(field(ORDER, "x", "int"), field(ORDER, "x", "int")),
            links=((ORDER, "field", "a-b", STATUS, ""),),
        )
        mmd, _ = self.draw()
        self.assertEqual(classes(mmd)["Order"], ["-x : int"])
        self.assertEqual(links(mmd), [])

    def test_control_characters_reach_no_output(self) -> None:
        bad = "com.store.order.Bad\x1b"
        self.graph(
            (*STORE_TYPES, (bad, "class", "false")),
            members=(field(bad, "f\x1b", "int\x1b"), method(bad, "void m\x1b(a\x1b)")),
            links=(
                (ORDER, "argument", "g\x1b", bad, "java.util.X\x1b"),
                (bad, "field", "h", STATUS, ""),
            ),
        )
        mmd, md = self.draw("--package", "com.store.order", "--methods")
        self.assertNotIn("\x1b", mmd + md)
        result = self.run_cli("--class", "com.store.order.Ba")
        self.assertEqual(result.returncode, 2)
        self.assertNotIn("\x1b", result.stderr)

    def test_output_name_that_is_not_utf_8(self) -> None:
        result = self.run_cli("--package", "com.store.order", "--output", "o\udcff")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_output_link_is_refused(self) -> None:
        target = self.root / "target"
        target.write_text("keep", encoding="utf-8")
        with contextlib.suppress(OSError):
            (self.root / "class-diagram.mmd").symlink_to(target)
            self.fails(1, "symbolic link")
            self.assertEqual(target.read_text(encoding="utf-8"), "keep")

    def test_over_the_link_limit(self) -> None:
        self.graph(
            links=tuple((ORDER, "field", f"f{i}", STATUS, "") for i in range(501))
        )
        self.fails(1, "501 links")

    def test_argument_errors(self) -> None:
        self.fails(2, "--package or --class", "--methods")
        self.fails(2, "com.store.order", "--package", "com.store.ordr")
        self.fails(2, "Order", "--class", "com.store.order.Ordr")
        self.fails(2, "unknown language", "--class", ORDER, "--lang", "xx")
        self.fails(2, "--output", "--class", ORDER, "--output", "out/")

    def test_graph_without_reports(self) -> None:
        (self.reports / "graph_Members.csv").unlink()
        self.fails(2, "Run build_graph.py again.")

    def test_malformed_report(self) -> None:
        (self.reports / "graph_Members.csv").write_text("Type,Kind\n", encoding="utf-8")
        self.fails(1, "graph_Members.csv")

    def test_over_the_mermaid_limit(self) -> None:
        self.graph(members=tuple(field(ORDER, f"f{i}" * 20, "int") for i in range(900)))
        self.fails(1, "--class")


if __name__ == "__main__":
    unittest.main()
