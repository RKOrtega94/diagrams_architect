import contextlib
import csv
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import xml.etree.ElementTree as ET
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import build_graph as MODULE  # noqa: E402
import generate_project_structure as STRUCTURE  # noqa: E402

TEXTS = STRUCTURE.load_texts("es")

# Stands in for jQAssistant: records its arguments and writes the CSV reports.
FAKE_JQASSISTANT = """#!{python}
import pathlib, sys
with open("calls.txt", "a", encoding="utf-8") as calls:
    calls.write("\\n".join(sys.argv[1:]) + "\\n")
if {fail!r} == sys.argv[1]:
    print("2026-01-01 [main] ERROR Main - broken store")
    sys.exit(1)
store = pathlib.Path("jqassistant/store")
if sys.argv[1] == "scan":
    if store.exists():
        sys.exit("ERROR store not empty")
    store.mkdir(parents=True)
if sys.argv[1] == "analyze":
    reports = pathlib.Path("jqassistant/report/csv")
    reports.mkdir(parents=True, exist_ok=True)
    root = {root!r}
    (reports / "graph_Modules.csv").write_text(
        '"Artifact","Classes","Routes","Tables","Tasks"\\n'
        f'"{{root}}/modules/orders/domain/build/classes/java/main","10","0","2","0"\\n'
        f'"{{root}}/modules/orders/infra/build/classes/java/main","5","3","0","1"\\n'
        f'"{{root}}/app/build/classes/java/main","4","0","0","0"\\n', encoding="utf-8")
    (reports / "graph_ModuleDependencies.csv").write_text(
        '"Source","Target","Dependencies","Example"\\n'
        f'"{{root}}/modules/orders/infra/build/classes/java/main","{{root}}/modules/orders/domain/build/classes/java/main","7","a.B -> a.C"\\n'
        f'"{{root}}/app/build/classes/java/main","{{root}}/modules/orders/domain/build/classes/java/main","2","x.App -> a.C"\\n'
        f'"{{root}}/app/build/classes/java/main","{{root}}/modules/orders/infra/build/classes/java/main","1","x.App -> a.B"\\n', encoding="utf-8")
    (reports / "graph_ModuleSystems.csv").write_text(
        '"Artifact","System","Methods","Example"\\n'
        f'"{{root}}/modules/orders/infra/build/classes/java/main","S3","2","a.Store:12"\\n', encoding="utf-8")
"""


