import copy
import json
import re
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import generate_compose_diagram as COMPOSE  # noqa: E402
import generate_project_structure as STRUCTURE  # noqa: E402


def port(target: int, published: str, protocol: str = "tcp") -> dict:
    return {
        "mode": "ingress",
        "target": target,
        "published": published,
        "protocol": protocol,
    }


MODEL = {
    "name": "store",
    "services": {
        "web": {
            "image": "nginx:1.27",
            "ports": [port(80, "8080")],
            "networks": {"front": None},
        },
        "api": {
            "build": {"context": "/hidden/path"},
            "deploy": {"replicas": 3},
            "environment": {
                "DATABASE_URL": "postgres://app:hidden-pass@db:5432/store",
                "CACHE_HOST": "cache",
            },
            "depends_on": {"db": {"condition": "service_started"}},
            "profiles": ["full"],
            "networks": {"front": None, "back": None},
        },
        "db": {
            "image": "registry.example.com:5000/acme/postgres:16@sha256:abc",
            "environment": ["POSTGRES_PASSWORD=hidden-pass", "EMPTY"],
            "networks": {"back": None},
        },
        "cache": {"image": "redis:7", "networks": {"back": None}},
    },
    "networks": {"front": {}, "back": {"internal": True}},
}

NODE = re.compile(r'^ +(s\d+)\["([^"]*)"\]$', re.M)
ARROW = re.compile(r'^ +(s\d+) -\.->\|"([^"]*)"\| (s\d+)$', re.M)


def nodes(text: str) -> dict[str, list[str]]:
    """Return the label lines of each service."""
    labels = (label.split("<br/>") for _, label in NODE.findall(text))
    return {lines[0].split(" (")[0]: lines for lines in labels}


def arrows(text: str) -> list[tuple[str, str, str]]:
    names = {
        node: label.split("<br/>")[0].split(" (")[0]
        for node, label in NODE.findall(text)
    }
    return sorted(
        (names[source], names[target], label)
        for source, label, target in ARROW.findall(text)
    )


