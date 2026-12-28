import contextlib
import hashlib
import itertools
import json
import re
import sqlite3
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import generate_erd as MODULE  # noqa: E402
import generate_project_structure as STRUCTURE  # noqa: E402

STORE = """
CREATE TABLE customer (id INTEGER PRIMARY KEY, email TEXT NOT NULL UNIQUE);
CREATE TABLE product (id INTEGER PRIMARY KEY, name TEXT NOT NULL);
CREATE TABLE category (id INTEGER PRIMARY KEY);
CREATE TABLE orders (
  id INTEGER PRIMARY KEY,
  customer_id INTEGER NOT NULL REFERENCES customer(id),
  total NUMERIC CHECK (total >= 0)
);
CREATE TABLE product_category (
  product_id INTEGER NOT NULL REFERENCES product(id),
  category_id INTEGER NOT NULL REFERENCES category(id),
  PRIMARY KEY (product_id, category_id)
);
"""

ALIAS = re.compile(r'^    (t\d+)\["([^"]*)"\]', re.M)
RELATION = re.compile(r'^    (t\d+) (\S\S(?:--|\.\.)\S\S) (t\d+) : "([^"]*)"$', re.M)


def relations(text: str) -> list[tuple[str, str, str, str]]:
    names = dict(ALIAS.findall(text))
    return sorted(
        (names[parent], shape, names[child], label)
        for parent, shape, child, label in RELATION.findall(text)
    )


def entity(text: str, name: str) -> list[str]:
    """Return the attribute lines of one entity."""
    block = re.search(
        rf'^    t\d+\["{re.escape(name)}"\] \{{\n(.*?)^    \}}', text, re.M | re.S
    )
    return [line.strip() for line in block[1].splitlines()] if block else []