class BuildGraphTests(unittest.TestCase):
    def setUp(self) -> None:
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        self.base = Path(temp_dir.name).resolve()
        self.root = self.base / "project"
        self.root.mkdir()

    def add_classes(self, directory: str, count: int = 1) -> Path:
        path = self.root / directory
        (path / "pkg").mkdir(parents=True)
        for index in range(count):
            (path / "pkg" / f"C{index}.class").write_bytes(b"")
        return path

    def add_sample_project(self) -> None:
        for module in ("modules/orders/domain", "modules/orders/infra", "app"):
            self.add_classes(f"{module}/build/classes/java/main")

    def test_control_characters_of_a_path_do_not_reach_the_terminal(self) -> None:
        self.add_classes("m\x1b]0;x\x07/build/classes/kotlin/a/main", 2)
        self.add_classes("m\x1b]0;x\x07/build/classes/kotlin/b/main")

        for args, fail in (((), "scan"), (("--classes", "no\x1bne"), "")):
            with self.subTest(args=args):
                result = self.run_cli(*args, fail=fail)

                self.assertNotEqual(result.returncode, 0)
                self.assertNotIn("\x1b", result.stderr + result.stdout)

    def test_control_characters_of_output_and_graph_paths_are_not_printed(self):
        self.add_sample_project()

        result = self.run_cli("--output", "o\x1bx/map", "--graph", "g\x1bx")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Generated diagram: ", result.stdout)
        self.assertIn("Graph: ", result.stdout)
        self.assertNotIn("\x1b", result.stdout + result.stderr)

    def test_control_characters_of_a_build_error_are_not_printed(self):
        self.add_sample_project()
        argv = ["build_graph.py", "--root", str(self.root)]
        argv += ["--graph", str(self.base / "graph")]
        argv += ["--output", str(self.base / "map")]
        error = RuntimeError("first\x1b]0;x\nsecond\x1b")

        with mock.patch.object(sys, "argv", argv):
            with mock.patch.object(MODULE, "build_graph", side_effect=error):
                with contextlib.redirect_stderr(io.StringIO()) as stderr:
                    with contextlib.redirect_stdout(io.StringIO()):
                        code = MODULE.main()

        self.assertEqual(code, 1)
        self.assertIn("Error while building graph: first", stderr.getvalue())
        self.assertIn("\nsecond", stderr.getvalue())
        self.assertNotIn("\x1b", stderr.getvalue())

    def run_cli(self, *args: str, fail: str = "") -> subprocess.CompletedProcess:
        fake = self.base / "jqassistant"
        fake.write_text(
            FAKE_JQASSISTANT.format(
                python=sys.executable, fail=fail, root=self.root.as_posix()
            ),
            encoding="utf-8",
        )
        fake.chmod(0o755)
        return subprocess.run(
            [
                sys.executable,
                str(SCRIPTS_DIR / "build_graph.py"),
                "--root",
                str(self.root),
                "--graph",
                "graph",
                "--jqassistant",
                str(fake),
                *args,
            ],
            cwd=self.base,
            capture_output=True,
            text=True,
        )

    def test_finds_gradle_and_maven_classes_but_not_tests_or_empty_directories(self):
        expected = {
            self.add_classes("a/build/classes/java/main"),
            self.add_classes("a/build/classes/kotlin/main"),
            self.add_classes("b/target/classes"),
        }
        self.add_classes("a/build/classes/java/test")
        self.add_classes("b/target/test-classes")
        self.add_classes("node_modules/c/target/classes")
        (self.root / "d/build/classes/java/main").mkdir(parents=True)

        found, skipped = MODULE.find_class_dirs(self.root)

        self.assertEqual(set(found), expected)
        self.assertEqual(skipped, [])

    def test_reports_builds_whose_classes_are_not_in_a_known_directory(self):
        self.add_classes("shared/build/classes/kotlin/main")
        self.add_classes("androidApp/build/intermediates/javac/debug/classes")

        _, skipped = MODULE.find_class_dirs(self.root)

        self.assertEqual(skipped, [self.root / "androidApp/build"])

    def test_finds_modules_inside_a_folder_named_like_a_build_directory(self):
        nested = self.add_classes("target/build/classes/java/main")

        found, skipped = MODULE.find_class_dirs(self.root)

        self.assertEqual((found, skipped), ([nested], []))
        self.assertEqual(MODULE.module_name(nested, self.root, 0), "target")

    def test_system_with_the_name_of_its_module_is_kept(self):
        link = ("Redis", "Redis", 1, "a.B:1")
        self.assertEqual(len(MODULE.merge_links([link])), 1)

    def test_scans_one_multiplatform_target_per_module(self):
        android = self.add_classes("shared/build/classes/kotlin/android/main", 3)
        desktop = self.add_classes("shared/build/classes/kotlin/desktop/main", 2)

        found, skipped = MODULE.find_class_dirs(self.root)

        self.assertEqual(found, [android])
        self.assertEqual(skipped, [desktop])

    def test_module_name_uses_the_build_directory_and_depth(self):
        path = self.root / "modules/orders/domain/build/classes/java/main"
        self.assertEqual(
            MODULE.module_name(path, self.root, 0), "modules/orders/domain"
        )
        self.assertEqual(MODULE.module_name(path, self.root, 2), "modules/orders")
        self.assertEqual(
            MODULE.module_name(self.root / "target/classes", self.root, 0), "project"
        )

    def test_groups_modules_and_drops_internal_dependencies(self):
        self.add_sample_project()

        result = self.run_cli("--module-depth", "2", "--lang", "es")

        self.assertEqual(result.returncode, 0, result.stderr)
        diagram = (self.base / "module-dependencies.mmd").read_text(encoding="utf-8")
        self.assertIn(
            '"modules/orders<br/>Clases: 15<br/>Rutas: 3<br/>Tablas: 2<br/>Tareas: 1"',
            diagram,
        )
        self.assertIn('m0 -->|"3"| m1', diagram)
        self.assertNotIn('|"7"|', diagram)
        self.assertIn('s0(["S3"])', diagram)
        report = (self.base / "module-dependencies.md").read_text(encoding="utf-8")
        self.assertIn("| app | modules/orders | 3 | x.App -&gt; a.C |", report)
        self.assertIn("| modules/orders | S3 | 2 | a.Store:12 |", report)

    def test_scans_the_classes_and_keeps_the_graph_in_its_directory(self):
        self.add_sample_project()

        self.run_cli()

        config = json.loads(
            (self.base / "graph" / MODULE.CONFIG_FILE).read_text(encoding="utf-8")
        )["jqassistant"]
        self.assertIn(
            f"java:classpath::{self.root.as_posix()}/app/build/classes/java/main",
            config["scan"]["include"]["files"],
        )
        self.assertEqual(config["analyze"]["groups"], ["graph:Default"])
        self.assertEqual(
            config["analyze"]["report"]["properties"],
            {"xml.report.transform-to-html": "false"},
        )

    def test_scanning_removes_old_class_reports(self):
        self.add_sample_project()
        self.assertEqual(self.run_cli().returncode, 0)
        report = MODULE.report_path(self.base / "graph", "Types")
        report.write_text("old", encoding="utf-8")

        self.assertEqual(self.run_cli().returncode, 0)

        self.assertFalse(report.exists())

    def test_skip_scan_draws_a_graph_without_class_reports(self):
        self.add_sample_project()
        self.assertEqual(self.run_cli().returncode, 0)

        result = self.run_cli("--skip-scan")

        self.assertEqual(result.returncode, 0, result.stderr)

    def test_dotted_output_name_is_kept(self):
        self.add_sample_project()

        result = self.run_cli("--output", "my.app")

        self.assertEqual(result.returncode, 0, result.stderr)
        for extension in MODULE.ALL_FORMATS:
            self.assertTrue((self.base / f"my.app.{extension}").is_file())

    def test_output_without_a_file_name_is_rejected_before_the_scan(self):
        self.add_sample_project()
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
                self.assertEqual(
                    sorted(path.name for path in self.base.iterdir()),
                    ["jqassistant", "project"],
                )
                self.assertEqual(list(self.base.parent.glob(f"{self.base.name}.*")), [])

    def test_path_that_cannot_be_resolved_is_rejected(self):
        self.add_sample_project()
        (self.base / "loop").symlink_to("loop")
        unknown, loop = "~no-such-user-here/x", str(self.base / "loop")
        for args, option, value in (
            ((), "--root", unknown),
            ((), "--root", loop),
            ((), "--graph", unknown),
            ((), "--graph", loop),
            (("--skip-scan",), "--graph", unknown),
            ((), "--output", unknown),
            ((), "--classes", loop),
        ):
            with self.subTest(args=args, option=option, value=value):
                result = self.run_cli(*args, option, value)

                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn(f"Error: {option} cannot be resolved: {value}", result.stderr)
                self.assertNotIn("Traceback", result.stderr)

    def test_explicit_classes_replace_the_search(self):
        self.add_sample_project()

        self.run_cli("--classes", "app/build/classes/java/main")

        config = (self.base / "graph" / MODULE.CONFIG_FILE).read_text(encoding="utf-8")
        self.assertIn("app/build", config)
        self.assertNotIn("orders", config)

    def test_relative_jqassistant_path_is_accepted(self):
        self.add_sample_project()
        result = self.run_cli("--jqassistant", "./jqassistant")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_skip_scan_rejects_the_graph_of_another_project(self):
        self.add_sample_project()
        self.assertEqual(self.run_cli().returncode, 0)
        other = self.base / "other"
        other.mkdir()
        result = self.run_cli("--skip-scan", "--root", str(other))
        self.assertEqual(result.returncode, 1)
        self.assertIn("--root", result.stderr)

    def test_unreadable_report_is_an_error_without_traceback(self):
        self.add_sample_project()
        self.assertEqual(self.run_cli().returncode, 0)
        MODULE.report_path(self.base / "graph", "Modules").write_bytes(b"\xe9")
        result = self.run_cli("--skip-scan")
        self.assertEqual(result.returncode, 1)
        self.assertNotIn("Traceback", result.stderr)

    def test_project_without_compiled_classes_is_an_argument_error(self):
        result = self.run_cli()
        self.assertEqual(result.returncode, 2)
        self.assertIn("Compile the project", result.stderr)

    def test_missing_jqassistant_explains_how_to_get_it(self):
        self.add_sample_project()
        result = self.run_cli("--jqassistant", "missing-jqassistant")
        self.assertEqual(result.returncode, 1)
        self.assertIn("Missing jQAssistant", result.stderr)

    def test_jqassistant_failure_is_reported_and_draws_nothing(self):
        self.add_sample_project()
        for step in ("scan", "analyze"):
            with self.subTest(step=step):
                result = self.run_cli(fail=step)
                self.assertEqual(result.returncode, 1)
                self.assertIn("broken store", result.stderr)
                self.assertFalse((self.base / "module-dependencies.mmd").exists())

    def test_excluded_modules_are_left_out_and_reported(self):
        self.add_sample_project()

        self.run_cli("--module-depth", "2", "--exclude", "ap*", "--lang", "es")

        report = (self.base / "module-dependencies.md").read_text(encoding="utf-8")
        self.assertNotIn("| app |", report)
        self.assertNotIn("x.App", report)
        self.assertIn("Módulos omitidos: app", report)

    def test_excluding_every_module_is_an_error(self):
        self.add_sample_project()
        result = self.run_cli("--exclude", "*")
        self.assertEqual(result.returncode, 1)
        self.assertIn("--exclude", result.stderr)

    def test_skip_scan_redraws_the_existing_graph(self):
        self.add_sample_project()
        self.assertEqual(self.run_cli().returncode, 0)
        calls = (self.base / "graph/calls.txt").read_text(encoding="utf-8")

        result = self.run_cli("--skip-scan", "--module-depth", "1")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            (self.base / "graph/calls.txt").read_text(encoding="utf-8"), calls
        )
        diagram = (self.base / "module-dependencies.mmd").read_text(encoding="utf-8")
        self.assertIn('"modules<br/>', diagram)

    def test_skip_scan_without_a_graph_is_an_argument_error(self):
        result = self.run_cli("--skip-scan")
        self.assertEqual(result.returncode, 2)
        self.assertIn("no graph", result.stderr)

    def test_scanning_again_starts_from_an_empty_store(self):
        self.add_sample_project()
        self.assertEqual(self.run_cli().returncode, 0)
        result = self.run_cli()
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_store_of_another_tool_is_not_deleted(self):
        self.add_sample_project()
        store = self.base / "graph/jqassistant/store"
        store.mkdir(parents=True)
        result = self.run_cli()
        self.assertEqual(result.returncode, 1)
        self.assertIn("not created by this script", result.stderr)
        self.assertTrue(store.is_dir())

    def test_old_reports_are_not_reused(self):
        self.add_sample_project()
        self.assertEqual(self.run_cli().returncode, 0)
        # The fake writes no class reports; a scan of an earlier version did.
        for name in MODULE.CLASS_REPORTS:
            MODULE.report_path(self.base / "graph", name).write_text("", encoding="utf-8")
        self.assertEqual(self.run_cli(fail="scan").returncode, 1)
        self.assertEqual(
            list((self.base / "graph").rglob("graph_*.csv")), []
        )

    def test_locale_texts_are_escaped_in_markdown(self):
        texts = {
            key: text if key == "modules_title" else f"{text} <{key}>"
            for key, text in TEXTS.items()
        }
        link = MODULE.Link("a", "b", 1, "x")
        modules = {name: dict.fromkeys(MODULE.COUNTS, 1) for name in ("a", "b")}
        module_map = MODULE.ModuleMap("p", modules, (link,), (link,), ())

        markdown = MODULE.render_markdown(module_map, texts)

        parts = markdown.split("```")
        self.assertNotIn("<", parts[0] + parts[2])
        self.assertIn("&lt;modules\\_note&gt;", parts[2])

    def test_output_that_is_a_link_is_rejected_before_the_scan(self):
        self.add_sample_project()
        victim = self.base / "victim"
        victim.write_text("secret", encoding="utf-8")
        for extension in MODULE.ALL_FORMATS:
            with self.subTest(extension=extension):
                link = self.base / f"module-dependencies.{extension}"
                link.symlink_to(victim)

                result = self.run_cli()

                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertIn(f"{link.name} is a symbolic link", result.stderr)
                self.assertEqual(victim.read_text(encoding="utf-8"), "secret")
                self.assertFalse((self.base / "graph").exists())
                link.unlink()

    def test_links_in_the_graph_directory_are_rejected(self):
        self.add_sample_project()
        outside = self.base / "outside"
        (outside / "csv").mkdir(parents=True)
        victim = outside / "csv" / "graph_Modules.csv"
        victim.write_text("secret", encoding="utf-8")
        graph = self.base / "graph"
        cases = {
            "jqassistant": outside,
            "jqassistant/store": outside,
            "jqassistant/report": outside,
            "jqassistant/report/csv": outside / "csv",
            "jqassistant/report/jqassistant-report.xml": victim,
            MODULE.CONFIG_FILE: victim,
        }
        for name, target in cases.items():
            with self.subTest(name=name):
                shutil.rmtree(graph, ignore_errors=True)
                (graph / name).parent.mkdir(parents=True)
                (graph / name).symlink_to(target)

                result = self.run_cli()

                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertIn(f"{name} is a symbolic link", result.stderr)
                self.assertEqual(victim.read_text(encoding="utf-8"), "secret")
                self.assertFalse((self.base / "module-dependencies.md").exists())

    def test_class_directories_that_lead_outside_the_root_are_not_scanned(self):
        outside = self.base / "outside"
        (outside / "java" / "main").mkdir(parents=True)
        (outside / "java" / "main" / "A.class").write_bytes(b"")
        for link, target in (
            ("a/target/classes", outside),
            ("b/build/classes", outside),
            ("c/build/classes/kotlin/jvm/main", outside),
        ):
            (self.root / link).parent.mkdir(parents=True)
            (self.root / link).symlink_to(target)

        with contextlib.redirect_stderr(io.StringIO()) as stderr:
            self.assertEqual(MODULE.find_class_dirs(self.root), ([], []))

        warnings = stderr.getvalue().splitlines()
        self.assertEqual(len(warnings), 3, warnings)
        for directory, warning in zip(
            ("a/target/classes", "b/build/classes/java/main", "c/build/classes/kotlin/jvm/main"),
            warnings,
        ):
            self.assertIn(f"{self.root / directory}: a link leads outside --root", warning)

    def test_rules_reference_only_existing_concepts(self):
        rules = ET.parse(MODULE.RULES_DIR / "graph.xml").getroot()
        own = {rule.get("id") for rule in rules}
        references = {
            element.get("refId") for element in rules.iter() if element.get("refId")
        }
        self.assertEqual(
            {ref for ref in references if ref.startswith("graph:")} - own, set()
        )
        self.assertEqual(
            {f"graph:{name}" for name in (*MODULE.REPORTS, *MODULE.CLASS_REPORTS)}
            - own,
            set(),
        )


