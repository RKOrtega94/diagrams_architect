import contextlib
import copy
import json
import os
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
import xml.etree.ElementTree as ET
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import generate_context_diagram as MODULE  # noqa: E402
import generate_project_structure as STRUCTURE  # noqa: E402

MODEL = {
    "system": {"name": "Orders", "description": "Manages orders"},
    "people": [{"id": "buyer", "name": "Buyer", "description": "Buys products"}],
    "external_systems": [
        {"id": "pay", "name": "Payments", "description": "Authorizes charges"}
    ],
    "relationships": [
        {
            "from": "buyer",
            "to": "system",
            "label": "Creates orders in",
            "status": "verified",
            "evidence": "src/orders.py",
        },
        {"from": "system", "to": "pay", "label": "Requests charges from"},
    ],
}


TEXTS = STRUCTURE.load_texts("es")


class GenerateContextDiagramTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.root = Path(self.temp_dir.name)
        self.data = copy.deepcopy(MODEL)

    def run_cli(self, *args: str) -> subprocess.CompletedProcess:
        model_path = self.root / "model.json"
        model_path.write_text(json.dumps(self.data), encoding="utf-8")
        return subprocess.run(
            [
                sys.executable,
                str(SCRIPTS_DIR / "generate_context_diagram.py"),
                "--input",
                str(model_path),
                *args,
            ],
            cwd=self.root,
            capture_output=True,
            text=True,
        )

    def test_path_that_cannot_be_resolved_is_rejected(self) -> None:
        (self.root / "loop").symlink_to("loop")
        unknown = "~no-such-user-here/x"
        for option, value in (
            ("--input", unknown),
            ("--input", str(self.root / "loop")),
            ("--output", unknown),
        ):
            with self.subTest(option=option, value=value):
                result = self.run_cli(option, value)

                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn(f"Error: {option} cannot be resolved: {value}", result.stderr)
                self.assertNotIn("Traceback", result.stderr)

    def assert_invalid(self, message: str) -> None:
        with self.assertRaisesRegex(MODULE.ModelError, message):
            MODULE.parse_model(self.data)

    def test_rejects_a_repeated_json_key(self) -> None:
        path = self.root / "model.json"
        path.write_text('{"a\\u001b": 1, "a\\u001b": 2}', encoding="utf-8")

        with self.assertRaisesRegex(MODULE.ModelError, "repeated key 'a\ufffd'"):
            MODULE.load_model(path)

    def test_cli_generates_every_format(self) -> None:
        result = self.run_cli("--output", "out/context", "--lang", "es")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        output = self.root / "out" / "context"
        self.assertTrue(output.with_suffix(".png").read_bytes().startswith(b"\x89PNG"))
        self.assertTrue(output.with_suffix(".pdf").read_bytes().startswith(b"%PDF"))
        svg = "".join(ET.parse(output.with_suffix(".svg")).getroot().itertext())
        for text in ("Orders", "[Persona]", "[Sistema externo]", "Creates orders in"):
            self.assertIn(text, svg)
        self.assertIn("flowchart LR", output.with_suffix(".mmd").read_text("utf-8"))
        self.assertIn("```mermaid", output.with_suffix(".md").read_text("utf-8"))

    def test_cli_keeps_a_dotted_output_name(self) -> None:
        result = self.run_cli("--output", "my.app")

        self.assertEqual(result.returncode, 0, result.stderr)
        for extension in MODULE.ALL_FORMATS:
            self.assertTrue((self.root / f"my.app.{extension}").is_file())

    def test_cli_rejects_an_output_without_a_file_name(self) -> None:
        temp_home = tempfile.TemporaryDirectory()
        self.addCleanup(temp_home.cleanup)
        home = Path(temp_home.name) / "home"
        home.mkdir()
        patched = unittest.mock.patch.dict(os.environ, {"HOME": str(home)})
        patched.start()
        self.addCleanup(patched.stop)
        for output in ("/", ".", "", "..", "sub/..", "sub/.", "sub/", "~"):
            with self.subTest(output=output):
                result = self.run_cli("--output", output, "--format", "mmd")

                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn("Error: --output needs a file name", result.stderr)
                self.assertEqual(list(Path(temp_home.name).rglob("*")), [home])
                self.assertEqual(
                    [path.name for path in self.root.iterdir()], ["model.json"]
                )
                self.assertEqual(
                    list(self.root.parent.glob(f"{self.root.name}.*")), []
                )

    def test_unverified_is_the_default_and_is_visible(self) -> None:
        model = MODULE.parse_model(self.data)

        mermaid = MODULE.render_mermaid(model, TEXTS)
        self.assertIn('n0 -.->|"Requests charges from (no verificada)"| n2', mermaid)
        self.assertIn('n1 -->|"Creates orders in"| n0', mermaid)
        self.assertIn("style=dashed", MODULE.render_dot(model, TEXTS))
        self.assertIn(
            "| Orders | Requests charges from | Payments | no verificada | - |",
            MODULE.render_markdown(model, TEXTS),
        )

    def test_special_characters_do_not_break_any_format(self) -> None:
        name = 'A <b> & "C" [x] {y} | #1 \\ `z`'
        self.data["system"]["name"] = name
        self.data["relationships"][0]["label"] = name

        result = self.run_cli()

        self.assertEqual(result.returncode, 0, result.stderr)
        svg = ET.parse(self.root / "context-diagram.svg").getroot()
        self.assertIn(name, "".join(svg.itertext()))
        mermaid = (self.root / "context-diagram.mmd").read_text("utf-8")
        self.assertIn(
            "A #60;b#62; #38; #34;C#34; #91;x#93; #123;y#125; #124; #35;1 #92; #96;z#96;",
            mermaid,
        )
        self.assertNotIn("<b>", mermaid)

    def test_locale_texts_are_escaped_in_every_format(self) -> None:
        texts = {
            key: text if key.endswith("_title") else f"{text} R&D <{key}>"
            for key, text in TEXTS.items()
        }
        texts["legend_title"] = "R&D <legend_title>"
        texts["interfaces_title"] = "R&D <interfaces_title>"
        model = MODULE.parse_model(self.data)

        for extension in MODULE.ALL_FORMATS:
            MODULE.write_diagram(model, self.root / "d", extension, texts)

        svg = "".join(ET.parse(self.root / "d.svg").getroot().itertext())
        self.assertIn("R&D <type_system>", svg)
        markdown = (self.root / "d.md").read_text(encoding="utf-8")
        outside_mermaid = markdown.split("```")[0] + markdown.split("```")[2]
        self.assertNotIn("<", outside_mermaid)
        self.assertIn("## R&amp;D &lt;legend\\_title&gt;", outside_mermaid)

    def test_cli_prints_an_undecodable_output_name(self) -> None:
        strict = {"PYTHONIOENCODING": "utf-8:strict"}
        with unittest.mock.patch.dict(os.environ, strict):
            result = self.run_cli("--output", "o\udcff", "--format", "mmd")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("o\ufffd.mmd", result.stdout)

    def test_cli_rejects_an_output_that_is_a_link(self) -> None:
        victim = self.root / "victim"
        victim.write_text("secret", encoding="utf-8")
        for extension in MODULE.ALL_FORMATS:
            with self.subTest(extension=extension):
                link = self.root / "out" / f"d.{extension}"
                link.parent.mkdir(exist_ok=True)
                link.symlink_to(victim)

                result = self.run_cli("--output", "out/d")

                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertIn(f"d.{extension} is a symbolic link", result.stderr)
                self.assertEqual(victim.read_text(encoding="utf-8"), "secret")
                self.assertEqual(list(link.parent.iterdir()), [link])
                link.unlink()

    def test_cli_rejects_deeply_nested_json_without_a_traceback(self) -> None:
        model = self.root / "deep.json"
        model.write_text("[" * 100_000 + "]" * 100_000, encoding="utf-8")

        result = subprocess.run(
            [sys.executable, str(SCRIPTS_DIR / "generate_context_diagram.py"),
             "--input", str(model)],
            cwd=self.root,
            capture_output=True,
            text=True,
        )

        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_graphviz_timeout_is_an_error(self) -> None:
        expired = subprocess.TimeoutExpired("dot", 300)
        with unittest.mock.patch.object(
            MODULE.subprocess, "run", side_effect=expired
        ) as run, self.assertRaisesRegex(RuntimeError, "timed out after 300 seconds"):
            MODULE.run_dot("digraph {}", "svg", self.root / "d.svg")

        self.assertEqual(run.call_args.kwargs["timeout"], 300)

    def test_markdown_cells_cannot_open_links_or_lines(self) -> None:
        self.assertEqual(
            MODULE.table_cell("![a](b) `c`\r\n# d\u2028e|f"),
            "!\\[a\\](b) \\`c\\` # d e\\|f",
        )
        self.assertEqual(MODULE.table_cell("Orders API"), "Orders API")

    def test_markdown_cells_keep_emphasis_marks_literal(self) -> None:
        self.assertEqual(
            MODULE.table_cell("orders/__init__.py:create_order *a* ~~b~~"),
            "orders/\\_\\_init\\_\\_.py:create\\_order \\*a\\* \\~\\~b\\~\\~",
        )
        self.assertEqual(MODULE.table_cell("# h1 # x"), "\\# h1 # x")
        self.assertEqual(MODULE.table_cell("  ## h2"), "  \\## h2")

    def test_long_text_is_not_truncated(self) -> None:
        words = [f"word{i}" for i in range(60)]
        self.data["external_systems"][0]["description"] = " ".join(words)

        dot = MODULE.render_dot(MODULE.parse_model(self.data), TEXTS)

        for word in words:
            self.assertIn(word, dot)

    def test_rejects_unknown_element(self) -> None:
        self.data["relationships"][1]["to"] = "missing"
        self.assert_invalid("unknown element 'missing'")

    def test_rejects_relationship_that_skips_the_system(self) -> None:
        self.data["relationships"][1]["from"] = "buyer"
        self.assert_invalid("exactly one end")

    def test_rejects_self_relationship(self) -> None:
        self.data["relationships"][1]["to"] = "system"
        self.assert_invalid("exactly one end")

    def test_rejects_isolated_element(self) -> None:
        self.data["relationships"].pop()
        self.assert_invalid("without relationships: Payments")

    def test_rejects_duplicate_and_reserved_ids(self) -> None:
        for element_id in ("buyer", "system"):
            with self.subTest(element_id=element_id):
                self.data["external_systems"][0]["id"] = element_id
                self.assert_invalid("duplicate id")

    def test_rejects_verified_relationship_without_evidence(self) -> None:
        self.data["relationships"][1]["status"] = "verified"
        self.assert_invalid("needs 'evidence'")

    def test_rejects_invalid_shapes(self) -> None:
        cases = (
            ("system", None, "'system' must be an object"),
            ("people", {}, "must be a list"),
            ("people", ["x"], "must be a list"),
            ("containers", [], "unknown keys: containers"),
        )
        for key, value, message in cases:
            with self.subTest(key=key, value=value):
                self.data = {**copy.deepcopy(MODEL), key: value}
                self.assert_invalid(message)

    def test_rejects_invalid_relationship_fields(self) -> None:
        for key, value in (("label", " "), ("status", "done"), ("status", [])):
            with self.subTest(key=key, value=value):
                self.data = copy.deepcopy(MODEL)
                self.data["relationships"][1][key] = value
                self.assert_invalid(f"'{key}'")

    def test_cli_reports_invalid_input_with_exit_code_2(self) -> None:
        self.data["relationships"] = []
        result = self.run_cli()
        self.assertEqual(result.returncode, 2)
        self.assertIn("Error:", result.stderr)

        for content in ("{", None):
            with self.subTest(content=content):
                path = self.root / "broken.json"
                path.unlink(missing_ok=True)
                if content is not None:
                    path.write_text(content, encoding="utf-8")
                with self.assertRaises(MODULE.ModelError):
                    MODULE.load_model(path)

    def test_cli_warns_about_single_word_labels(self) -> None:
        self.data["relationships"][1]["label"] = "Uses"
        result = self.run_cli("--format", "mmd")
        self.assertEqual(result.returncode, 0)
        self.assertIn("Warning: label 'Uses'", result.stderr)