class ErdTestCase(unittest.TestCase):
    def setUp(self) -> None:
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        self.root = Path(temp_dir.name)

    def write(self, name: str, content: str) -> Path:
        path = self.root / name
        path.write_text(content, encoding="utf-8")
        return path

    def database(self, sql: str, name: str = "store.db") -> Path:
        path = self.root / name
        with contextlib.closing(sqlite3.connect(path)) as connection:
            connection.executescript(sql)
        return path

    def run_cli(self, inputs: list, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [
                sys.executable,
                str(SCRIPTS_DIR / "generate_erd.py"),
                "--input",
                *map(str, inputs),
                *args,
            ],
            cwd=self.root,
            capture_output=True,
            text=True,
            timeout=60,
        )

    def markdown(self, sql: str, *args: str) -> str:
        result = self.run_cli([self.write("schema.sql", sql)], *args)
        self.assertEqual(result.returncode, 0, result.stderr)
        return (self.root / "erd.md").read_text(encoding="utf-8")

    def assert_fails(self, result, code: int, message: str) -> None:
        self.assertEqual(result.returncode, code, result.stderr)
        self.assertIn(message, result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertFalse((self.root / "erd.md").is_file())


class SqliteTests(ErdTestCase):
    def test_foreign_key_cardinality_follows_nullability_and_uniqueness(self) -> None:
        text = self.markdown(
            """
            CREATE TABLE p (id INTEGER PRIMARY KEY);
            CREATE TABLE a (x INTEGER NOT NULL REFERENCES p);
            CREATE TABLE b (x INTEGER REFERENCES p);
            CREATE TABLE c (x INTEGER NOT NULL UNIQUE REFERENCES p);
            CREATE TABLE d (x INTEGER UNIQUE REFERENCES p);
            """
        )

        self.assertEqual(
            relations(text),
            [
                ("p", "|o..o{", "b", "x"),
                ("p", "|o..o|", "d", "x"),
                ("p", "||..o{", "a", "x"),
                ("p", "||..o|", "c", "x"),
            ],
        )

    def test_partial_unique_index_is_not_one_to_one(self) -> None:
        text = self.markdown(
            """
            CREATE TABLE p (id INTEGER PRIMARY KEY);
            CREATE TABLE a (x INTEGER NOT NULL REFERENCES p, live INTEGER);
            CREATE UNIQUE INDEX a_x ON a (x) WHERE live = 1;
            """
        )

        self.assertEqual(relations(text), [("p", "||..o{", "a", "x")])
        self.assertEqual(entity(text, "a"), ['INTEGER x FK "NOT NULL"'])

    def test_expression_unique_index_is_ignored(self) -> None:
        text = self.markdown(
            """
            CREATE TABLE p (id INTEGER PRIMARY KEY);
            CREATE TABLE a (x INTEGER NOT NULL REFERENCES p);
            CREATE UNIQUE INDEX a_x ON a (abs(x));
            """
        )

        self.assertEqual(relations(text), [("p", "||..o{", "a", "x")])
        tables = MODULE.load_tables([self.root / "schema.sql"])
        self.assertEqual([table.uniques for table in tables], [(), ()])

    def test_composite_keys_keep_their_declared_order(self) -> None:
        sql = (
            "CREATE TABLE p (a, b, PRIMARY KEY (b, a));"
            "CREATE TABLE c (a, b, FOREIGN KEY (b, a) REFERENCES p);"
        )

        child, parent = MODULE.load_tables([self.write("schema.sql", sql)])

        self.assertEqual(parent.primary_key, ("b", "a"))
        self.assertEqual(child.foreign_keys[0].columns, ("b", "a"))

    def test_identifying_relationship_needs_every_column_in_the_primary_key(
        self,
    ) -> None:
        text = self.markdown(
            """
            CREATE TABLE p (a INTEGER, b INTEGER, PRIMARY KEY (a, b));
            CREATE TABLE half (a INTEGER NOT NULL, b INTEGER NOT NULL,
              PRIMARY KEY (a), FOREIGN KEY (a, b) REFERENCES p);
            CREATE TABLE whole (a INTEGER NOT NULL, b INTEGER NOT NULL,
              n INTEGER NOT NULL, PRIMARY KEY (a, b, n),
              FOREIGN KEY (a, b) REFERENCES p);
            """
        )

        self.assertEqual(
            relations(text),
            [("p", "||--o{", "whole", "a, b"), ("p", "||..o{", "half", "a, b")],
        )

    def test_join_table_has_two_identifying_relationships(self) -> None:
        text = self.markdown(STORE)

        self.assertIn(
            ("product", "||--o{", "product_category", "product_id"), relations(text)
        )
        self.assertIn(
            ("category", "||--o{", "product_category", "category_id"), relations(text)
        )
        self.assertIn("title: \"Physical data model: main (declared in schema.sql)\"", text)
        self.assertIn("FOREIGN KEY (customer\\_id)", text)

    def test_primary_key_that_is_the_foreign_key_is_one_to_one(self) -> None:
        text = self.markdown(
            """
            CREATE TABLE p (id INTEGER PRIMARY KEY);
            CREATE TABLE a (p_id INTEGER NOT NULL PRIMARY KEY REFERENCES p);
            """
        )

        self.assertEqual(relations(text), [("p", "||--o|", "a", "p_id")])

    def test_rowid_alias_is_never_null(self) -> None:
        text = self.markdown(
            """
            CREATE TABLE p (id INTEGER PRIMARY KEY);
            CREATE TABLE a (p_id INTEGER PRIMARY KEY REFERENCES p);
            CREATE TABLE d (p_id INTEGER PRIMARY KEY DESC REFERENCES p);
            """
        )

        self.assertEqual(
            relations(text),
            [("p", "|o--o|", "d", "p_id"), ("p", "||--o|", "a", "p_id")],
        )
        self.assertEqual(entity(text, "a"), ["INTEGER p_id PK, FK"])

    def test_nullable_non_integer_primary_key_is_not_assumed_mandatory(self) -> None:
        text = self.markdown(
            """
            CREATE TABLE p (code TEXT PRIMARY KEY);
            CREATE TABLE a (code TEXT PRIMARY KEY REFERENCES p);
            """
        )

        self.assertEqual(relations(text), [("p", "|o--o|", "a", "code")])
        self.assertEqual(entity(text, "a"), ["TEXT code PK, FK"])

    def test_self_reference_is_drawn_once(self) -> None:
        text = self.markdown(
            "CREATE TABLE c (id INTEGER PRIMARY KEY, parent INTEGER REFERENCES c);"
        )

        self.assertEqual(relations(text), [("c", "|o..o{", "c", "parent")])

    def test_composite_foreign_key_is_one_relationship(self) -> None:
        text = self.markdown(
            """
            CREATE TABLE p (a INTEGER, b INTEGER, PRIMARY KEY (a, b));
            CREATE TABLE c (x INTEGER NOT NULL, y INTEGER,
              FOREIGN KEY (x, y) REFERENCES p (a, b));
            """
        )

        self.assertEqual(relations(text), [("p", "|o..o{", "c", "x, y")])

    def test_reference_with_another_case_finds_the_table(self) -> None:
        text = self.markdown(
            """
            CREATE TABLE Customer (id INTEGER PRIMARY KEY);
            CREATE TABLE a (x INTEGER NOT NULL REFERENCES CUSTOMER);
            """
        )

        self.assertEqual(relations(text), [("Customer", "||..o{", "a", "x")])

    def test_reference_to_a_missing_table_is_warned(self) -> None:
        sql = "CREATE TABLE a (x INTEGER REFERENCES gone);"
        result = self.run_cli([self.write("schema.sql", sql)])

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("references a table that is not in the source", result.stderr)

    def test_later_script_changes_the_final_schema(self) -> None:
        first = self.write(
            "v1.sql",
            "CREATE TABLE p (id INTEGER PRIMARY KEY);"
            "CREATE TABLE a (n INTEGER CHECK (n > 0));"
            "INSERT INTO a VALUES (1);",
        )
        second = self.write(
            "v2.sql", "ALTER TABLE a ADD COLUMN p_id INTEGER REFERENCES p;"
        )

        result = self.run_cli([first, second])

        self.assertEqual(result.returncode, 0, result.stderr)
        text = (self.root / "erd.md").read_text(encoding="utf-8")
        self.assertEqual(relations(text), [("p", "|o..o{", "a", "p_id")])
        self.assertIn("v1.sql, v2.sql", text)

    def test_dropped_table_is_not_drawn(self) -> None:
        text = self.markdown(
            "CREATE TABLE kept (id INTEGER PRIMARY KEY);"
            "CREATE TABLE gone (id INTEGER PRIMARY KEY); DROP TABLE gone;"
        )

        self.assertIn('["kept"]', text)
        self.assertNotIn("gone", text)

    def test_scripts_cannot_attach_vacuum_into_or_set_unsafe_pragmas(self) -> None:
        target = self.root / "made"
        statements = (
            f"ATTACH DATABASE '{target}' AS other;",
            f"VACUUM INTO '{target}';",
            f"PRAGMA temp_store_directory = '{self.root}';",
            "PRAGMA writable_schema = 1;",
            "CREATE VIRTUAL TABLE t USING fts5(x);",
            "SELECT load_extension('made');",
        )
        for statement in statements:
            with self.subTest(statement=statement):
                script = self.write("schema.sql", f"CREATE TABLE a (x);{statement}")

                result = self.run_cli([script])

                self.assert_fails(result, 2, "SQLite rejected the script")
                self.assertEqual(list(self.root.iterdir()), [script])

    def test_database_is_opened_read_only(self) -> None:
        # A WAL database gets "-wal" and "-shm" files unless opened as unchanging.
        path = self.database("PRAGMA journal_mode = WAL;" + STORE)
        before = hashlib.sha256(path.read_bytes()).hexdigest()

        result = self.run_cli([path])

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), before)
        self.assertEqual(
            sorted(p.name for p in self.root.iterdir()),
            ["erd.md", "erd.mmd", "store.db"],
        )
        text = (self.root / "erd.md").read_text(encoding="utf-8")
        self.assertEqual(len(relations(text)), 3)

    def test_rows_and_default_values_never_reach_the_output(self) -> None:
        sql = """
            -- hidden-comment
            CREATE TABLE a (
              id INTEGER PRIMARY KEY,
              state TEXT DEFAULT 'hidden-default' CHECK (state <> 'hidden-check')
            );
            CREATE VIEW v AS SELECT 'hidden-view' AS x;
            INSERT INTO a VALUES (1, 'hidden-row');
        """
        for path in (self.write("schema.sql", sql), self.database(sql)):
            with self.subTest(path=path.name):
                result = self.run_cli([path], "--columns", "all")

                self.assertEqual(result.returncode, 0, result.stderr)
                for name in ("erd.md", "erd.mmd"):
                    output = (self.root / name).read_text(encoding="utf-8")
                    self.assertNotIn("hidden", output)


    def test_script_text_never_reaches_the_error(self) -> None:
        for statement in (
            "CREATE TABLE t (x); INSERT INTO t VALUES (1 'hidden-token');",
            "SELECT 'hidden-token",
            "SELECT json_extract('{}', 'hidden-token');",
        ):
            with self.subTest(statement=statement):
                result = self.run_cli([self.write("schema.sql", statement)])

                self.assert_fails(result, 2, "SQLite rejected the script")
                self.assertNotIn("hidden", result.stderr)

    def test_script_that_runs_or_grows_without_end_is_stopped(self) -> None:
        endless = "WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x FROM c)"
        for statement in (
            "CREATE TABLE t AS SELECT randomblob(100000000) AS x;",
            f"CREATE TABLE t AS {endless} SELECT randomblob(900000) FROM c;",
            f"CREATE TEMP TABLE t AS {endless} SELECT randomblob(900000) FROM c;",
        ):
            with self.subTest(statement=statement):
                result = self.run_cli([self.write("schema.sql", statement)])

                self.assert_fails(result, 2, "SQLite rejected the script")

    def test_script_that_exceeds_memory_or_time_is_stopped(self) -> None:
        rows = (
            "WITH RECURSIVE c(i) AS (SELECT 1 UNION ALL SELECT i+1 FROM c"
            " WHERE i<2000)"
        )
        cases = (
            (f"{rows} SELECT i, randomblob(499999) b FROM c ORDER BY b;", "MemoryError"),
            (f"SELECT {', '.join(['randomblob(999999)'] * 1900)};", "MemoryError"),
            (f"SELECT 'a' LIKE '{'a' * 101}';", "SQLITE_ERROR"),
        )
        for statement, error in cases:
            with self.subTest(error=error, statement=statement[:40]):
                path = self.write("schema.sql", statement)

                with self.assertRaisesRegex(MODULE.SchemaError, error):
                    MODULE.read_scripts([path])

        # The heap limit stays for the whole process.
        schema = self.write("ok.sql", "CREATE TABLE a (x);")
        self.assertEqual(len(MODULE.read_scripts([schema])), 1)
        self.assertEqual(len(MODULE.load_tables([self.database("CREATE TABLE a (x);")])), 1)

    def test_statement_after_the_deadline_is_denied(self) -> None:
        # Too short for the progress handler: only the authorizer can stop it.
        path = self.write("schema.sql", "CREATE TABLE a (x);")

        with unittest.mock.patch.object(MODULE, "MAX_SECONDS", -1):
            with self.assertRaises(MODULE.SchemaError) as raised:
                MODULE.read_scripts([path])

        self.assertEqual(
            str(raised.exception),
            f"{path}: the time limit of -1 seconds was exceeded",
        )

    def test_statement_interrupted_at_the_deadline_names_the_time_limit(self) -> None:
        path = self.write(
            "schema.sql",
            "WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x FROM c)"
            " SELECT count(*) FROM c;",
        )
        # Each look at the clock is one second later: no real wait.
        clock = itertools.count()

        with unittest.mock.patch.object(MODULE.time, "monotonic", lambda: next(clock)):
            with unittest.mock.patch.object(MODULE, "MAX_SECONDS", 100):
                with self.assertRaisesRegex(
                    MODULE.SchemaError, "schema.sql: the time limit of 100 seconds"
                ):
                    MODULE.read_scripts([path])

    def test_deadline_passed_while_the_schema_is_read_names_the_time_limit(
        self,
    ) -> None:
        path = self.write("schema.sql", "CREATE TABLE a (x);")
        now = [0.0]
        read_sqlite = MODULE.read_sqlite

        def read_late(connection):
            now[0] = MODULE.MAX_SECONDS + 1
            return read_sqlite(connection)

        with unittest.mock.patch.object(MODULE.time, "monotonic", lambda: now[0]):
            with unittest.mock.patch.object(MODULE, "read_sqlite", read_late):
                with self.assertRaisesRegex(
                    MODULE.SchemaError,
                    f"cannot read the schema: the time limit of {MODULE.MAX_SECONDS}",
                ):
                    MODULE.read_scripts([path])

    def test_memory_error_while_the_schema_is_read_is_reported(self) -> None:
        path = self.write("schema.sql", "CREATE TABLE a (x);")

        with unittest.mock.patch.object(
            MODULE, "read_sqlite", side_effect=MemoryError
        ):
            with self.assertRaisesRegex(
                MODULE.SchemaError, "cannot read the schema: MemoryError"
            ):
                MODULE.read_scripts([path])

    def test_memory_error_while_the_limits_are_set_is_reported(self) -> None:
        path = self.write("schema.sql", "CREATE TABLE a (x);")

        with unittest.mock.patch.object(MODULE, "limit", side_effect=MemoryError):
            with self.assertRaisesRegex(
                MODULE.SchemaError, "cannot read the schema: MemoryError"
            ):
                MODULE.read_scripts([path])

    def test_value_and_database_size_limits(self) -> None:
        for name, value, statement, error in (
            ("MAX_VALUE_BYTES", 1_000, "SELECT randomblob(2000);", "SQLITE_TOOBIG"),
            (
                "MAX_PAGES",
                3,
                "CREATE TABLE a AS SELECT zeroblob(100000) AS x;",
                "SQLITE_FULL",
            ),
        ):
            with self.subTest(limit=name):
                if name == "MAX_VALUE_BYTES" and not hasattr(
                    sqlite3.Connection, "setlimit"
                ):
                    self.skipTest("setlimit needs Python 3.11")
                path = self.write("schema.sql", statement)

                with unittest.mock.patch.object(MODULE, name, value):
                    with self.assertRaisesRegex(MODULE.SchemaError, error):
                        MODULE.read_scripts([path])

    def test_corrupt_database_names_the_file(self) -> None:
        path = self.database("CREATE TABLE marker (x);")
        path.write_bytes(
            path.read_bytes().replace(b"CREATE TABLE marker", b"CREATE TABL\xff marker")
        )

        self.assert_fails(self.run_cli([path]), 2, "store.db: UnicodeDecodeError")

    def test_script_encodings(self) -> None:
        path = self.root / "schema.sql"
        path.write_bytes(b"\xef\xbb\xbfCREATE TABLE a (x);")
        self.assertEqual(self.run_cli([path]).returncode, 0)
        (self.root / "erd.md").unlink()

        path.write_bytes(b"CREATE TABLE a (x); -- \xff")

        self.assert_fails(self.run_cli([path]), 2, "not UTF-8 text")