JQASSISTANT = shutil.which(os.environ.get("JQASSISTANT") or "jqassistant")
SPRING = "org.springframework."
WEB = SPRING + "web.bind.annotation."

# Libraries that the rules look for. Only their names matter: they are compiled
# outside the project, so jQAssistant does not scan them, like real dependencies.
ANNOTATIONS = {
    **{
        f"{WEB}{verb}Mapping": "String[] value() default {}; String[] path() default {};"
        for verb in ("Get", "Post", "Put", "Delete", "Patch")
    },
    f"{WEB}RequestMapping": "String[] value() default {}; String[] path() default {}; "
    "RequestMethod[] method() default {};",
    SPRING + "cloud.openfeign.FeignClient": "",
    SPRING + "scheduling.annotation.Scheduled": "",
    SPRING + "context.event.EventListener": "",
    SPRING + "transaction.event.TransactionalEventListener": "",
    "jakarta.persistence.Entity": "",
    "jakarta.persistence.Table": "String name() default \"\";",
    "javax.persistence.Entity": "",
    "javax.persistence.Table": "String name() default \"\";",
    "androidx.room.Entity": "String tableName() default \"\";",
    "androidx.room.Dao": "",
    "androidx.room3.Entity": "String tableName() default \"\";",
    "androidx.room3.Dao": "",
}
# One client for each package prefix of graph:ExternalSystem.
CLIENTS = {
    SPRING + "web.client.RestTemplate": "HTTP",
    SPRING + "web.reactive.function.client.WebClient": "HTTP",
    "okhttp3.OkHttpClient": "HTTP",
    "io.ktor.client.HttpClient": "HTTP",
    "io.grpc.ManagedChannel": "gRPC",
    "software.amazon.awssdk.services.s3.S3Client": "S3",
    SPRING + "vault.core.VaultTemplate": "Vault",
    "org.keycloak.admin.client.Keycloak": "Keycloak",
    SPRING + "mail.MailSender": "SMTP",
    "jakarta.mail.Transport": "SMTP",
    SPRING + "kafka.core.KafkaTemplate": "Kafka",
    "org.apache.kafka.clients.producer.KafkaProducer": "Kafka",
    SPRING + "amqp.core.AmqpTemplate": "RabbitMQ",
    SPRING + "data.redis.core.RedisTemplate": "Redis",
    SPRING + "jdbc.core.JdbcTemplate": "SQL",
    "com.google.firebase.FirebaseApp": "Firebase",
    "dev.gitlive.firebase.FirebaseStore": "Firebase",
}
# Types in a client package that connect to nothing.
NOT_CLIENTS = (SPRING + "web.client.RestClientException", "io.grpc.Status")