class ComposeTestCase(unittest.TestCase):
    def setUp(self) -> None:
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        self.root = Path(temp_dir.name)
        self.data = copy.deepcopy(MODEL)

    def run_cli(self, *args: str, content: str = "") -> subprocess.CompletedProcess:
        path = self.root / "compose.json"
        path.write_text(content or json.dumps(self.data), encoding="utf-8")
        return subprocess.run(
            [
                sys.executable,
                str(SCRIPTS_DIR / "generate_compose_diagram.py"),
                "--input",
                str(path),
                *args,
            ],
            cwd=self.root,
            capture_output=True,
            text=True,
            timeout=60,
        )

    def outputs(self, *args: str) -> tuple[str, str]:
        result = self.run_cli(*args)
        self.assertEqual(result.returncode, 0, result.stderr)
        return tuple(
            (self.root / f"compose.{name}").read_text(encoding="utf-8")
            if name == "md"
            else (self.root / "compose.mmd").read_text(encoding="utf-8")
            for name in ("mmd", "md")
        )

    def diagram(self) -> str:
        return self.outputs()[0]

    def environment(self, **variables: str) -> None:
        self.data["services"]["api"]["environment"] = variables

    def assert_fails(self, result, code: int, message: str) -> None:
        self.assertEqual(result.returncode, code, result.stderr)
        self.assertIn(message, result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertNotIn("hidden", result.stderr)
        self.assertFalse((self.root / "compose.md").is_file())


class RuleTests(ComposeTestCase):
    def test_environment_values_never_reach_the_output(self) -> None:
        for output in self.outputs():
            self.assertNotIn("hidden", output)
            self.assertNotIn("postgres://", output)

    def test_secret_equal_to_a_service_name_is_not_a_connection(self) -> None:
        self.environment(
            DB_PASSWORD="//db:5432",
            API_KEY="cache:6379",
            AUTH_TOKEN="@db",
            DB_USER="//web",
            A_PASS="//web",
            A_PWD="//web",
            A_SECRET="//web",
            A_USERNAME="//web",
            URL="amqp://cache:hidden@elsewhere/",
        )

        self.assertEqual(arrows(self.diagram()), [])

    def test_variable_segment_filter_keeps_names_that_only_contain_key(self) -> None:
        self.environment(KEYSTORE_URL="http://web:80/keys")

        self.assertEqual(
            arrows(self.diagram()), [("api", "web", "port 80 (inferred)")]
        )

    def test_bare_host_variable_is_an_inferred_connection(self) -> None:
        self.environment(CACHE_HOST="cache", MODE="db")

        self.assertEqual(arrows(self.diagram()), [("api", "cache", "(inferred)")])

    def test_url_and_host_port_are_inferred_connections(self) -> None:
        self.environment(
            A="postgres://u:p@db:5432/x",
            B="cache:6379",
            C="http://web",
            D="http://web.example.com:80",
            E="mydb:1",
        )

        text, markdown = self.outputs()

        self.assertEqual(
            arrows(text),
            [
                ("api", "cache", "port 6379 (inferred)"),
                ("api", "db", "port 5432 (inferred)"),
                ("api", "web", "(inferred)"),
            ],
        )
        self.assertIn("services.api.environment.B", markdown)

    def test_depends_on_is_never_an_arrow(self) -> None:
        self.environment()

        text, markdown = self.outputs()

        self.assertEqual(arrows(text), [])
        self.assertNotIn("-->", text)
        self.assertIn("| api | db | full |", markdown)

    def test_registry_host_namespace_and_digest_are_dropped(self) -> None:
        self.data["services"]["web"]["image"] = "${REG:-r.example.com/acme}/web:${TAG:-1}"
        self.data["services"]["cache"]["image"] = "${IMAGE:-r.example.com/acme/redis}"

        labels = nodes(self.diagram())

        self.assertEqual(labels["db"][1], "postgres:16")
        self.assertEqual(labels["web"][1], "web:$#123;TAG:-1#125;")
        self.assertEqual(labels["cache"][1], "$#123;IMAGE#125;")

    def test_credentials_of_an_image_without_a_scheme_are_not_drawn(self) -> None:
        for image, drawn in (
            ("u:hidden@reg.example/x:1", "x:1"),
            ("x@sha256:abc", "x"),
            ("reg.example:5000/acme/x:1", "x:1"),
            ("${VAR:-a/b:1}", "$#123;VAR#125;"),
        ):
            with self.subTest(image=image):
                self.data["services"]["web"]["image"] = image

                text = self.diagram()

                self.assertNotIn("hidden", text)
                self.assertEqual(nodes(text)["web"][1], drawn)

    def test_service_in_two_networks_is_drawn_once(self) -> None:
        text = self.diagram()

        self.assertEqual(len(NODE.findall(text)), 4)
        self.assertEqual(text.count("subgraph "), 3)
        self.assertIn('["Network: back (internal), front"]', text)

    def test_internal_network_is_named(self) -> None:
        text = self.diagram()

        self.assertIn('["Network: back (internal)"]', text)
        self.assertIn('["Network: front"]', text)

    def test_network_mode_replaces_the_networks(self) -> None:
        self.data["services"]["web"] = {"image": "nginx", "network_mode": "host"}

        self.assertIn('["network_mode: host"]', self.diagram())

    def test_published_ports_are_in_the_node(self) -> None:
        self.data["services"]["web"]["ports"] = [
            port(80, "8080"),
            {"target": 53, "protocol": "udp"},
        ]

        self.assertEqual(
            nodes(self.diagram())["web"][2:],
            ["published TCP 8080 to 80", "published UDP a random port to 53"],
        )

    def test_double_dollar_is_not_read_as_math(self) -> None:
        self.data["services"]["cache"]["image"] = "redis:$$x$$"

        self.assertEqual(
            nodes(self.diagram())["cache"][1], "redis:$#8203;$x$#8203;$"
        )

    def test_short_port_form_is_read_without_variable_defaults(self) -> None:
        self.data["services"]["web"]["ports"] = [
            "3000",
            "${API_PORT:-8080}:80",
            "127.0.0.1::53/udp",
            "[::1]:9000-9001:9000-9001",
            "${IP:-10.0.0.1}:${P-1}:${T:-${U:-2}}/tcp",
            "0.0.0.0:81:81",
        ]

        self.assertEqual(
            nodes(self.diagram())["web"][2:],
            [
                "published TCP a random port to 3000",
                "published TCP $#123;API_PORT#125; to 80",
                "published UDP 127.0.0.1:a random port to 53",
                "published TCP #91;::1#93;:9000-9001 to 9000-9001",
                "published TCP $#123;IP#125;:$#123;P#125; to $#123;T#125;",
                "published TCP 81 to 81",
            ],
        )

    def test_host_address_of_a_port_is_kept_unless_public(self) -> None:
        self.data["services"]["web"]["ports"] = [
            port(80, "8080") | {"host_ip": "127.0.0.1"},
            port(81, "8081") | {"host_ip": "8.8.8.8"},
        ]

        self.assertEqual(
            nodes(self.diagram())["web"][2:],
            [
                "published TCP 127.0.0.1:8080 to 80",
                "published TCP a public address:8081 to 81",
            ],
        )

    def test_variable_default_names_the_target_service(self) -> None:
        self.environment(
            DB_HOST="${H:-db}",
            CACHE="${H-cache}:6379",
            URL="http://u@${H:-web}:${P:-80}/x",
        )

        self.assertEqual(
            arrows(self.diagram()),
            [
                ("api", "cache", "port 6379 (inferred)"),
                ("api", "db", "(inferred)"),
                ("api", "web", "(inferred)"),
            ],
        )

    def test_scale_counts_without_replicas(self) -> None:
        self.data["services"]["web"]["scale"] = 4

        self.assertEqual(nodes(self.diagram())["web"][0], "web (x4)")

    def test_credentials_of_an_image_with_a_scheme_are_not_drawn(self) -> None:
        self.data["services"]["web"]["image"] = "https://u:hidden@reg.example.com/x"
        self.data["services"]["cache"]["image"] = "https://u:hidden@redis"

        text = self.diagram()

        self.assertNotIn("hidden", text)
        self.assertEqual(nodes(text)["cache"][1], "redis")

    def test_only_a_whole_host_name_is_a_connection(self) -> None:
        self.environment(
            A="db.example:1",
            B="my-db:1",
            C="x_db:1",
            DB_HOST="the db server",
            SELF="api:80",
        )

        self.assertEqual(arrows(self.diagram()), [])

    def test_special_characters_are_escaped_everywhere(self) -> None:
        self.data = {
            "name": "<p>",
            "services": {
                "a": {"image": "x", "networks": ['n"]']},
                "b": {"environment": {"U": "a:1"}},
            },
        }

        text = self.diagram()

        self.assertIn('title: "Compose services: ‹p› (declared)"', text)
        self.assertIn('["Network: n#34;#93;"]', text)
        self.assertIn('|"port 1 (inferred)"|', text)

    def test_default_of_replicas_is_not_drawn(self) -> None:
        self.data["services"]["web"]["deploy"] = {"replicas": "${R:-2}"}
        self.data["services"]["cache"]["scale"] = "${S:-3}"

        labels = nodes(self.diagram())

        self.assertEqual(labels["web"][0], "web (x$#123;R#125;)")
        self.assertEqual(labels["cache"][0], "cache (x$#123;S#125;)")

    def test_nested_default_of_an_image_keeps_only_the_outer_variable(self) -> None:
        for image, drawn in (
            ("${A:-u:pw@${H}}", "${A}"),
            ("${A:-${B:-u:pw@${H}}}", "${A}"),
            ("${A-u:pw@${H}}", "${A}"),
            ("reg/${A:-u:pw@${H}}:1", "${A}"),
            ("u:pw@${H:-x}/redis", "redis"),
            ("${A:-u:pw@${H}", "${A}"),
            ("${A:-u:pw@host", "${A}"),
            ("${A:-x\nu:pw@host", "${A}"),
            ("${A:-{u:pw@host}}", "${A}"),
            ("${A:-" * 50_000 + "u:pw@h", "${A}"),
            ("${A:-" * 50_000 + "u:pw@h" + "}" * 50_000, "${A}"),
        ):
            with self.subTest(image=image[:40]):
                self.assertEqual(COMPOSE.image_name(image), drawn)

    def test_default_with_credentials_in_an_image_is_not_drawn(self) -> None:
        self.data["services"]["web"]["image"] = "${IMG:-u:hidden@redis}"

        text = self.diagram()

        self.assertNotIn("hidden", text)
        self.assertEqual(nodes(text)["web"][1], "$#123;IMG#125;")

    def test_replicas(self) -> None:
        labels = nodes(self.diagram())

        self.assertEqual(labels["api"], ["api (x3)", "built from source"])
        self.assertEqual(labels["db"][0], "db")

    def test_every_arrow_is_dashed_and_look_classic_is_set(self) -> None:
        text = self.diagram()

        self.assertIn("config:\n  look: classic\n---\nflowchart LR", text)
        self.assertEqual(len(arrows(text)), 2)
        self.assertNotIn("-->", text)

    def test_language_changes_the_fixed_texts(self) -> None:
        text, markdown = self.outputs("--lang", "es")

        self.assertIn(STRUCTURE.load_texts("es")["compose_legend"], markdown)
        self.assertNotIn("built from source", text)

    def test_language_without_a_placeholder_is_rejected(self) -> None:
        locales = json.loads(STRUCTURE.LOCALES_PATH.read_text(encoding="utf-8"))
        english = locales["languages"]["en"]
        path = self.root / "locales.json"
        for placeholder in ("{protocol}", "{published}", "{target}"):
            text = english["compose_published"].replace(placeholder, "")
            locales["languages"]["bb"] = {**english, "compose_published": text}
            path.write_text(json.dumps(locales), encoding="utf-8")

            with unittest.mock.patch.object(STRUCTURE, "LOCALES_PATH", path):
                with self.assertRaisesRegex(ValueError, "must contain"):
                    STRUCTURE.load_texts("bb")


class CliTests(ComposeTestCase):
    def test_yaml_input_names_the_compose_command(self) -> None:
        result = self.run_cli(content="services:\n  a:\n    image: hidden\n")

        self.assert_fails(result, 2, "docker compose config --format json")

    def test_port_that_is_not_a_port_is_rejected(self) -> None:
        for port_entry in ("hidden words", "80:", "1:2:hidden", ["80"]):
            with self.subTest(port=port_entry):
                self.data["services"]["web"]["ports"] = [port_entry]

                self.assert_fails(self.run_cli(), 2, "services.web.ports")

    def test_long_values_do_not_backtrack(self) -> None:
        for service, code in (
            ({"ports": ["$11" * 40 + "!"]}, 2),
            ({"ports": ["$a11" * 40 + "!"]}, 2),
            ({"ports": ["${" + "a" * 200_000]}, 2),
            ({"image": "${" + "a/" * 100_000}, 0),
            # Code 1: the label is longer than Mermaid draws.
            ({"image": "${" + "a" * 100_000}, 1),
        ):
            with self.subTest(service=str(service)[:30]):
                self.data = {"services": {"a": service}}

                result = self.run_cli()

                self.assertEqual(result.returncode, code, result.stderr[:500])

    def test_list_entries_that_are_not_names_are_rejected(self) -> None:
        for key, value in (
            ("networks", [1, "a"]),
            ("networks", [{}]),
            ("depends_on", [1]),
            ("profiles", [{"a": "hidden"}]),
            ("deploy", {"replicas": {"a": "hidden"}}),
        ):
            with self.subTest(key=key, value=value):
                self.data = {"services": {"a": {key: value}}}

                self.assert_fails(self.run_cli(), 2, f"services.a.{key}")

    def test_output_that_cannot_be_written_or_printed(self) -> None:
        (self.root / "compose.mmd").mkdir()
        self.assert_fails(self.run_cli(), 1, "Error while generating diagram")

        result = self.run_cli("--output", "o\udcff\x1b")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("\x1b", result.stdout)

    def test_control_characters_do_not_reach_stderr(self) -> None:
        result = self.run_cli("--input", str(self.root / "\x1b[31m.json"))

        self.assertEqual(result.returncode, 2)
        self.assertNotIn("\x1b", result.stderr)

    def test_shapes_that_compose_does_not_write_are_rejected(self) -> None:
        for content in (
            "[]",
            "{}",
            '{"services": {}}',
            '{"services": {"a": "hidden"}}',
            '{"services": {"a": {"environment": "hidden"}}}',
            '{"services": {"a": {"networks": 3}}}',
            '{"services": {"a": {"ports": {}}}}',
            '{"services": {"a": {"image": 3}}}',
            '{"services": {"a": {}}, "networks": []}',
        ):
            with self.subTest(content=content):
                self.assert_fails(self.run_cli(content=content), 2, "Error:")

    def test_edge_and_text_limits(self) -> None:
        many = {f"s{i}": {"image": "x"} for i in range(30)}
        for name in many:
            many[name]["environment"] = {
                f"U{i}": f"{other}:1" for i, other in enumerate(many) if other != name
            }
        long = {f"{'long_name_' * 20}{i}": {"image": "x"} for i in range(300)}
        for services, message in ((many, "500 arrows"), (long, "50000 characters")):
            with self.subTest(message=message):
                self.data = {"services": services}

                self.assert_fails(self.run_cli(), 1, message)

    def test_output_that_is_a_link(self) -> None:
        (self.root / "compose.mmd").symlink_to(self.root / "elsewhere")

        self.assert_fails(self.run_cli(), 1, "symbolic link")
        self.assertFalse((self.root / "elsewhere").exists())

    def test_unreadable_input_and_unknown_language(self) -> None:
        self.assert_fails(self.run_cli("--lang", "zz"), 2, "unknown language")
        result = self.run_cli("--input", str(self.root / "missing.json"))
        self.assert_fails(result, 2, "cannot read")


if __name__ == "__main__":
    unittest.main()