class DrawingTests(ErdTestCase):
    def test_control_characters_reach_neither_stderr_nor_markdown(self) -> None:
        name = "\x1b]0;x\x07"
        sql = (
            f'CREATE TABLE p ("{name}" INTEGER PRIMARY KEY);'
            f'CREATE TABLE "{name}t" ("{name}" REFERENCES p, "c{name}" REFERENCES gone);'
        )

        result = self.run_cli([self.write("schema.sql", sql)])

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("not in the source", result.stderr)
        output = result.stderr + (self.root / "erd.md").read_text(encoding="utf-8")
        self.assertNotIn("\x1b", output)
        missing = self.run_cli([self.root / f"{name}.sql"])
        self.assertEqual(missing.returncode, 2)
        self.assertNotIn("\x1b", missing.stderr)

    def test_title_keeps_angle_brackets_out_of_mermaid(self) -> None:
        result = self.run_cli([self.write("<b>.sql", STORE)])

        self.assertEqual(result.returncode, 0, result.stderr)
        text = (self.root / "erd.mmd").read_text(encoding="utf-8")
        self.assertIn("‹b›.sql", text)

    def test_type_with_spaces_and_untyped_column(self) -> None:
        text = self.markdown(
            "CREATE TABLE a (x double precision, y, z DECIMAL(10, 2), w \"9 $\");",
            "--columns",
            "all",
        )

        self.assertEqual(
            entity(text, "a"),
            ["double_precision x", "_ y", "DECIMAL(10,_2) z", "_9 w"],
        )

    def test_column_name_mermaid_rejects_keeps_real_name_in_comment(self) -> None:
        text = self.markdown(
            'CREATE TABLE a ("1col" INTEGER NOT NULL, "a b$" INTEGER);',
            "--columns",
            "all",
        )

        self.assertEqual(
            entity(text, "a"),
            ['INTEGER _1col "1col; NOT NULL"', 'INTEGER a_b_ "a b$"'],
        )

    def test_names_and_types_that_mermaid_reads_as_keys(self) -> None:
        text = self.markdown(
            "CREATE TABLE a (PK int, fk fk, pk_id int);", "--columns", "all"
        )

        self.assertEqual(
            entity(text, "a"), ['INT _PK "PK"', '_fk _fk "fk"', "INT pk_id"]
        )

    def test_underscores_and_stars_are_not_read_as_emphasis(self) -> None:
        text = self.markdown(
            'CREATE TABLE "_a_" (_id_ _t_, order_id int, "**b**" int);',
            "--columns",
            "all",
        )

        self.assertEqual(
            entity(text, "#95;a#95;"),
            [
                '_t _id "#95;id#95;"',
                "INT order_id",
                'INT __b "#42;#42;b#42;#42;"',
            ],
        )

    def test_generics_and_math_marks_are_escaped(self) -> None:
        text = self.markdown('CREATE TABLE "a~~s~~ $$x$$ $" (x);')

        self.assertIn('["a#126;#126;s#126;#126; $#8203;$x$#8203;$ $"]', text)

    def test_percent_signs_are_escaped(self) -> None:
        text = self.markdown('CREATE TABLE "a%%b" ("c%%" INTEGER);', "--columns", "all")

        self.assertIn('["a#37;#37;b"]', text)
        self.assertEqual(entity(text, "a#37;#37;b"), ['INTEGER c__ "c#37;#37;"'])

    def test_special_characters_do_not_break_any_format(self) -> None:
        name = 'a"]<i>{}|\\`#'
        quoted = name.replace('"', '""')
        sql = (
            f'CREATE TABLE "{quoted}" ("{quoted}" INTEGER PRIMARY KEY);'
            f'CREATE TABLE b (x INTEGER REFERENCES "{quoted}");'
        )

        text = self.markdown(sql)

        label = STRUCTURE.mermaid_label(name)
        self.assertIn(f'["{label}"]', text)
        self.assertEqual(relations(text), [(label, "|o..o{", "b", "x")])
        self.assertNotIn("<i>", text)
        self.assertEqual(
            (self.root / "erd.mmd").read_text(encoding="utf-8"),
            text.split("```mermaid\n")[1].split("```")[0],
        )

    def test_classic_look_keeps_dashed_lines_dashed(self) -> None:
        self.assertIn("config:\n  look: classic\n---\nerDiagram", self.markdown(STORE))

    def test_columns_keys_is_the_default(self) -> None:
        keys = self.markdown(STORE)
        self.assertEqual(
            entity(keys, "orders"),
            ["INTEGER id PK", 'INTEGER customer_id FK "NOT NULL"'],
        )
        self.assertEqual(
            entity(keys, "customer"), ["INTEGER id PK", 'TEXT email UK "NOT NULL"']
        )

        everything = self.markdown(STORE, "--columns", "all")
        self.assertIn("NUMERIC total", entity(everything, "orders"))

    def test_exclude_table_reports_what_it_left_out(self) -> None:
        text = self.markdown(STORE, "--exclude-table", "cat*", "--exclude-table", "x")

        self.assertIn("Tables left out: category", text)
        self.assertNotIn('["category"]', text)
        self.assertIn('["product_category"]', text)
        self.assertEqual(len(relations(text)), 2)

    def test_more_than_twelve_tables_is_warned(self) -> None:
        sql = "".join(f"CREATE TABLE t{index} (x);" for index in range(13))

        result = self.run_cli([self.write("schema.sql", sql)])

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("13 tables", result.stderr)

    def test_block_over_the_text_limit_is_an_error(self) -> None:
        sql = "".join(
            f"CREATE TABLE {'long_name_' * 10}{index} (id INTEGER PRIMARY KEY);"
            for index in range(400)
        )

        result = self.run_cli([self.write("schema.sql", sql)])

        self.assert_fails(result, 1, "main")
        self.assertIn("--exclude-table", result.stderr)

    def test_language_changes_the_fixed_texts(self) -> None:
        text = self.markdown(STORE, "--lang", "es")

        texts = STRUCTURE.load_texts("es")
        self.assertIn(texts["erd_legend"], text)
        self.assertIn(texts["erd_source_note"].replace("{source}", "schema.sql"), text)

    def test_language_without_a_placeholder_is_rejected(self) -> None:
        locales = json.loads(STRUCTURE.LOCALES_PATH.read_text(encoding="utf-8"))
        english = locales["languages"]["en"]
        for key in ("erd_title", "erd_omitted"):
            with self.subTest(key=key):
                locales["languages"]["bb"] = {**english, key: "nothing {name}"}
                path = self.write("locales.json", json.dumps(locales))
                with unittest.mock.patch.object(STRUCTURE, "LOCALES_PATH", path):
                    with self.assertRaisesRegex(ValueError, "must contain"):
                        STRUCTURE.load_texts("bb")