DOMAIN_SOURCES = {
    "Order": '@jakarta.persistence.Entity @jakarta.persistence.Table(name = "orders") public class Order {}',
    "Customer": '@javax.persistence.Entity @javax.persistence.Table(name = "customers") public class Customer {}',
    # With a field of a generic type and one of its own type.
    "Note": "@jakarta.persistence.Entity public class Note "
    "{ java.util.List<Order> history; Note previous; }",
    "Draft": '@androidx.room.Entity(tableName = "drafts") public class Draft {}',
    "Cache": "@androidx.room3.Entity public class Cache {}",
    "OrderRepository": "public interface OrderRepository extends "
    "org.springframework.data.repository.CrudRepository<Order, Long> { Order find(); }",
    "DraftDao": "@androidx.room.Dao public interface DraftDao { Draft load(); }",
    "CacheDao": "@androidx.room3.Dao public interface CacheDao { void save(Cache cache); }",
    # A class is not a repository.
    "MemoryStore": "public abstract class MemoryStore implements "
    "org.springframework.data.repository.CrudRepository<Order, Long> {}",
    "OrderCreated": "public class OrderCreated {}",
}

LISTENER = SPRING + "context.event.EventListener"
APP_SOURCES = {
    "OrderController": f"""
        import {WEB}*;
        import com.shop.domain.*;
        @RequestMapping("/orders")
        public class OrderController {{
            {SPRING}context.ApplicationEventPublisher publisher;
            @GetMapping("/{{id}}") void get() {{}}
            @PostMapping void create() {{
                new Object() {{
                    void invoke() {{ publisher.publishEvent(new OrderCreated()); }}
                }};
            }}
            @PutMapping(path = "/{{id}}") void replace() {{}}
            @DeleteMapping("/{{id}}") void delete() {{}}
            @PatchMapping("/{{id}}") void patch() {{}}
            @RequestMapping(value = "/head", method = RequestMethod.HEAD) void head() {{}}
            @RequestMapping("/any") void any() {{}}
        }}""",
    "Health": f"public class Health {{ @{WEB}GetMapping void ping() {{}} }}",
    "Remote": f'@{SPRING}cloud.openfeign.FeignClient public interface Remote {{ @{WEB}GetMapping("/remote") void call(); }}',
    "Listeners": f"""
        import com.shop.domain.*;
        public class Listeners {{
            OrderRepository orders;
            Order[] archived;
            @{LISTENER} void on(OrderCreated event) {{ orders.find(); }}
            @{SPRING}transaction.event.TransactionalEventListener void after(OrderCreated event) {{}}
        }}""",
    # Creates the event but does not publish it.
    "Factory": "public class Factory { Object make() { return new com.shop.domain.OrderCreated(); } }",
    "Jobs": f"""
        public class Jobs {{
            @{SPRING}scheduling.annotation.Scheduled void nightly() {{ new Suspend(); }}
            @{SPRING}scheduling.annotation.Scheduled void hourly() {{ new Flow(); }}
            static class Suspend {{ void invokeSuspend() {{}} }}
            static class Flow {{ void emit() {{}} }}
            // Not a continuation: the class creates itself.
            static class Self {{ static void invoke() {{ new Self(); }} }}
            // Not a continuation: no lambda method name.
            static class Plain {{ void run() {{}} }}
            void start() {{ new Plain(); }}
        }}""",
    "Base": "public interface Base { void place(); }",
    "Service": "public interface Service extends Base {}",
    "ServiceImpl": "public class ServiceImpl implements Service { public void place() {} }",
    "Caller": "public class Caller { void call(Service service) { service.place(); } }",
}