class LanguageTests(unittest.TestCase):
    def setUp(self) -> None:
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        self.root = Path(temp_dir.name)
        self.locales = json.loads(STRUCTURE.LOCALES_PATH.read_text(encoding="utf-8"))

    @contextlib.contextmanager
    def custom_locales(self):
        path = self.root / "locales.json"
        path.write_text(json.dumps(self.locales), encoding="utf-8")
        with unittest.mock.patch.object(STRUCTURE, "LOCALES_PATH", path):
            yield

    def test_every_shipped_language_is_complete(self) -> None:
        for language, texts in self.locales["languages"].items():
            with self.subTest(language=language):
                self.assertEqual(STRUCTURE.load_texts(language), texts)
                self.assertEqual(set(texts), set(self.locales["languages"]["en"]))

    def test_english_leaves_no_spanish_fixed_text(self) -> None:
        texts = STRUCTURE.load_texts("en")
        model = MODULE.parse_model(copy.deepcopy(MODEL))

        for render in (MODULE.render_mermaid, MODULE.render_markdown, MODULE.render_dot):
            with self.subTest(render=render.__name__):
                output = render(model, texts)
                self.assertIn("System context diagram: Orders", output)
                self.assertIn("External system", output)
                for spanish in TEXTS.values():
                    if spanish not in ("Interfaces",):
                        self.assertNotIn(spanish.replace("{name}", "Orders"), output)

    def test_english_is_the_default(self) -> None:
        self.assertEqual(STRUCTURE.load_texts(), STRUCTURE.load_texts("en"))

    def test_added_language_and_default_are_used(self) -> None:
        self.locales["default"] = "pt"
        self.locales["languages"]["pt"] = {
            **self.locales["languages"]["en"],
            "type_person": "Pessoa",
        }
        with self.custom_locales():
            self.assertEqual(STRUCTURE.load_texts()["type_person"], "Pessoa")
            self.assertEqual(STRUCTURE.load_texts("es")["type_person"], "Persona")

    def test_rejects_unknown_or_incomplete_language(self) -> None:
        english = self.locales["languages"]["en"]
        self.locales["languages"]["aa"] = {"type_person": "x"}
        self.locales["languages"]["bb"] = {**english, "context_title": "No name"}
        cases = (("zz", "unknown language"), ("aa", "missing"), ("bb", "{name}"))
        with self.custom_locales():
            for language, message in cases:
                with self.subTest(language=language):
                    with self.assertRaisesRegex(ValueError, message):
                        STRUCTURE.load_texts(language)

    def test_structure_uses_the_language_in_every_format(self) -> None:
        source = self.root / "project"
        source.mkdir()
        for name in ("a.txt", "b.txt"):
            (source / name).write_text("", encoding="utf-8")
        for language, title, notice in (
            ("en", "Project structure: project", "Additional files omitted: 1"),
            ("es", "Estructura del proyecto: project", "Archivos adicionales omitidos: 1"),
        ):
            for output_format in ("svg", "md", "mmd", "dot"):
                with self.subTest(language=language, output_format=output_format):
                    output = self.root / f"out-{language}"
                    result = subprocess.run(
                        [
                            sys.executable,
                            str(SCRIPTS_DIR / "generate_project_structure.py"),
                            *("--root", str(source), "--output", str(output)),
                            *("--format", output_format, "--max-nodes", "1"),
                            *("--lang", language),
                        ],
                        capture_output=True,
                        text=True,
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)
                    text = output.with_suffix(f".{output_format}").read_text("utf-8")
                    self.assertIn(notice, text)
                    if output_format == "mmd":
                        self.assertIn(f'\n  omitted["{notice}"]', text)
                    if output_format == "md":
                        self.assertIn(title, text)
                    if output_format == "svg":
                        header = "EXPLORER" if language == "en" else "EXPLORADOR"
                        self.assertIn(f">{header}</text>", text)

    def test_cli_rejects_unknown_language_with_exit_code_2(self) -> None:
        for script, args in (
            ("generate_project_structure.py", ("--root", str(self.root))),
            ("generate_context_diagram.py", ("--input", "unused.json")),
        ):
            with self.subTest(script=script):
                result = subprocess.run(
                    [sys.executable, str(SCRIPTS_DIR / script), *args, "--lang", "zz"],
                    cwd=self.root,
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(result.returncode, 2)
                self.assertIn("Available: en, es", result.stderr)


if __name__ == "__main__":
    unittest.main()