def dump(body: str, kind: str = "database") -> str:
    """Wrap statements in the header and the last lines that pg_dump writes."""
    return (
        f"--\n-- PostgreSQL {kind} dump\n--\n\n{body}"
        f"\n--\n-- PostgreSQL {kind} dump complete\n--\n"
    )


PG_STORE = r"""
CREATE TABLE sales.customer (
    id bigint NOT NULL,
    email character varying(255) NOT NULL
);

CREATE TABLE sales.orders (
    id bigint NOT NULL,
    customer_id bigint NOT NULL,
    product_id bigint,
    state sales.status DEFAULT 'hidden-new, hidden'::sales.status NOT NULL,
    note text DEFAULT 'hidden first
CREATE TABLE sales.hidden_in_default (
second NOT NULL'::text,
    size text GENERATED ALWAYS AS (
CASE
    WHEN (customer_id IS NOT NULL) THEN 'hidden-case'::text
    ELSE NULL::text
END) STORED,
    CONSTRAINT orders_check CHECK ((note <> 'hidden-check'::text))
);

CREATE TABLE catalog.product (
    id bigint NOT NULL,
    secret text
);

ALTER TABLE ONLY sales.customer
    ADD CONSTRAINT customer_pkey PRIMARY KEY (id);

ALTER TABLE ONLY sales.customer
    ADD CONSTRAINT customer_email_key UNIQUE (email);

ALTER TABLE ONLY sales.orders
    ADD CONSTRAINT orders_pkey PRIMARY KEY (id);

ALTER TABLE ONLY catalog.product
    ADD CONSTRAINT product_pkey PRIMARY KEY (id);

CREATE UNIQUE INDEX live_order ON sales.orders USING btree (customer_id) WHERE (note IS NULL);

ALTER TABLE ONLY sales.orders
    ADD CONSTRAINT orders_customer_fk FOREIGN KEY (customer_id) REFERENCES sales.customer(id);

ALTER TABLE ONLY sales.orders
    ADD CONSTRAINT orders_product_fk FOREIGN KEY (product_id) REFERENCES catalog.product(id) ON DELETE CASCADE;

COMMENT ON TABLE sales.orders IS 'hidden comment
CREATE TABLE sales.hidden_in_comment (
COPY sales.x FROM stdin;
';

CREATE FUNCTION sales.f() RETURNS void
    LANGUAGE plpgsql
    AS $_$
CREATE TABLE sales.hidden_in_function (
$_$;
"""