def client_sources() -> tuple[str, list[str]]:
    """Return a class that calls every client once, and the expected links."""
    lines = ["package com.shop.app;", "public class Clients {"]
    links = []

    def add(method: str, body: str, system: str = "", client: str = "") -> None:
        lines.append(f"  void {method}() {{ {body} }}")
        if system:
            links.append(f"connects {method} {system} {len(lines)} {client}")

    for index, (client, system) in enumerate(CLIENTS.items()):
        add(f"client{index:02}", f"{client}.call();", system, client)
    jdk = "java.net.http.HttpClient"
    add("jdk", f"{jdk}.newHttpClient();", "HTTP", jdk)
    for index, client in enumerate(NOT_CLIENTS):
        add(f"other{index}", f"{client}.call();")
    # Two calls make one link, with the line of the first one.
    cache = SPRING + "data.redis.core.RedisTemplate"
    links.append(f"connects twice Redis {len(lines) + 2} {cache}")
    lines.append(f"  void twice() {{\n    {cache}.call();\n    {cache}.call();\n  }}")
    return "\n".join([*lines, "}"]), links


def library_sources() -> dict[str, str]:
    retention = "java.lang.annotation.Retention(java.lang.annotation.RetentionPolicy.RUNTIME)"
    # Fully qualified name: kind of type, type parameters and body.
    types = {name: (f"@{retention} public @interface", "", body) for name, body in ANNOTATIONS.items()}
    for name in (*CLIENTS, *NOT_CLIENTS):
        types[name] = ("public class", "", "public static void call() {}")
    types[WEB + "RequestMethod"] = ("public enum", "", "HEAD")
    types[SPRING + "data.repository.CrudRepository"] = ("public interface", "<T, I>", "")
    types[SPRING + "context.ApplicationEventPublisher"] = (
        "public interface", "", "void publishEvent(Object event);"
    )
    sources = {}
    for name, (kind, parameters, body) in types.items():
        package, simple = name.rsplit(".", 1)
        sources[name] = f"package {package};\n{kind} {simple}{parameters} {{ {body} }}"
    return sources


