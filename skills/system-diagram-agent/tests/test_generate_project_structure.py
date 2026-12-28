import base64
import contextlib
import html
import importlib.util
import io
import re
import shutil
import tempfile
import time
import json
import os
import subprocess
import sys
import unittest
import xml.etree.ElementTree as ET
from unittest import mock
from pathlib import Path


SCRIPT_PATH = (
    Path(__file__).resolve().parent.parent
    / "scripts"
    / "generate_project_structure.py"
)
SPEC = importlib.util.spec_from_file_location("generate_project_structure", SCRIPT_PATH)
assert SPEC is not None and SPEC.loader is not None
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def build_explorer_diagram(
    root, output_path, output_format, icon_dir, include_dotfiles, extra_patterns,
    max_depth, max_nodes, include_dirs=(),
):
    rows, file_count = MODULE.collect_rows(
        root, include_dotfiles, extra_patterns, max_depth, max_nodes, include_dirs
    )
    if output_format not in ("md", "mmd"):
        icon_dir = MODULE.prepare_icon_cache(
            icon_dir, output_path.parent / ".structure-icons"
        )
    return MODULE.build_explorer_diagram(
        rows, file_count, output_path, output_format, icon_dir
    )


def walk_counts(*args, **kwargs) -> tuple[int, int]:
    """Return the number of files found and the number of files drawn."""
    rows, file_count = MODULE.collect_rows(*args, **kwargs)
    return file_count, sum(not row.is_directory for row in rows)


class GenerateProjectStructureTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        (self.root / "src").mkdir()
        (self.root / "src" / "Main.java").write_text("class Main {}", encoding="utf-8")
        (self.root / "src" / "application.properties").write_text(
            "name=test",
            encoding="utf-8",
        )
        (self.root / "README.md").write_text("# Test\n", encoding="utf-8")
        # A cleanup, not tearDown: cleanups added by a test must run before it.
        self.addCleanup(self.temp_dir.cleanup)

    def test_dot_max_depth_zero_excludes_all_files(self) -> None:
        output = self.root / "project-structure"
        icon_dir = SCRIPT_PATH.parent.parent / "assets" / "icons"

        build_explorer_diagram(
            root=self.root,
            output_path=output,
            output_format="dot",
            include_dotfiles=False,
            extra_patterns=(),
            max_depth=0,
            max_nodes=0,
            icon_dir=icon_dir,
        )

        dot = output.with_suffix(".dot").read_text(encoding="utf-8")
        self.assertNotIn("Main.java", dot)
        self.assertNotIn("application.properties", dot)
        self.assertNotIn("README.md", dot)

    def test_pdf_truncation_notice_is_rendered(self) -> None:
        for index in range(301):
            (self.root / f"file-{index:03}.txt").write_text(
                str(index),
                encoding="utf-8",
            )
        output = self.root / "project-structure"
        icon_dir = SCRIPT_PATH.parent.parent / "assets" / "icons"

        build_explorer_diagram(
            root=self.root,
            output_path=output,
            output_format="pdf",
            include_dotfiles=False,
            extra_patterns=(),
            max_depth=None,
            max_nodes=300,
            icon_dir=icon_dir,
        )

        pdf = output.with_suffix(".pdf")
        self.assertTrue(pdf.is_file())
        self.assertGreater(pdf.stat().st_size, 0)

    def test_png_output_inside_root_is_stable_and_leaves_no_svg(self) -> None:
        command = [
            sys.executable,
            str(SCRIPT_PATH),
            "--root",
            str(self.root),
            "--format",
            "png",
        ]

        runs = [
            subprocess.run(command, capture_output=True, text=True, check=True)
            for _ in range(2)
        ]

        self.assertTrue((self.root / "project-structure.png").is_file())
        self.assertFalse((self.root / "project-structure.svg").exists())
        for run in runs:
            self.assertIn("Scanned files: 3\n", run.stdout)

    def run_output(self, output: str, output_format: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [
                sys.executable,
                str(SCRIPT_PATH),
                "--root",
                str(self.root),
                "--output",
                output,
                "--format",
                output_format,
            ],
            capture_output=True,
            text=True,
            check=True,
        )

    def test_dotted_output_names_are_kept_and_do_not_collide(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            names = ("my.app-structure", "repo.v1.2", "my.other")
            for name in names:
                result = self.run_output(f"{directory}/{name}", "mmd")

                self.assertIn(f"{name}.mmd\n", result.stdout)

            self.assertEqual(
                sorted(path.name for path in Path(directory).iterdir()),
                sorted(f"{name}.mmd" for name in names),
            )

    def test_known_format_extension_is_replaced_in_any_case(self) -> None:
        for name in ("diagram.svg", "diagram.SVG"):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as directory:
                self.run_output(f"{directory}/{name}", "png")

                self.assertEqual(
                    [p.name for p in Path(directory).glob("diagram*")], ["diagram.png"]
                )

    def test_dotted_output_inside_root_does_not_count_itself(self) -> None:
        runs = [self.run_output("repo.v1.2", "all") for _ in range(2)]

        for extension in ("svg", "png", "pdf", "mmd", "md"):
            self.assertTrue((self.root / f"repo.v1.2.{extension}").is_file())
        for run in runs:
            self.assertIn("Scanned files: 3\n", run.stdout)

    def test_dotted_jpg_output_keeps_the_name_for_jpg_and_dot(self) -> None:
        runs = [self.run_output("my.app", "jpg") for _ in range(2)]

        for extension in ("jpg", "dot"):
            self.assertTrue((self.root / f"my.app.{extension}").is_file())
        for run in runs:
            self.assertIn("Scanned files: 3\n", run.stdout)

    def test_mermaid_escapes_names_and_respects_depth(self) -> None:
        self.assertEqual(
            MODULE.mermaid_label("a<b>&#[]{}|\"'\\`\n.txt"),
            "a#60;b#62;#38;#35;#91;#93;#123;#125;#124;#34;'#92;#96; .txt",
        )

        odd_dir = self.root / "odd]dir"
        odd_dir.mkdir()
        (odd_dir / 'bad"file.txt').write_text("test", encoding="utf-8")
        output = self.root / "project-structure"
        icon_dir = SCRIPT_PATH.parent.parent / "assets" / "icons"

        build_explorer_diagram(
            root=self.root,
            output_path=output,
            output_format="mmd",
            include_dotfiles=False,
            extra_patterns=(),
            max_depth=0,
            max_nodes=0,
            icon_dir=icon_dir,
        )

        mmd = output.with_suffix(".mmd").read_text(encoding="utf-8")
        self.assertNotIn("odd]dir", mmd)
        self.assertNotIn('bad"file.txt', mmd)

    def test_max_depth_zero_excludes_root_files(self) -> None:
        file_count, rendered_nodes = walk_counts(
            self.root,
            False,
            (),
            0,
            0,
        )

        self.assertEqual(file_count, 0)
        self.assertEqual(rendered_nodes, 0)

    def test_unlimited_walk_includes_all_files_and_directories(self) -> None:
        file_count, rendered_nodes = walk_counts(
            self.root,
            False,
            (),
            None,
            0,
        )

        self.assertEqual(file_count, 3)
        self.assertEqual(rendered_nodes, 3)

    def test_icon_mapping_uses_official_type_icons(self) -> None:
        source_icon_dir = SCRIPT_PATH.parent.parent / "assets" / "icons"
        icon_dir = MODULE.prepare_icon_cache(
            source_icon_dir,
            self.root / ".structure-icons",
        )

        self.assertEqual(
            MODULE.explorer_icon(self.root / "src" / "Main.java", False, icon_dir).name,
            "java.png",
        )
        self.assertEqual(
            MODULE.explorer_icon(
                self.root / "src" / "application.properties",
                False,
                icon_dir,
            ).name,
            "config.png",
        )
        self.assertEqual(
            MODULE.explorer_icon(self.root / "src", True, icon_dir).name,
            "folder.png",
        )
        for name, expected in (
            ("Main.kt", "kotlin.png"),
            ("docker-compose.yml", "docker.png"),
            ("CMakeLists.txt", "makefile.png"),
            ("screen.png", "image.png"),
            ("document.pdf", "pdf.png"),
            ("main.go", "go2.png"),
            ("main.rs", "rust.png"),
        ):
            self.assertEqual(
                MODULE.explorer_icon(self.root / name, False, icon_dir).name,
                expected,
            )

    def assert_no_icon_references(self, output: Path) -> None:
        svg = output.with_suffix(".svg").read_text(encoding="utf-8")
        self.assertNotIn("<image", svg)
        self.assertNotIn("<use", svg)
        self.assertNotIn(str(self.root), svg)
        self.assertNotIn("<IMG", output.with_suffix(".dot").read_text(encoding="utf-8"))

    def test_failed_icon_conversion_warns_once_and_omits_the_icons(self) -> None:
        skill = self.root / ".skill"
        for name in ("scripts", "assets"):
            shutil.copytree(SCRIPT_PATH.parent.parent / name, skill / name)
        for svg in (skill / "assets" / "icons").glob("*.svg"):
            svg.write_text("not an svg", encoding="utf-8")
        script = str(skill / "scripts" / SCRIPT_PATH.name)
        for output_format in ("all", "dot", "jpg"):
            with self.subTest(output_format=output_format):
                # A PNG planted in the cache must not stand in for the failed one.
                cache = self.root / "out" / ".structure-icons"
                cache.mkdir(parents=True, exist_ok=True)
                (cache / "java.png").write_bytes(b"planted")
                result = subprocess.run(
                    [sys.executable, script, "--root", str(self.root), "--output",
                     "out/d", "--format", output_format],
                    capture_output=True,
                    text=True,
                )

                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stderr.count("Warning: icon 'java' "), 1)
                self.assertIn("syntax error", result.stderr)
                self.assertEqual(list(cache.iterdir()), [])
        self.assert_no_icon_references(self.root / "out" / "d")

    def test_interrupted_icon_conversion_leaves_no_partial_png(self) -> None:
        import cairosvg

        def fail_halfway(**kwargs):
            kwargs["write_to"].write(b"partial")
            raise OSError("disk full")

        cache = self.root / "cache"
        with mock.patch.object(cairosvg, "svg2png", fail_halfway), \
                contextlib.redirect_stderr(io.StringIO()) as stderr:
            MODULE.prepare_icon_cache(SCRIPT_PATH.parent.parent / "assets" / "icons", cache)

        self.assertIn("Warning: icon 'java' could not be converted: disk full", stderr.getvalue())
        self.assertEqual(list(cache.iterdir()), [])

    def test_icon_dir_that_is_not_a_directory_is_rejected(self) -> None:
        for value in ("nope", "README.md"):
            with self.subTest(value=value):
                result = self.run_cli(
                    "--icon-dir", str(self.root / value), "--output", "sub/tree"
                )

                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn("Error: --icon-dir is not a directory: ", result.stderr)
                self.assertFalse((self.root / "sub").exists())

    def test_icon_dir_that_cannot_be_resolved_is_rejected(self) -> None:
        (self.root / "loop_a").symlink_to("loop_b")
        (self.root / "loop_b").symlink_to("loop_a")
        for value in ("~no-such-user-here/x", str(self.root / "loop_a")):
            with self.subTest(value=value):
                result = self.run_cli("--icon-dir", value, "--output", "sub/tree")

                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn("Error: --icon-dir is not a directory: ", result.stderr)
                self.assertNotIn("Traceback", result.stderr)
                self.assertFalse((self.root / "sub").exists())

    def test_path_that_cannot_be_resolved_is_rejected(self) -> None:
        (self.root / "loop").symlink_to("loop")
        unknown = "~no-such-user-here/x"
        for option, value in (
            ("--root", unknown),
            ("--root", str(self.root / "loop")),
            ("--output", unknown),
        ):
            with self.subTest(option=option, value=value):
                result = self.run_cli(option, value)

                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn(f"Error: {option} cannot be resolved: {value}", result.stderr)
                self.assertNotIn("Traceback", result.stderr)

    def test_cached_icon_that_is_not_a_png_is_not_decoded(self) -> None:
        from PIL import Image

        icons = self.root / ".icons"
        icons.mkdir()
        Image.new("RGB", (16, 16)).save(icons / "folder.png", format="GIF")
        rows, file_count = MODULE.collect_rows(self.root, False, (), None, 0)
        for output_format in ("png", "pdf"):
            with self.subTest(output_format=output_format):
                with self.assertRaises(OSError):
                    MODULE.build_explorer_diagram(
                        rows, file_count, self.root / "d", output_format, icons
                    )

    def make_victim(self) -> Path:
        outside = tempfile.TemporaryDirectory()
        self.addCleanup(outside.cleanup)
        victim = Path(outside.name) / "victim"
        victim.write_bytes(b"secret")
        return victim

    def test_output_that_is_a_link_is_rejected_before_writing(self) -> None:
        victim = self.make_victim()
        self.reset_root()
        for output_format, link in (
            ("all", "md"), ("all", "svg"), ("svg", "svg"), ("jpg", "dot"), ("jpg", "jpg"),
        ):
            with self.subTest(output_format=output_format, link=link):
                (self.root / f"d.{link}").symlink_to(victim)

                result = self.run_cli("--output", "d", "--format", output_format)

                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertIn(f"d.{link} is a symbolic link", result.stderr)
                self.assertEqual(victim.read_bytes(), b"secret")
                self.assertEqual(list(self.root.iterdir()), [self.root / f"d.{link}"])
                (self.root / f"d.{link}").unlink()

    def test_output_that_is_not_a_regular_file_is_refused(self) -> None:
        self.reset_root()
        fifo = self.root / "d.md"
        os.mkfifo(fifo)

        with self.assertRaisesRegex(RuntimeError, "not a regular file"):
            MODULE.refuse_links([fifo])
        MODULE.refuse_links([self.root, self.root / "nothing"])

    def test_icon_cache_that_is_a_link_is_rejected(self) -> None:
        victim = self.make_victim()
        (self.root / ".structure-icons").symlink_to(victim.parent)

        result = self.run_cli("--output", "d", "--format", "svg")

        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn(".structure-icons is a symbolic link", result.stderr)
        self.assertEqual(list(victim.parent.iterdir()), [victim])
        self.assertFalse((self.root / "d.svg").exists())

    def test_planted_icons_are_replaced_and_never_followed(self) -> None:
        victim = self.make_victim()
        cache = self.root / ".structure-icons"
        cache.mkdir()
        (cache / "folder.png").symlink_to(victim)
        (cache / "file.png").write_bytes(b"%!PS-Adobe-3.0\nshowpage\n")
        later = time.time() + 1000
        os.utime(cache / "file.png", (later, later))

        for output_format in ("svg", "png", "pdf"):
            result = self.run_cli("--output", "d", "--format", output_format)
            self.assertEqual(result.returncode, 0, result.stderr)

        svg = (self.root / "d.svg").read_text(encoding="utf-8")
        self.assertNotIn(base64.b64encode(b"secret").decode(), svg)
        self.assertEqual(victim.read_bytes(), b"secret")
        for name in ("folder.png", "file.png"):
            self.assertFalse((cache / name).is_symlink())
            self.assertTrue((cache / name).read_bytes().startswith(b"\x89PNG"), name)
        self.assertEqual(list(cache.glob("*.tmp")), [])

    def test_cached_icon_without_a_source_is_removed(self) -> None:
        cache = self.root / ".structure-icons"
        cache.mkdir()
        (cache / "folder.png").write_bytes(b"old")
        (self.root / ".icons").mkdir()

        result = self.run_cli(
            "--icon-dir", str(self.root / ".icons"), "--output", "d", "--format", "svg"
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(list(cache.iterdir()), [])
        self.assertNotIn("<image", (self.root / "d.svg").read_text(encoding="utf-8"))

    def test_cached_icon_that_is_a_directory_is_an_error(self) -> None:
        (self.root / ".structure-icons" / "folder.png").mkdir(parents=True)

        result = self.run_cli("--output", "d", "--format", "svg")

        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("folder.png is a directory", result.stderr)
        self.assertFalse((self.root / "d.svg").exists())

    def test_markdown_title_is_escaped(self) -> None:
        root = self.root / "![x](y)`<b>"
        root.mkdir()

        result = subprocess.run(
            [sys.executable, str(SCRIPT_PATH), "--root", str(root), "--format", "md"],
            capture_output=True,
            text=True,
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        title = (root / "project-structure.md").read_text("utf-8").splitlines()[0]
        self.assertEqual(
            title, "# Project structure: !\\[x\\](y)\\`&lt;b&gt;"
        )

    def test_control_characters_in_names_are_replaced(self) -> None:
        for name in ("a\x01b", "c\nd", "e\x7ff", "g\x85h", "i\ufffej", "k\uffffl"):
            (self.root / name).touch()

        result = self.run_cli("--output", "d", "--format", "svg")

        self.assertEqual(result.returncode, 0, result.stderr)
        svg = (self.root / "d.svg").read_text(encoding="utf-8")
        for name in ("a\ufffdb", "c\ufffdd", "e\ufffdf", "g\ufffdh", "i\ufffdj", "k\ufffdl"):
            self.assertIn(name, svg)
        ET.fromstring(svg.encode("utf-8"))

    def test_empty_icon_dir_omits_the_icons(self) -> None:
        (self.root / ".icons").mkdir()
        for output_format in ("svg", "dot", "jpg", "png", "pdf"):
            result = self.run_cli(
                "--icon-dir", str(self.root / ".icons"), "--output", "out/d",
                "--format", output_format,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
        self.assert_no_icon_references(self.root / "out" / "d")

    def test_explorer_svg_has_connectors_and_no_empty_chevrons(self) -> None:
        output = self.root / "project-structure"
        icon_dir = SCRIPT_PATH.parent.parent / "assets" / "icons"

        build_explorer_diagram(
            root=self.root,
            output_path=output,
            output_format="svg",
            include_dotfiles=False,
            extra_patterns=(),
            max_depth=None,
            max_nodes=0,
            icon_dir=icon_dir,
        )

        svg = output.with_suffix(".svg").read_text(encoding="utf-8")
        self.assertIn("Main.java", svg)
        self.assertIn("application.properties", svg)
        self.assertIn('xlink:href="data:image/png;base64,', svg)
        self.assertIn("<path d=", svg)
        self.assertNotIn("⌄", svg)

    def test_svg_defines_each_icon_once(self) -> None:
        (self.root / "src" / "Other.java").touch()
        output = self.root / "out" / "d"

        result = self.run_cli("--output", str(output), "--format", "svg")

        self.assertEqual(result.returncode, 0, result.stderr)
        svg = output.with_suffix(".svg").read_text(encoding="utf-8")
        ids = re.findall(r'<image id="(icon-[\w-]+)"', svg)
        self.assertEqual(sorted(ids), ["icon-config", "icon-folder", "icon-java", "icon-markdown"])
        self.assertEqual(svg.count("<image"), len(ids))
        self.assertEqual(svg.count("data:image/png;base64,"), len(ids))
        self.assertEqual(svg.count('<use xlink:href="#icon-java" x="18" y="2"/>'), 2)
        self.assertEqual(svg.count("<use "), 7)
        ET.fromstring(svg.encode("utf-8"))

    def test_names_that_are_not_utf8_are_drawn_with_replacement_characters(self) -> None:
        raw = os.fsencode(self.root)
        bad_root = raw + b"/bad\xffdir"
        try:
            os.mkdir(bad_root)
            os.mkdir(bad_root + b"/sub\xfe")
            os.close(os.open(bad_root + b"/sub\xfe/bad\xff.txt", os.O_CREAT | os.O_WRONLY))
        except OSError as exc:
            self.skipTest(f"the file system rejects the name: {exc}")
        root = os.fsdecode(bad_root)
        environment = {**os.environ, "PYTHONIOENCODING": "utf-8:strict"}

        for output_format in ("all", "dot", "jpg"):
            result = subprocess.run(
                [sys.executable, str(SCRIPT_PATH), "--root", root, "--output", "d",
                 "--format", output_format],
                capture_output=True,
                env=environment,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("bad\ufffddir/d.".encode(), result.stdout)
            self.assertEqual(result.stderr, b"")

        output = Path(root, "d")
        for extension in ("svg", "mmd", "md", "dot"):
            text = output.with_suffix(f".{extension}").read_text(encoding="utf-8")
            for name in ("bad\ufffddir", "sub\ufffd", "bad\ufffd.txt"):
                self.assertIn(name, text, extension)
        self.assertIn(
            "# Project structure: bad\ufffddir",
            output.with_suffix(".md").read_text(encoding="utf-8"),
        )
        self.assertIn("<use ", output.with_suffix(".svg").read_text(encoding="utf-8"))
        for extension in ("png", "pdf", "jpg"):
            self.assertGreater(output.with_suffix(f".{extension}").stat().st_size, 0)

        rows, _ = MODULE.collect_rows(Path(root), False, ("d.*",), None, 0)
        self.assertEqual(os.fsencode(rows[-1].path), bad_root + b"/sub\xfe/bad\xff.txt")

    def test_output_name_that_is_not_utf8_is_generated_in_every_format(self) -> None:
        name = os.fsdecode(b"out\xff")
        try:
            (self.root / name).mkdir()
        except OSError as exc:
            self.skipTest(f"the file system rejects the name: {exc}")

        for output_format in ("all", "dot", "jpg"):
            result = self.run_cli(
                "--output", f"{name}/{name}", "--format", output_format
            )
            self.assertEqual(result.returncode, 0, result.stderr)

        pdf = (self.root / name / f"{name}.pdf").read_bytes()
        self.assertIn("out\ufffd".encode("utf-16-be"), pdf)

    def test_explorer_png_is_generated_with_complete_rows(self) -> None:
        output = self.root / "project-structure"
        icon_dir = SCRIPT_PATH.parent.parent / "assets" / "icons"

        build_explorer_diagram(
            root=self.root,
            output_path=output,
            output_format="png",
            include_dotfiles=False,
            extra_patterns=(),
            max_depth=None,
            max_nodes=0,
            icon_dir=icon_dir,
        )

        png = output.with_suffix(".png")
        self.assertTrue(png.is_file())
        self.assertGreater(png.stat().st_size, 0)

    def test_explorer_png_does_not_search_the_rows_for_each_parent(self) -> None:
        passes = []

        class CountingRows(list):
            def __iter__(self):
                passes.append(None)
                return super().__iter__()

        rows, file_count = MODULE.collect_rows(self.root, False, (), None, 0)
        MODULE.build_explorer_diagram(
            CountingRows(rows),
            file_count,
            self.root / "project-structure",
            "png",
            SCRIPT_PATH.parent.parent / "assets" / "icons",
        )

        # One pass to count the files and one to draw them.
        self.assertEqual(len(passes), 2)

    def test_mermaid_and_markdown_include_complete_tree(self) -> None:
        output = self.root / "project-structure"
        icon_dir = SCRIPT_PATH.parent.parent / "assets" / "icons"

        build_explorer_diagram(
            root=self.root,
            output_path=output,
            output_format="mmd",
            include_dotfiles=False,
            extra_patterns=(),
            max_depth=None,
            max_nodes=0,
            icon_dir=icon_dir,
        )
        mmd = output.with_suffix(".mmd").read_text(encoding="utf-8")

        build_explorer_diagram(
            root=self.root,
            output_path=output,
            output_format="md",
            include_dotfiles=False,
            extra_patterns=(),
            max_depth=None,
            max_nodes=0,
            icon_dir=icon_dir,
        )
        md = output.with_suffix(".md").read_text(encoding="utf-8")

        for content in (mmd, md):
            self.assertIn("src", content)
            self.assertIn("Main.java", content)
            self.assertIn("application.properties", content)
            self.assertIn("README.md", content)

    def test_explorer_visual_snapshot(self) -> None:
        output = self.root / "project-structure"
        icon_dir = SCRIPT_PATH.parent.parent / "assets" / "icons"

        build_explorer_diagram(
            root=self.root,
            output_path=output,
            output_format="svg",
            include_dotfiles=False,
            extra_patterns=(),
            max_depth=None,
            max_nodes=0,
            icon_dir=icon_dir,
        )

        svg = output.with_suffix(".svg").read_text(encoding="utf-8")
        snapshot_path = (
            SCRIPT_PATH.parent.parent
            / "tests"
            / "snapshots"
            / "explorer-structure.json"
        )
        snapshot = json.loads(snapshot_path.read_text(encoding="utf-8"))

        for row in snapshot["rows"]:
            self.assertIn(row, svg)
        for marker in snapshot["required_svg_markers"]:
            self.assertIn(marker, svg)

    def drawn_paths(self, text: str, nodes: str, edges: str) -> list[str]:
        """Return each drawn node, in order, as the path that its edges give it."""
        names = {key: html.unescape(name) for key, name in re.findall(nodes, text)}
        parents = {child: parent for parent, child in re.findall(edges, text)}

        def path(key: str) -> str:
            if key not in parents:
                return "."
            above = path(parents[key])
            return names[key] if above == "." else f"{above}/{names[key]}"

        return [path(key) for key in names]

    def test_svg_mermaid_and_dot_draw_the_expected_tree(self) -> None:
        (self.root / "src" / "deep").mkdir()
        (self.root / "src" / "deep" / "Deep.kt").touch()
        (self.root / "docs").mkdir()
        (self.root / "docs" / "guide.md").touch()
        (self.root / ".env").touch()
        (self.root / "link").symlink_to("src")
        (self.root / "link.md").symlink_to("README.md")
        docs = ["docs", "docs/guide.md"]
        deep = ["src", "src/deep", "src/deep/Deep.kt"]
        sources = [*deep, "src/application.properties", "src/Main.java"]
        cases = (
            ((), [*docs, *sources, "README.md"]),
            (("--include-dotfiles",), [*docs, *sources, ".env", "README.md"]),
            (("--exclude", "*.md"), ["docs", *sources]),
            (("--include-dir", "src/deep"), sources),
            (("--max-depth", "0"), []),
            (("--max-depth", "1"), ["docs", "src", "README.md"]),
            (("--max-nodes", "2"), [*docs, *deep]),
        )
        for args, paths in cases:
            expected = [".", *paths]
            with self.subTest(args=args), tempfile.TemporaryDirectory() as out_dir:
                texts = {}
                for output_format in ("svg", "mmd", "dot"):
                    result = self.run_cli(
                        "--output", f"{out_dir}/d", "--format", output_format, *args
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)
                    texts[output_format] = Path(
                        f"{out_dir}/d.{output_format}"
                    ).read_text("utf-8")
                names = re.findall(r'<text x="40" [^>]*>(.*?)</text>', texts["svg"])
                self.assertEqual(
                    names, [self.root.name, *(Path(path).name for path in paths)]
                )
                self.assertEqual(
                    self.drawn_paths(
                        texts["mmd"],
                        r'(?m)(?:^  |--> )(R|N\d+)\[/?"(.*?)"',
                        r"(R|N\d+) --> (N\d+)",
                    ),
                    expected,
                )
                self.assertEqual(
                    self.drawn_paths(
                        texts["dot"],
                        r'(n\d+) \[label=.*?<TD ALIGN="LEFT">(?:<B>)?(.*?)(?:</B>)?</TD>',
                        r"(n\d+) -> (n\d+);",
                    ),
                    expected,
                )
                files = sum((self.root / path).is_file() for path in paths)
                self.assertIn(f"Rendered file nodes: {files}\n", result.stdout)

    def test_collected_rows_match_the_tree(self) -> None:
        self.reset_root()
        for name in ("a.txt", "b.txt", "C.txt", ".env"):
            (self.root / name).touch()
        (self.root / "beta" / "deep" / "deeper").mkdir(parents=True)
        (self.root / "beta" / "deep" / "deeper" / "x.txt").touch()
        (self.root / "beta" / "mid.txt").touch()
        (self.root / "Zeta").mkdir()
        (self.root / "Zeta" / "z.txt").touch()
        (self.root / "link_file").symlink_to("a.txt")
        (self.root / "link_dir").symlink_to("beta")
        os.mkfifo(self.root / "pipe")
        locked = []
        if os.geteuid() != 0:  # root can read a directory without permissions
            directory = self.root / "locked"
            directory.mkdir()
            (directory / "secret.txt").touch()
            directory.chmod(0)
            self.addCleanup(directory.chmod, 0o755)
            locked = [(1, "locked", True)]
        top = (0, self.root.name, True)
        root_files = [(1, "a.txt", False), (1, "b.txt", False), (1, "C.txt", False)]
        beta = [
            (1, "beta", True),
            (2, "deep", True),
            (3, "deeper", True),
            (4, "x.txt", False),
            (2, "mid.txt", False),
        ]
        zeta = [(1, "Zeta", True), (2, "z.txt", False)]
        cases = (
            (None, (), [top, *beta, *locked, *zeta, *root_files], 6),
            (1, (), [top, (1, "beta", True), *locked, (1, "Zeta", True), *root_files], 3),
            (None, ("beta/deep",), [top, *beta], 2),
        )
        for max_depth, include_dirs, expected, expected_count in cases:
            with self.subTest(max_depth=max_depth, include_dirs=include_dirs):
                rows, file_count = MODULE.collect_rows(
                    self.root, False, (), max_depth, 0, include_dirs
                )

                self.assertEqual(
                    [(row.depth, row.name, row.is_directory) for row in rows], expected
                )
                self.assertEqual(file_count, expected_count)

    def test_absolute_directory_include_is_normalized(self) -> None:
        (self.root / "app").mkdir()
        (self.root / "app" / "App.kt").write_text("class App", encoding="utf-8")

        file_count, rendered_nodes = walk_counts(
            self.root,
            False,
            (),
            None,
            0,
            include_dirs=(str(self.root / "app"),),
        )

        self.assertEqual(file_count, 1)
        self.assertEqual(rendered_nodes, 1)

    def test_directory_include_filter_limits_covered_tree(self) -> None:
        (self.root / "app").mkdir()
        (self.root / "app" / "App.kt").write_text("class App", encoding="utf-8")
        (self.root / "docs").mkdir()
        (self.root / "docs" / "guide.md").write_text("# Guide", encoding="utf-8")

        file_count, rendered_nodes = walk_counts(
            self.root,
            False,
            (),
            None,
            0,
            include_dirs=("app",),
        )

        self.assertEqual(file_count, 1)
        self.assertEqual(rendered_nodes, 1)

        output = self.root / "project-structure"
        icon_dir = SCRIPT_PATH.parent.parent / "assets" / "icons"
        build_explorer_diagram(
            root=self.root,
            output_path=output,
            output_format="svg",
            include_dotfiles=False,
            extra_patterns=(),
            max_depth=None,
            max_nodes=0,
            icon_dir=icon_dir,
            include_dirs=("app",),
        )
        svg = output.with_suffix(".svg").read_text(encoding="utf-8")
        self.assertIn("App.kt", svg)
        self.assertNotIn("guide.md", svg)

    def test_pdf_output_is_multi_page(self) -> None:
        for index in range(301):
            (self.root / f"file-{index:03}.txt").write_text(
                str(index),
                encoding="utf-8",
            )
        output = self.root / "project-structure"
        icon_dir = SCRIPT_PATH.parent.parent / "assets" / "icons"

        build_explorer_diagram(
            root=self.root,
            output_path=output,
            output_format="pdf",
            include_dotfiles=False,
            extra_patterns=(),
            max_depth=None,
            max_nodes=0,
            icon_dir=icon_dir,
        )

        pdf = output.with_suffix(".pdf")
        self.assertTrue(pdf.is_file())
        self.assertGreater(pdf.stat().st_size, 0)
        pdf_bytes = pdf.read_bytes()
        page_markers = pdf_bytes.count(b"/Type /Page")
        self.assertGreater(page_markers, 1)

    def test_pdf_continuation_text_uses_the_language(self) -> None:
        for index in range(301):
            (self.root / f"file-{index:03}.txt").touch()
        rows, file_count = MODULE.collect_rows(self.root, False, (), None, 0)
        for language, expected in (
            ("en", f"Continues from: {self.root.name}"),
            ("es", f"Continúa desde: {self.root.name}"),
        ):
            with self.subTest(language=language), mock.patch(
                "PIL.ImageDraw.ImageDraw.text", autospec=True
            ) as draw_text:
                MODULE.build_explorer_diagram(
                    rows,
                    file_count,
                    self.root / "project-structure",
                    "pdf",
                    SCRIPT_PATH.parent.parent / "assets" / "icons",
                    MODULE.load_texts(language),
                )

                texts = [call.args[2] for call in draw_text.call_args_list]
                self.assertEqual(
                    [text for text in texts if text.startswith("Contin")], [expected]
                )

    def test_bounded_mermaid_applies_limit_independently(self) -> None:
        shutil.rmtree(self.root / "src")
        (self.root / "README.md").unlink()
        (self.root / "A.txt").write_text("a", encoding="utf-8")
        (self.root / "B.txt").write_text("b", encoding="utf-8")
        (self.root / "C.txt").write_text("c", encoding="utf-8")
        output = self.root / "project-structure"
        icon_dir = SCRIPT_PATH.parent.parent / "assets" / "icons"

        build_explorer_diagram(
            root=self.root,
            output_path=output,
            output_format="mmd",
            include_dotfiles=False,
            extra_patterns=(),
            max_depth=None,
            max_nodes=2,
            icon_dir=icon_dir,
        )
        mmd = output.with_suffix(".mmd").read_text(encoding="utf-8")

        included_files = [
            name
            for name in ("A.txt", "B.txt", "C.txt")
            if name in mmd
        ]
        self.assertEqual(included_files, ["A.txt", "B.txt"])

    def run_cli(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(SCRIPT_PATH), "--root", str(self.root), *args],
            capture_output=True,
            text=True,
        )

    def test_jpg_is_generated(self) -> None:
        output = self.root / "out"
        result = self.run_cli("--output", str(output), "--format", "jpg")

        self.assertEqual(result.returncode, 0, result.stderr)
        content = output.with_suffix(".jpg").read_bytes()
        self.assertTrue(content.startswith(b"\xff\xd8"))

    def test_output_under_a_file_fails_without_a_traceback(self) -> None:
        (self.root / "notes.txt").write_text("keep", encoding="utf-8")

        result = self.run_cli("--output", "notes.txt/x", "--format", "mmd")

        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("Error while generating diagram: ", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_removed_layout_option_is_an_argument_error(self) -> None:
        result = self.run_cli("--layout", "cluster")

        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("unrecognized arguments: --layout", result.stderr)

    def test_output_without_a_file_name_is_rejected(self) -> None:
        before = sorted(self.root.rglob("*"))
        temp_home = tempfile.TemporaryDirectory()
        self.addCleanup(temp_home.cleanup)
        home = Path(temp_home.name) / "home"
        home.mkdir()
        patched = mock.patch.dict(os.environ, {"HOME": str(home)})
        patched.start()
        self.addCleanup(patched.stop)
        for output in ("/", ".", "", "..", "sub/..", "sub/.", "sub/", "~"):
            with self.subTest(output=output):
                result = self.run_cli("--output", output, "--format", "mmd")

                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn("Error: --output needs a file name", result.stderr)
                self.assertEqual(list(Path(temp_home.name).rglob("*")), [home])
                self.assertEqual(sorted(self.root.rglob("*")), before)
                self.assertEqual(
                    list(self.root.parent.glob(f"{self.root.name}.*")), []
                )

    def test_output_inside_root_is_not_part_of_the_diagram(self) -> None:
        (self.root / "docs").mkdir()
        (self.root / "docs" / "tree[1].svg").write_text("", encoding="utf-8")
        for _ in range(2):
            result = self.run_cli("--output", "tree[1]")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Scanned files: 4", result.stdout)

        mermaid = (self.root / "tree[1].mmd").read_text(encoding="utf-8")
        self.assertEqual(mermaid.count("tree#91;1#93;"), 1)

    def test_only_generated_formats_are_left_out(self) -> None:
        result = self.run_cli("--output", "README", "--format", "mmd")

        self.assertEqual(result.returncode, 0, result.stderr)
        mermaid = (self.root / "README.mmd").read_text(encoding="utf-8")
        self.assertIn("README.md", mermaid)
        self.assertNotIn("README.mmd", mermaid)

    def run_main(self, limit: int, *args: str) -> tuple[int, str, str]:
        """Run main() in this process with a small PNG row limit."""
        argv = ["x", "--root", str(self.root), *args]
        stdout, stderr = io.StringIO(), io.StringIO()
        with mock.patch.object(MODULE, "PNG_MAX_ROWS", limit), mock.patch.object(
            sys, "argv", argv
        ), contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = MODULE.main()
        return code, stdout.getvalue(), stderr.getvalue()

    def test_png_row_limit_is_2500(self) -> None:
        self.assertEqual(MODULE.PNG_MAX_ROWS, 2500)

    def test_png_at_the_row_limit_is_generated(self) -> None:
        # Two directories and three files make five rows.
        code, _, stderr = self.run_main(5, "--format", "png")

        self.assertEqual((code, stderr), (0, ""))
        self.assertTrue((self.root / "project-structure.png").is_file())

    def test_png_over_the_row_limit_fails_without_writing(self) -> None:
        before = sorted(self.root.rglob("*"))

        code, stdout, stderr = self.run_main(4, "--format", "png")

        self.assertEqual((code, stdout), (1, ""))
        for text in (
            "5 rows", "limit is 4", "--format svg", "--max-depth", "--include-dir",
            "--exclude", "--max-nodes (files only)",
        ):
            self.assertIn(text, stderr)
        self.assertEqual(sorted(self.root.rglob("*")), before)

    def test_all_over_the_row_limit_skips_only_the_png(self) -> None:
        code, stdout, stderr = self.run_main(4)

        self.assertEqual(code, 0, stderr)
        self.assertIn("Warning: PNG skipped: 5 rows", stderr)
        self.assertIn("An existing PNG file is not updated.", stderr)
        for extension in ("svg", "pdf", "mmd", "md"):
            self.assertTrue((self.root / f"project-structure.{extension}").is_file())
            self.assertIn(f"project-structure.{extension}\n", stdout)
        self.assertFalse((self.root / "project-structure.png").exists())
        self.assertNotIn(".png", stdout)

    def reset_root(self) -> None:
        shutil.rmtree(self.root / "src")
        (self.root / "README.md").unlink()

    def write_files(self, count: int) -> None:
        self.reset_root()
        for index in range(count):
            (self.root / f"f{index:03}").touch()

    def write_tree_of_size(self, size: int) -> None:
        """Create files whose Mermaid text, with its final newline, has `size` characters."""
        self.reset_root()
        used = len(f'flowchart TB\n  R["{MODULE.mermaid_label(self.root.name)}"]\n')
        index = 1
        while size - used > 250:
            name = f"{index:03}".ljust(200, "x")
            (self.root / name).touch()
            used += len(f'  R --> N{index}["{name}"]\n')
            index += 1
        (self.root / ("z" * (size - used - len(f'  R --> N{index}[""]\n')))).touch()

    def run_mermaid(self, output_format: str, *args: str) -> tuple[str, str]:
        """Run the CLI with the output outside the root and return file text and stderr."""
        with tempfile.TemporaryDirectory() as out_dir:
            output = Path(out_dir) / "tree.v2"
            result = self.run_cli(
                "--output", str(output), "--format", output_format, *args
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            text = Path(f"{output}.{output_format}").read_text(encoding="utf-8")
        return text, result.stderr

    def test_mermaid_at_edge_limit_has_no_warning(self) -> None:
        self.write_files(MODULE.MERMAID_MAX_EDGES)
        note = MODULE.load_texts("en")["mermaid_limit"]
        for output_format in ("mmd", "md"):
            with self.subTest(output_format=output_format):
                text, stderr = self.run_mermaid(output_format)
                self.assertEqual(text.count(" --> "), 500)
                self.assertNotIn("Warning:", stderr)
                self.assertNotIn(note, text)

    def test_mermaid_over_edge_limit_warns_and_adds_note_to_markdown(self) -> None:
        self.write_files(MODULE.MERMAID_MAX_EDGES + 1)
        for language in ("en", "es"):
            note = MODULE.load_texts(language)["mermaid_limit"]
            for output_format in ("mmd", "md"):
                with self.subTest(language=language, output_format=output_format):
                    text, stderr = self.run_mermaid(output_format, "--lang", language)
                    self.assertEqual(stderr.count("Warning:"), 1)
                    self.assertIn(f"tree.v2.{output_format}: 501 edges, ", stderr)
                    if output_format == "md":
                        self.assertTrue(text.endswith(f"\n```\n\n> {note}\n"))
                    else:
                        self.assertNotIn(note, text)

    def test_mermaid_at_character_limit_has_no_warning(self) -> None:
        self.write_tree_of_size(MODULE.MERMAID_MAX_CHARACTERS)

        text, stderr = self.run_mermaid("mmd")

        self.assertEqual(len(text), 50_000)
        self.assertNotIn("Warning:", stderr)

    def test_mermaid_over_character_limit_warns(self) -> None:
        self.write_tree_of_size(MODULE.MERMAID_MAX_CHARACTERS + 1)

        text, stderr = self.run_mermaid("mmd")

        self.assertLess(text.count(" --> "), MODULE.MERMAID_MAX_EDGES)
        self.assertIn(" 50001 characters.", stderr)

    def test_mermaid_counts_emoji_as_two_characters(self) -> None:
        self.write_tree_of_size(MODULE.MERMAID_MAX_CHARACTERS)
        first = self.root / "001".ljust(200, "x")
        first.rename(self.root / ("001".ljust(199, "x") + "\U0001f600"))

        text, stderr = self.run_mermaid("mmd")

        self.assertEqual(len(text), 50_000)
        self.assertIn(" 50001 characters.", stderr)

    def test_svg_over_edge_limit_has_no_warning(self) -> None:
        self.write_files(MODULE.MERMAID_MAX_EDGES + 1)

        _, stderr = self.run_mermaid("svg")

        self.assertNotIn("Warning:", stderr)

    def test_mermaid_limit_note_states_the_limits_in_every_language(self) -> None:
        for language in ("en", "es"):
            with self.subTest(language=language):
                note = MODULE.load_texts(language)["mermaid_limit"]
                self.assertIn(str(MODULE.MERMAID_MAX_EDGES), note)
                self.assertIn(str(MODULE.MERMAID_MAX_CHARACTERS), note)

    def test_truncated_tree_shows_the_omitted_files_as_a_node(self) -> None:
        self.write_files(3)
        for language in ("en", "es"):
            notice = MODULE.omitted_notice(MODULE.load_texts(language), 1)
            node = (
                f'\n  omitted["{notice}"]\n  style omitted stroke-dasharray: 5 5'
            )
            for output_format, end in (("mmd", "\n"), ("md", "\n```")):
                with self.subTest(language=language, output_format=output_format):
                    text, _ = self.run_mermaid(
                        output_format, "--max-nodes", "2", "--lang", language
                    )

                    self.assertTrue(text.endswith(node + end), text)
                    self.assertEqual(text.count(notice), 1)
                    self.assertNotIn("%%", text)

    def test_mermaid_label_splits_icon_names(self) -> None:
        for prefix in ("fa", "fab", "fak", "fal", "far", "fas"):
            self.assertEqual(
                MODULE.mermaid_label(f"x{prefix}:fa-car"), f"x{prefix}:#8203;fa-car"
            )
        self.assertEqual(MODULE.mermaid_label("http://a:80 fa: b"), "http://a:80 fa: b")

    def test_display_text_replaces_a_lone_surrogate(self) -> None:
        self.assertEqual(MODULE.display_text("a\ud800b\udfff"), "a\ufffdb\ufffd")
        self.assertEqual(MODULE.display_text("a\udcc3\udca9\udcff"), "a\u00e9\ufffd")

    def test_mermaid_label_splits_math_marks(self) -> None:
        self.assertEqual(MODULE.mermaid_label("$$$ a$b"), "$#8203;$#8203;$ a$b")

    def test_omitted_notice_is_escaped_as_a_mermaid_label(self) -> None:
        rows, file_count = MODULE.collect_rows(self.root, False, (), None, 1)
        texts = {**MODULE.load_texts("en"), "omitted_files": 'Left "out" [{count}]'}

        MODULE.build_explorer_diagram(
            rows, file_count, self.root / "d", "mmd", self.root, texts
        )

        self.assertIn(
            '  omitted["Left #34;out#34; #91;2#93;"]\n',
            (self.root / "d.mmd").read_text(encoding="utf-8"),
        )

    def test_locale_texts_are_escaped_in_markdown_notes_and_the_dot_notice(self) -> None:
        self.write_files(MODULE.MERMAID_MAX_EDGES + 2)
        rows, file_count = MODULE.collect_rows(self.root, False, (), None, 501)
        texts = {
            **MODULE.load_texts("en"),
            "omitted_files": "<b> C:\\ {count}\\",
            "mermaid_limit": "<i>[x](y)",
        }

        for output_format in ("md", "dot"):
            with contextlib.redirect_stderr(io.StringIO()):
                MODULE.build_explorer_diagram(
                    rows, file_count, self.root / "d", output_format, self.root, texts
                )

        markdown = (self.root / "d.md").read_text(encoding="utf-8")
        self.assertTrue(
            markdown.endswith(
                "\n> &lt;b&gt; C:\\\\ 1\\\\\n\n> &lt;i&gt;\\[x\\](y)\n"
            ),
            markdown[-80:],
        )
        dot = (self.root / "d.dot").read_text(encoding="utf-8")
        self.assertIn('label="&lt;b&gt; C:\\\\ 1\\\\"];', dot)

    def test_truncated_tree_at_edge_limit_does_not_count_the_notice(self) -> None:
        self.write_files(MODULE.MERMAID_MAX_EDGES + 1)
        for output_format in ("mmd", "md"):
            with self.subTest(output_format=output_format):
                text, stderr = self.run_mermaid(output_format, "--max-nodes", "500")

                self.assertEqual(text.count(" --> "), 500)
                self.assertIn("omitted[", text)
                self.assertNotIn("Warning:", stderr)

    def test_truncated_tree_over_edge_limit_counts_the_final_text(self) -> None:
        self.write_files(MODULE.MERMAID_MAX_EDGES + 2)

        text, stderr = self.run_mermaid("mmd", "--max-nodes", "501")

        self.assertIn(f": 501 edges, {len(text)} characters.", stderr)

    def test_truncated_tree_over_the_limit_reports_both(self) -> None:
        self.write_files(MODULE.MERMAID_MAX_EDGES + 2)
        texts = MODULE.load_texts("en")

        text, stderr = self.run_mermaid("md", "--max-nodes", "501")

        self.assertIn("Warning:", stderr)
        self.assertIn("1 additional files were omitted.", stderr)
        # Mermaid does not draw this diagram, so the notice is repeated below it.
        self.assertTrue(
            text.endswith(
                f"\n```\n\n> {MODULE.omitted_notice(texts, 1)}"
                f"\n\n> {texts['mermaid_limit']}\n"
            )
        )

    def test_include_dir_forms_that_name_a_directory_are_accepted(self) -> None:
        (self.root / "src" / "deep").mkdir()
        (self.root / "src" / "deep" / "Deep.kt").touch()
        (self.root / "app" / "[id]").mkdir(parents=True)
        (self.root / "app" / "[id]" / "Page.kt").touch()
        (self.root / ".github").mkdir()
        (self.root / ".github" / "ci.yml").touch()
        # No user has this name, so it is a real directory and not a home.
        (self.root / "~tilde").mkdir()
        (self.root / "~tilde" / "Tilde.kt").touch()
        alias_dir = tempfile.TemporaryDirectory()
        self.addCleanup(alias_dir.cleanup)
        alias = Path(alias_dir.name) / "alias"
        alias.symlink_to(self.root)
        absolute = str(self.root / "src" / "deep")
        cases = [
            (("--include-dir", value), "Deep.kt")
            for value in (
                "src/deep", "src/deep/", "./src/deep", " src/deep ", absolute,
                f"{absolute}/", f"{alias}/src/deep", "src/d*", "s*",
            )
        ]
        cases += [
            (("--include-dir", "app/[id]"), "Page.kt"),
            (("--include-dir", "~tilde"), "Tilde.kt"),
            (("--include-dir", str(self.root / "app" / "[id]")), "Page.kt"),
            (("--include-dir", ".github", "--include-dotfiles"), "ci.yml"),
            (("--include-dir", "src/deep", "--max-depth", "2"), "deep"),
        ]
        for args, expected in cases:
            with self.subTest(args=args), tempfile.TemporaryDirectory() as out_dir:
                result = self.run_cli(
                    *args, "--output", f"{out_dir}/d", "--format", "mmd"
                )

                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(expected, Path(f"{out_dir}/d.mmd").read_text("utf-8"))

    def test_include_dir_star_accepts_a_directory_with_only_files(self) -> None:
        for value in ("src/*", "src/**", f"{self.root}/src/*", f"{self.root}/src/**"):
            with self.subTest(value=value), tempfile.TemporaryDirectory() as out_dir:
                result = self.run_cli(
                    "--include-dir", value, "--output", f"{out_dir}/d", "--format", "mmd"
                )

                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("Main.java", Path(f"{out_dir}/d.mmd").read_text("utf-8"))

    def test_include_dir_that_draws_no_directory_is_rejected(self) -> None:
        (self.root / "src" / "deep").mkdir()
        (self.root / ".github").mkdir()
        (self.root / "node_modules").mkdir()
        (self.root / "link").symlink_to("src")
        (self.root / "loop_a").symlink_to("loop_b")
        (self.root / "loop_b").symlink_to("loop_a")
        before = sorted(path for path in self.root.rglob("*") if not path.is_dir())
        with tempfile.TemporaryDirectory() as outside:
            (Path(outside) / "loop").symlink_to("loop")
            values = (
                "nope", "src/nope", "README.md", "src/Main.java", outside, "..",
                "src/../src", "link", str(self.root / "link"), "n*", "*deep", "",
                ".", "./", str(self.root), ".github", "node_modules",
                "~no-such-user-here/x", "loop_a", str(self.root / "loop_a"),
                str(self.root / "loop_a" / "x"), "src/nope/*", "src/nope/**",
                # A loop outside the root is met while looking for the root.
                str(Path(outside) / "loop"),
            )
            cases = [(("--include-dir", value), value) for value in values]
            cases += [
                (("--include-dir", "src", "--include-dir", "nope"), "nope"),
                (("--include-dir", "src", "--exclude", "src"), "src"),
                (("--include-dir", "src/deep", "--max-depth", "1"), "src/deep"),
            ]
            for args, value in cases:
                with self.subTest(args=args):
                    result = self.run_cli(*args, "--output", "sub/tree")

                    self.assertEqual(result.returncode, 2, result.stderr)
                    self.assertIn(
                        f"Error: --include-dir '{value}' draws no directory: it does "
                        "not exist under ",
                        result.stderr,
                    )
                    self.assertIn(
                        "or it is excluded, hidden or deeper than --max-depth.",
                        result.stderr,
                    )
                    after = self.root.rglob("*")
                    self.assertEqual(
                        sorted(path for path in after if not path.is_dir()), before
                    )
                    self.assertFalse((self.root / "sub" / ".structure-icons").exists())

    def test_marks_inside_a_bare_url_are_not_escaped(self) -> None:
        url = "http://ab.example/x_y_z*~"

        self.assertEqual(MODULE.table_cell(url), url)
        self.assertEqual(
            MODULE.table_cell(f"__init__ {url} a_b www.ab.example/c_d"),
            f"\\_\\_init\\_\\_ {url} a\\_b www.ab.example/c_d",
        )
        self.assertEqual(
            MODULE.table_cell("https://a.example/x_|<[_]"),
            "https://a.example/x_\\|&lt;\\[_\\]",
        )


if __name__ == "__main__":
    unittest.main()