class PgDumpTests(ErdTestCase):
    def section(self, text: str, group: str) -> str:
        return text.split(f"Physical data model: {group} (")[2].split("```")[0]

    def test_one_diagram_per_schema_with_the_declared_constraints(self) -> None:
        text = self.markdown(dump(PG_STORE), "--columns", "all")

        sales = self.section(text, "sales")
        self.assertEqual(
            relations(sales),
            [
                ("catalog.product", "|o..o{", "orders", "product_id"),
                ("customer", "||..o{", "orders", "customer_id"),
            ],
        )
        self.assertEqual(
            entity(sales, "orders"),
            [
                'bigint id PK "NOT NULL"',
                'bigint customer_id FK "NOT NULL"',
                "bigint product_id FK",
                'sales.status state "NOT NULL"',
                "text note",
                "text size",
            ],
        )
        self.assertIn(
            'character_varying(255) email UK "NOT NULL"', entity(sales, "customer")
        )
        self.assertIn("orders\\_customer\\_fk", text)
        self.assertNotIn("hidden", text)
        self.assertNotIn("orders", self.section(text, "catalog"))

    def test_foreign_key_to_another_schema_repeats_the_entity_without_attributes(
        self,
    ) -> None:
        sales = self.section(self.markdown(dump(PG_STORE)), "sales")

        self.assertIn('["catalog.product"]\n', sales)
        self.assertEqual(entity(sales, "catalog.product"), [])

    def test_copy_data_is_skipped_even_when_it_looks_like_ddl(self) -> None:
        data = (
            "COPY sales.customer (id, email) FROM stdin;\n"
            "CREATE TABLE sales.fake (\n"
            "1\tit's open\n"
            "\\.\n\n"
        )

        text = self.markdown(dump(data + PG_STORE))

        self.assertNotIn("fake", text)
        self.assertIn('["orders"]', text)

    def test_role_and_data_lines_never_reach_the_output(self) -> None:
        body = (
            "CREATE ROLE hidden_role;\n"
            "ALTER ROLE hidden_role WITH PASSWORD 'hidden-hash';\n"
            "COPY sales.customer (id, email) FROM stdin;\n1\thidden-row\n\\.\n"
            "INSERT INTO sales.customer VALUES (1, 'hidden-insert');\n"
        )

        text = self.markdown(dump(PG_STORE + body), "--columns", "all")

        self.assertNotIn("hidden", text)

    def test_cluster_dump_groups_by_database_and_schema(self) -> None:
        table = "CREATE TABLE public.item (\n    id integer NOT NULL\n);\n"
        body = (
            f"\\connect shop\n{table}"
            f"\\connect -reuse-previous=on \"dbname='Old Shop'\"\n{table}"
            f'\\connect "Third"\n{table}'
        )

        text = self.markdown(dump(body, "database cluster"))

        for database in ("shop", "Old Shop", "Third"):
            self.assertIn(f"## Physical data model: {database}.public (", text)

    def test_partial_unique_index_is_not_one_to_one(self) -> None:
        partial = relations(self.section(self.markdown(dump(PG_STORE)), "sales"))
        whole = PG_STORE.replace(" WHERE (note IS NULL)", "")

        self.assertIn(("customer", "||..o{", "orders", "customer_id"), partial)
        self.assertIn(
            ("customer", "||..o|", "orders", "customer_id"),
            relations(self.section(self.markdown(dump(whole)), "sales")),
        )

    def test_period_of_a_temporal_foreign_key_is_not_a_column(self) -> None:
        body = """CREATE TABLE public.room (
    id integer NOT NULL,
    valid daterange NOT NULL
);
CREATE TABLE public.booking (
    room_id integer NOT NULL,
    valid daterange NOT NULL
);
ALTER TABLE ONLY public.booking
    ADD CONSTRAINT fk FOREIGN KEY (room_id, PERIOD valid) REFERENCES public.room(id, PERIOD valid);
"""

        text = self.markdown(dump(body))

        self.assertEqual(
            relations(text), [("room", "||..o{", "booking", "room_id, valid")]
        )
        self.assertEqual(
            entity(text, "booking"),
            ['integer room_id FK "NOT NULL"', 'daterange valid FK "NOT NULL"'],
        )
        self.assertEqual(MODULE.column_names('a, PERIOD b, "PERIOD"'), ("a", "b", "PERIOD"))

    def test_temporal_foreign_key_over_the_whole_key_is_not_one_to_one(self) -> None:
        body = """CREATE TABLE public.room (
    id integer NOT NULL,
    valid daterange NOT NULL
);
CREATE TABLE public.slot (
    room_id integer NOT NULL,
    valid daterange NOT NULL
);
ALTER TABLE ONLY public.slot
    ADD CONSTRAINT slot_pkey PRIMARY KEY (room_id, valid WITHOUT OVERLAPS);
ALTER TABLE ONLY public.slot
    ADD CONSTRAINT fk FOREIGN KEY (room_id, PERIOD valid) REFERENCES public.room(id, PERIOD valid);
"""

        text = self.markdown(dump(body))

        self.assertEqual(
            relations(text), [("room", "||--o{", "slot", "room_id, valid")]
        )

    def test_quoted_identifiers(self) -> None:
        body = (
            'CREATE TABLE "My Schema"."a.b" (\n    "Id, (x)" integer NOT NULL\n);\n'
            'ALTER TABLE ONLY "My Schema"."a.b"\n'
            '    ADD CONSTRAINT "A pkey" PRIMARY KEY ("Id, (x)");\n'
        )

        text = self.markdown(dump(body))

        self.assertIn("## Physical data model: My Schema (", text)
        self.assertEqual(entity(text, "a.b"), ['integer Id___x_ PK "Id, (x); NOT NULL"'])

    def test_default_with_commas_does_not_split_the_column(self) -> None:
        body = (
            "CREATE TABLE public.a (\n"
            "    n numeric(10,2) DEFAULT round(1.5, 2) CONSTRAINT n_set NOT NULL,\n"
            "    t timestamp(6) without time zone DEFAULT now()\n);\n"
        )

        text = self.markdown(dump(body), "--columns", "all")

        self.assertEqual(
            entity(text, "a"),
            ['numeric(10,2) n "NOT NULL"', "timestamp(6)_without_time_zone t"],
        )

    def test_case_expression_over_several_lines(self) -> None:
        body = (
            "CREATE TABLE public.a (\n"
            "    kind text DEFAULT \n"
            "CASE\n    WHEN true THEN 'p,q'::text\n    ELSE 'r'::text\nEND,\n"
            "    other text DEFAULT \n"
            "CASE\n    WHEN true THEN 'p'::text\nEND NOT NULL,\n"
            "    last integer DEFAULT \n"
            "CASE\n    WHEN true THEN 1\nEND\n);\n"
        )

        text = self.markdown(dump(body), "--columns", "all")

        self.assertEqual(
            entity(text, "a"),
            ["text kind", 'text other "NOT NULL"', "integer last"],
        )

    def test_is_not_null_in_an_expression_is_not_a_constraint(self) -> None:
        body = (
            "CREATE TABLE public.a (\n"
            "    x integer,\n"
            "    y boolean GENERATED ALWAYS AS ((x IS NOT NULL)) STORED,\n"
            "    z boolean DEFAULT (1 IS NOT NULL)\n);\n"
        )

        text = self.markdown(dump(body), "--columns", "all")

        self.assertNotIn("NOT NULL", text.split("```")[1])

    def test_inherited_columns_are_reported_as_not_drawn(self) -> None:
        body = (
            "CREATE TABLE public.base (\n    id integer\n);\n"
            "CREATE TABLE public.other (\n    z integer\n);\n"
            "CREATE TABLE public.derived (\n    extra integer\n)\n"
            "INHERITS (public.base, public.other);\n"
            "CREATE TABLE public.empty (\n)\nINHERITS (public.base);\n"
        )
        result = self.run_cli(
            [self.write("schema.sql", dump(body))], "--columns", "all"
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        text = (self.root / "erd.md").read_text(encoding="utf-8")
        for note in (
            "derived inherits from public.base, public.other",
            "empty inherits from public.base",
        ):
            self.assertIn(note, result.stderr)
        self.assertIn("public.derived (public.base, public.other)", text)
        self.assertEqual(entity(text, "derived"), ["integer extra"])

    def test_truncated_dump_is_an_error(self) -> None:
        whole = dump(PG_STORE)
        cluster = dump(dump(PG_STORE), "database cluster")
        for text in (
            whole[: whole.index("ALTER TABLE")],
            whole[: whole.index("    email")],
            # Cut after the dump of one database of a cluster.
            cluster[: cluster.rindex("--\n-- PostgreSQL database cluster dump complete")],
        ):
            with self.subTest(end=text[-40:]):
                result = self.run_cli([self.write("schema.sql", text)])

                self.assert_fails(result, 2, "truncated")

    def test_unique_index_with_storage_parameters(self) -> None:
        whole = PG_STORE.replace(
            " WHERE (note IS NULL)", " WITH (fillfactor='70')"
        )

        sales = self.section(self.markdown(dump(whole)), "sales")

        self.assertIn(("customer", "||..o|", "orders", "customer_id"), relations(sales))

    def test_column_list_that_is_not_names_is_an_error(self) -> None:
        table = "CREATE TABLE public.a (\n    x integer\n);\n"
        for columns in ("1", "x, ", '"a" ('):
            body = (
                f"{table}ALTER TABLE ONLY public.a\n"
                f"    ADD CONSTRAINT c PRIMARY KEY ({columns});\n"
            )
            with self.subTest(columns=columns):
                result = self.run_cli([self.write("schema.sql", dump(body))])

                if columns == '"a" (':  # not a constraint line at all
                    self.assertEqual(result.returncode, 0, result.stderr)
                else:
                    self.assert_fails(result, 2, "not a line written by pg_dump")

    def test_long_run_of_doubled_quotes_does_not_backtrack(self) -> None:
        name = '"a' + '""b' * 40 + '"'
        for statement in (
            f"ALTER TABLE ONLY public.a\n    ADD CONSTRAINT c PRIMARY KEY ({name};",
            f"CREATE UNIQUE INDEX u ON public.a USING btree ({name};",
            f"ALTER TABLE ONLY public.{name} x",
        ):
            with self.subTest(statement=statement[:20]):
                body = f"CREATE TABLE public.a (\n    x integer\n);\n{statement}\n"

                result = self.run_cli([self.write("schema.sql", dump(body))])

                self.assertIn(result.returncode, (0, 2), result.stderr)

    def test_quoted_type_keeps_its_text(self) -> None:
        body = (
            'CREATE TABLE public.a (\n    r public."Role",\n'
            '    t "a.b"."my type"[]\n);\n'
        )

        text = self.markdown(dump(body), "--columns", "all")

        self.assertEqual(entity(text, "a"), ["public.Role r", "a.b.my_type[] t"])

    def test_parenthesis_in_a_quoted_name(self) -> None:
        body = 'CREATE TABLE public.a (\n    "x (" integer,\n    y integer\n);\n'

        text = self.markdown(dump(body), "--columns", "all")

        self.assertEqual(len(entity(text, "a")), 2)

    def test_constraint_without_its_table_is_ignored(self) -> None:
        body = (
            "CREATE TABLE public.a (\n    x integer\n);\n"
            "ALTER TABLE ONLY public.a\nSELECT 1;\n"
            "    ADD CONSTRAINT c PRIMARY KEY (x);\n"
            "ALTER TABLE ONLY public.gone\n"
            "    ADD CONSTRAINT d PRIMARY KEY (x);\n"
        )

        text = self.markdown(dump(body), "--columns", "all")

        self.assertEqual(entity(text, "a"), ["integer x"])

    def test_dump_that_is_not_utf_8_is_read(self) -> None:
        path = self.write("schema.sql", "")
        data = "COPY public.a (x) FROM stdin;\nMARK\n\\.\n"
        path.write_bytes(
            dump(data + PG_STORE).encode().replace(b"MARK", b"\xff")
        )

        result = self.run_cli([path])

        self.assertEqual(result.returncode, 0, result.stderr)

    def test_custom_format_dump_names_the_pg_restore_command(self) -> None:
        path = self.root / "store.dump"
        path.write_bytes(b"PGDMP\x01\x0e\x00")

        result = self.run_cli([path])

        self.assert_fails(result, 2, "pg_restore --schema-only -f schema.sql")

    def test_hand_written_sql_is_not_taken_for_a_dump(self) -> None:
        sql = "CREATE TABLE public.a (\n    id integer\n);"

        result = self.run_cli([self.write("schema.sql", sql)])

        self.assert_fails(result, 2, "SQLite rejected the script")

    def test_unrecognized_line_is_an_error_that_does_not_echo_the_line(self) -> None:
        body = "CREATE TABLE public.a (\n  hidden-value\n);\n"
        for text, line in ((body, 6), ("SELECT 'hidden-value\n", 5)):
            with self.subTest(text=text):
                result = self.run_cli([self.write("schema.sql", dump(text))])

                self.assert_fails(
                    result, 2, f"schema.sql:{line}: not a line written by pg_dump"
                )
                self.assertNotIn("hidden", result.stderr)

    def test_dump_must_be_the_only_input(self) -> None:
        first = self.write("a.sql", dump(PG_STORE))

        result = self.run_cli([first, self.write("b.sql", STORE)])

        self.assert_fails(result, 2, "must be the only input")

    def test_mmd_needs_a_single_schema(self) -> None:
        path = self.write("schema.sql", dump(PG_STORE))

        self.assert_fails(self.run_cli([path], "--format", "mmd"), 2, "--schema")

        result = self.run_cli([path])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("mmd", result.stderr)
        self.assertFalse((self.root / "erd.mmd").exists())

        result = self.run_cli([path], "--schema", "sales", "--format", "mmd")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('["orders"]', (self.root / "erd.mmd").read_text("utf-8"))

    def test_unknown_schema_lists_the_schemas(self) -> None:
        result = self.run_cli(
            [self.write("schema.sql", dump(PG_STORE))], "--schema", "nope"
        )

        self.assert_fails(result, 2, "catalog, sales")


class CliTests(ErdTestCase):
    def test_unreadable_input(self) -> None:
        for path in (self.root / "missing.sql", self.root):
            with self.subTest(path=path):
                self.assert_fails(self.run_cli([path]), 2, f"cannot read {path}")

    def test_text_that_sqlite_rejects(self) -> None:
        result = self.run_cli([self.write("schema.sql", "not sql at all")])

        self.assert_fails(result, 2, "SQLite rejected the script")

    def test_no_tables(self) -> None:
        result = self.run_cli([self.write("schema.sql", "")])

        self.assert_fails(result, 2, "no tables found")

    def test_database_must_be_the_only_input(self) -> None:
        result = self.run_cli([self.database(STORE), self.write("a.sql", STORE)])

        self.assert_fails(result, 2, "must be the only input")

    def test_output_that_is_a_link(self) -> None:
        (self.root / "erd.mmd").symlink_to(self.root / "elsewhere")

        result = self.run_cli([self.write("schema.sql", STORE)])

        self.assert_fails(result, 1, "symbolic link")
        self.assertFalse((self.root / "elsewhere").exists())

    def test_output_that_cannot_be_written(self) -> None:
        (self.root / "erd.mmd").mkdir()

        result = self.run_cli([self.write("schema.sql", STORE)])

        self.assert_fails(result, 1, "Error while generating diagram")

    def test_output_name_that_is_not_utf_8(self) -> None:
        path = self.write("schema.sql", STORE)

        result = self.run_cli([path], "--output", "o\udcff")

        self.assertEqual(result.returncode, 0, result.stderr)

    def test_unknown_language(self) -> None:
        result = self.run_cli([self.write("schema.sql", STORE)], "--lang", "zz")

        self.assert_fails(result, 2, "unknown language")

    def test_one_format_and_an_output_name(self) -> None:
        script = self.write("schema.sql", STORE)

        result = self.run_cli([script], "--format", "mmd", "--output", "out/store.mmd")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            [p.name for p in (self.root / "out").iterdir()], ["store.mmd"]
        )


if __name__ == "__main__":
    unittest.main()