# Reads the graph back through jQAssistant, one line for each thing a rule creates.
FACTS_QUERIES = (
    "MATCH (t:Type)-[:DECLARES]->(m:Route) RETURN 'route ' + m.httpMethod + ' ' + t.name + '.' + m.name + ' ' + m.path AS Fact",
    "MATCH (t:Type)-[:DECLARES]->(m:ScheduledTask) RETURN 'task ' + t.name + '.' + m.name AS Fact",
    "MATCH (t:Table) RETURN 'table ' + t.name + ' ' + t.table AS Fact",
    "MATCH (r:Type)-[:STORES_IN]->(t:Table) RETURN 'stores ' + r.name + ' ' + t.name AS Fact",
    "MATCH (a:Type)-[:DECLARES]->(m:Method)-[:CONTINUES_IN]->(b:Method)<-[:DECLARES]-(t:Type) "
    "RETURN 'continues ' + a.name + '.' + m.name + ' ' + t.name + '.' + b.name AS Fact",
    "MATCH (a:Type)-[:DECLARES]->(m:Method)-[n:NOTIFIES]->(l:Method) "
    "RETURN 'notifies ' + a.name + '.' + m.name + ' ' + l.name + ' ' + n.event + ' ' + n.status AS Fact",
    "MATCH (m:Method)-[c:CONNECTS_TO]->(s:ExternalSystem) "
    "RETURN 'connects ' + m.name + ' ' + s.name + ' ' + toString(c.lineNumber) + ' ' + c.client AS Fact",
    "MATCH (:Type {name: 'Caller'})-[:DECLARES]->(:Method)-[:VIRTUAL_INVOKES]->(m:Method)<-[:DECLARES]-(t:Type) "
    "RETURN 'virtual ' + t.name + '.' + m.name AS Fact",
    # The two traits of bytecode that the rules depend on.
    "MATCH (r:Type {name: 'OrderRepository'})-[:IMPLEMENTS_GENERIC]->() RETURN 'implements ' + r.name AS Fact",
    "MATCH (m:Method) WHERE m.signature CONTAINS ' publishEvent(' "
    "RETURN 'publish name ' + coalesce(m.name, 'missing') AS Fact",
)


@unittest.skipUnless(
    JQASSISTANT and shutil.which("javac"), "needs jQAssistant and javac"
)
class GraphRulesTests(unittest.TestCase):
    """Run the real jQAssistant on a compiled example, one time for all rules."""

    maxDiff = None
    # A first run downloads plugins; a hung jQAssistant must not hang the suite.
    timeout = 600

    def run_command(self, *command: str, cwd: Path) -> None:
        result = subprocess.run(
            command, cwd=cwd, capture_output=True, text=True, timeout=self.timeout
        )
        self.assertEqual(result.returncode, 0, result.stdout[-4000:] + result.stderr[-4000:])

    def compile(self, sources: dict[str, str], output: Path, classpath: str) -> None:
        source_dir = output.parent / f"{output.name}-src"
        files = []
        for name, source in sources.items():
            file = source_dir / f"{name.replace('.', '/')}.java"
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(source, encoding="utf-8")
            files.append(str(file))
        self.run_command(
            "javac", "--release", "17", "-d", str(output), "-cp", classpath, *files,
            cwd=source_dir,
        )

    def test_every_rule_creates_what_it_describes(self):
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        base = Path(temp_dir.name).resolve()
        root, graph, library = base / "project", base / "graph", base / "library"
        domain, app = root / "domain/target/classes", root / "app/target/classes"
        clients, client_links = client_sources()
        self.compile(library_sources(), library, str(library))
        self.compile(
            {f"com.shop.domain.{n}": f"package com.shop.domain;\n{s}" for n, s in DOMAIN_SOURCES.items()},
            domain, str(library),
        )
        self.compile(
            {
                **{f"com.shop.app.{n}": f"package com.shop.app;\n{s}" for n, s in APP_SOURCES.items()},
                "com.shop.app.Clients": clients,
            },
            app, os.pathsep.join([str(library), str(domain)]),
        )

        self.run_command(
            sys.executable, str(SCRIPTS_DIR / "build_graph.py"), "--root", str(root),
            "--graph", str(graph), "--jqassistant", JQASSISTANT,
            "--output", str(base / "map"), cwd=base,
        )
        # Every concept of graph.xml applies and returns this many rows or elements.
        report = ET.parse(graph / "jqassistant/report/jqassistant-report.xml")
        results = {}
        for concept in report.findall(".//{*}concept"):
            name = concept.get("id")
            if not name.startswith("graph:"):
                continue
            rows = concept.findall(".//{*}row")
            values = [row[0].findtext("{*}value") for row in rows]
            # A CSV concept returns one row per line; the others return one count.
            csv_reports = (*MODULE.REPORTS, *MODULE.CLASS_REPORTS)
            results[name.removeprefix("graph:")] = (
                len(values) if name.removeprefix("graph:") in csv_reports else int(values[0])
            )
        self.assertEqual(
            results,
            {
                "Route": 8,
                "ScheduledTask": 2,
                "Table": 5,
                "Repository": 3,
                "Continuation": 3,
                "Event": 2,
                "ExternalSystem": len(client_links),
                "Modules": 2,
                "ModuleDependencies": 1,
                "ModuleSystems": 11,
                "Types": 26,
                "Members": 72,
                "TypeLinks": 24,
            },
        )

        types, members, links = (
            MODULE.read_report(graph, name) for name in MODULE.CLASS_REPORTS
        )
        kinds = {row["Type"]: (row["Kind"], row["Abstract"]) for row in types}
        self.assertEqual(kinds["com.shop.app.Service"], ("interface", "false"))
        self.assertEqual(kinds["com.shop.app.ServiceImpl"], ("class", "false"))
        self.assertIn(
            ("com.shop.app.ServiceImpl", "method", "place"),
            {(row["Type"], row["Kind"], row["Name"]) for row in members},
        )
        self.assertFalse([row for row in members if row["Name"].startswith("lambda$")])
        self.assertIn(
            "com.shop.domain.Order[] archived", {row["Signature"] for row in members}
        )
        rows = {
            (row["Source"].rsplit(".", 1)[1], row["Kind"], row["Name"],
             row["Target"].rsplit(".", 1)[1], row["Container"])
            for row in links
        }
        for row in (
            ("ServiceImpl", "implements", "", "Service", ""),
            ("Listeners", "field", "orders", "OrderRepository", ""),
            # An array links to its element; only the signature says it is one,
            # and an interface "implements" the one that it extends.
            ("Listeners", "field", "archived", "Order", ""),
            ("Service", "implements", "", "Base", ""),
            ("Note", "argument", "history", "Order", "java.util.List"),
        ):
            self.assertIn(row, rows)
        self.assertFalse([row for row in rows if row[2] == "previous"])

        def read(report_name: str) -> list[tuple[str, ...]]:
            return [
                tuple(
                    MODULE.module_name(Path(value), root, 0) if key in ("Artifact", "Source", "Target") else value
                    for key, value in row.items()
                )
                for row in MODULE.read_report(graph, report_name)
            ]

        self.assertEqual(read("Modules"), [("app", "11", "8", "0", "2"), ("domain", "10", "0", "5", "0")])
        self.assertEqual(
            read("ModuleDependencies"),
            [("app", "domain", "5", "com.shop.app.Factory -> com.shop.domain.OrderCreated")],
        )
        self.assertEqual(
            read("ModuleSystems"),
            [
                ("app", system, str(count), f"com.shop.app.Clients:{line}")
                for system, count, line in (
                    ("Firebase", 2, 18), ("HTTP", 5, 3), ("Kafka", 2, 13), ("Keycloak", 1, 10),
                    ("RabbitMQ", 1, 15), ("Redis", 2, 16), ("S3", 1, 8), ("SMTP", 2, 11),
                    ("SQL", 1, 17), ("Vault", 1, 9), ("gRPC", 1, 7),
                )
            ],
        )

        # The reports only count, so ask the graph what each rule created.
        query = " UNION ALL ".join(FACTS_QUERIES)
        (base / "facts-rules").mkdir()
        (base / "facts-rules/facts.xml").write_text(
            '<jqassistant-rules xmlns="http://schema.jqassistant.org/rule/v2.7">'
            '<concept id="test:Facts"><description>Facts.</description>'
            f'<cypher><![CDATA[{query}]]></cypher><report type="csv"/></concept>'
            "</jqassistant-rules>",
            encoding="utf-8",
        )
        analyze = {
            "rule": {"directory": (base / "facts-rules").as_posix()},
            "concepts": ["test:Facts"],
        }
        (graph / "facts.yml").write_text(
            json.dumps({"jqassistant": {"analyze": analyze}}), encoding="utf-8"
        )
        self.run_command(
            JQASSISTANT, "analyze", "-configurationLocations", "facts.yml", cwd=graph
        )
        with (graph / MODULE.REPORT_DIR / "test_Facts.csv").open(encoding="utf-8", newline="") as file:
            facts = [row["Fact"] for row in csv.DictReader(file)]
        event = "com.shop.domain.OrderCreated inferred"
        self.assertCountEqual(
            facts,
            [
                "route GET OrderController.get /orders/{id}",
                "route POST OrderController.create /orders",
                "route PUT OrderController.replace /orders/{id}",
                "route DELETE OrderController.delete /orders/{id}",
                "route PATCH OrderController.patch /orders/{id}",
                "route HEAD OrderController.head /orders/head",
                "route ANY OrderController.any /orders/any",
                "route GET Health.ping ",
                "task Jobs.nightly",
                "task Jobs.hourly",
                "table Order orders",
                "table Customer customers",
                "table Note Note",
                "table Draft drafts",
                "table Cache Cache",
                "stores OrderRepository Order",
                "stores DraftDao Draft",
                "stores CacheDao Cache",
                "continues OrderController.create OrderController$1.invoke",
                "continues Jobs.nightly Jobs$Suspend.invokeSuspend",
                "continues Jobs.hourly Jobs$Flow.emit",
                f"notifies OrderController$1.invoke on {event}",
                f"notifies OrderController$1.invoke after {event}",
                *client_links,
                "virtual ServiceImpl.place",
                "implements OrderRepository",
                "publish name missing",
            ],
        )

if __name__ == "__main__":
    unittest.main()
