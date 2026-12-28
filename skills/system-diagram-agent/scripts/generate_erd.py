#!/usr/bin/env python3
"""Draw the entity-relationship diagram of a database schema.

Only declared tables, columns and constraints are drawn; nothing is inferred
from names, and no row or default value reaches the output. SQLite databases and
scripts are read through SQLite itself. A plain-text pg_dump is read line by
line: it is a reader of what that tool writes, not a SQL parser. See
references/entity-relationship-diagrams.md.
"""

import argparse
import fnmatch
import json
import re
import sqlite3
import sys
import time
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Iterable, Iterator, Optional

from generate_project_structure import (
    MERMAID_MAX_CHARACTERS,
    add_extension,
    check_output,
    display_text,
    load_texts,
    mermaid_label,
    refuse_links,
    resolve_argument,
    safe_output,
    table_cell,
)

ALL_FORMATS = ("mmd", "md")
SQLITE_HEADER = b"SQLite format 3\x00"
# The reference recommends splitting an ERD above about this many entities.
RECOMMENDED_TABLES = 12
# What Mermaid 12.4.1 accepts as an attribute type and name.
TYPE_REJECTED = re.compile(r"[^A-Za-z0-9\-_\[\]().,*\u00c0-\ud7ff]")
TYPE_START = re.compile(r"[A-Za-z_*\u00c0-\ud7ff]")
# Limits for a script: seconds, bytes of one value and of a LIKE pattern, pages of
# 4 KiB and bytes of memory.
MAX_SECONDS = 20
STEP_INTERVAL = 1_000  # SQLite instructions between two looks at the clock
MAX_VALUE_BYTES = 1_000_000
MAX_LIKE_PATTERN = 100
MAX_PAGES = 65_536
MAX_HEAP_BYTES = 256 * 1024 * 1024
# A word that starts with one of these is read as an attribute key: the row is lost.
KEY_WORD = re.compile(r"(?:PK|FK|UK)\b", re.IGNORECASE)
NAME_ACCEPTED = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")

CUSTOM_DUMP_HEADER = b"PGDMP"
TEXT_DUMP_HEADER = re.compile(
    rb"^-- PostgreSQL database (cluster )?dump\r?$", re.MULTILINE
)
# The fixed shapes that pg_dump writes.
# A quoted name is matched as adjacent quoted runs: an inner '""' then has only one
# reading, so a failed match cannot backtrack exponentially.
IDENTIFIER = r'(?:(?:"[^"]*")+|[A-Za-z_][\w$]*)'
QUALIFIED = rf"({IDENTIFIER})\.({IDENTIFIER})"
COLUMN_LIST = r'\(((?:"[^"]*"|[^()"])*)\)'
CREATE_TABLE = re.compile(rf"CREATE (?:UNLOGGED )?TABLE {QUALIFIED} \(")
COLUMN = re.compile(rf"    ({IDENTIFIER}) (.+?),?", re.DOTALL)
COLUMN_END = re.compile(
    r"\s(?:DEFAULT|NOT NULL|NULL|COLLATE|GENERATED|CONSTRAINT|CHECK|PRIMARY KEY"
    r"|REFERENCES|STORAGE|COMPRESSION)\b"
)
ALTER_TABLE = re.compile(rf"ALTER TABLE (?:ONLY )?{QUALIFIED}")
ADD_CONSTRAINT = re.compile(
    rf"    ADD CONSTRAINT ({IDENTIFIER}) (PRIMARY KEY|UNIQUE|FOREIGN KEY) "
    rf"(?:NULLS NOT DISTINCT )?{COLUMN_LIST}"
    rf"(?: REFERENCES {QUALIFIED}{COLUMN_LIST})?"
)
UNIQUE_INDEX = re.compile(
    rf"CREATE UNIQUE INDEX {IDENTIFIER} ON (?:ONLY )?{QUALIFIED} USING \w+ "
    rf"{COLUMN_LIST}(?: INCLUDE {COLUMN_LIST})?(?: NULLS NOT DISTINCT)?(?: WITH \([^()]*\))?;"
)
INHERITS = re.compile(r"INHERITS \((.*)\);?")
CONNECT = re.compile(
    r"""\\connect (?:-reuse-previous=\S+ "dbname='(.*)'"|"(.*)"|(\S+))"""
)
OPENER = re.compile(r"""'|"|--|\$(?:[A-Za-z_]\w*)?\$""")

ALLOWED_ACTIONS = {
    getattr(sqlite3, f"SQLITE_{name}")
    for name in (
        "CREATE_TABLE CREATE_INDEX CREATE_VIEW CREATE_TRIGGER "
        "DROP_TABLE DROP_INDEX DROP_VIEW DROP_TRIGGER "
        "CREATE_TEMP_TABLE CREATE_TEMP_INDEX CREATE_TEMP_VIEW CREATE_TEMP_TRIGGER "
        "DROP_TEMP_TABLE DROP_TEMP_INDEX DROP_TEMP_VIEW DROP_TEMP_TRIGGER "
        "ALTER_TABLE INSERT UPDATE DELETE READ SELECT TRANSACTION SAVEPOINT "
        "FUNCTION RECURSIVE REINDEX ANALYZE"
    ).split()
}
# quick_check: ALTER TABLE ... ADD COLUMN runs it internally.
ALLOWED_PRAGMAS = frozenset(
    "table_list table_xinfo foreign_key_list index_list index_info quick_check "
    "integrity_check foreign_keys defer_foreign_keys legacy_alter_table "
    "journal_mode user_version".split()
)


class SchemaError(ValueError):
    """The input cannot be read as a schema."""


@dataclass(frozen=True)
class Column:
    name: str
    type: str
    not_null: bool


@dataclass(frozen=True)
class ForeignKey:
    name: str
    columns: tuple[str, ...]
    target: tuple[str, str]  # key of the referenced table
    period: bool = False  # temporal: the last column is a PERIOD


@dataclass(frozen=True)
class Table:
    group: str  # the subject of one diagram
    name: str
    columns: tuple[Column, ...]
    primary_key: tuple[str, ...]
    uniques: tuple[tuple[str, ...], ...]  # whole-table constraints only
    foreign_keys: tuple[ForeignKey, ...]
    schema: str = ""  # PostgreSQL only; names the table in another diagram
    parents: tuple[str, ...] = ()  # PostgreSQL INHERITS; their columns are not read
    rowid: str = ""  # the SQLite INTEGER PRIMARY KEY, which is never null

    @property
    def key(self) -> tuple[str, str]:
        return (self.group, self.name)


def authorize(action: int, argument: str, *_: object) -> int:
    """Deny whatever can reach outside the database, such as ATTACH."""
    if action in ALLOWED_ACTIONS:
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_PRAGMA and argument in ALLOWED_PRAGMAS:
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


def quoted(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def read_columns(
    connection: sqlite3.Connection, table: str
) -> tuple[tuple[Column, ...], tuple[str, ...]]:
    """Return the columns of a table and its primary key."""
    columns, primary_key = [], []
    rows = connection.execute(f"PRAGMA table_xinfo({quoted(table)})")
    for _, name, kind, not_null, _, position, hidden in rows:
        columns.append(Column(name, kind, bool(not_null)))
        if position:
            primary_key.append((position, name))
    return tuple(columns), tuple(name for _, name in sorted(primary_key))


def read_uniques(
    connection: sqlite3.Connection, table: str
) -> tuple[tuple[str, ...], ...]:
    uniques = []
    rows = connection.execute(f"PRAGMA index_list({quoted(table)})").fetchall()
    for _, index, unique, origin, partial in rows:
        if unique and not partial and origin != "pk":
            info = connection.execute(f"PRAGMA index_info({quoted(index)})")
            columns = tuple(row[2] for row in info)
            if all(columns):  # an expression has no column name
                uniques.append(columns)
    return tuple(uniques)


def read_foreign_keys(
    connection: sqlite3.Connection, table: str, names: dict[str, str]
) -> tuple[ForeignKey, ...]:
    keys: dict[int, tuple[str, list[str]]] = {}
    rows = connection.execute(f"PRAGMA foreign_key_list({quoted(table)})")
    for number, _, target, column, *_ in sorted(rows, key=lambda row: row[:2]):
        keys.setdefault(number, (target, []))[1].append(column)
    # SQLite names are case-insensitive and the pragma has no constraint name.
    return tuple(
        ForeignKey(
            f"FOREIGN KEY ({', '.join(columns)})",
            tuple(columns),
            ("main", names.get(target.lower(), target)),
        )
        for _, (target, columns) in sorted(keys.items())
    )


def rowid_alias(
    connection: sqlite3.Connection,
    table: str,
    columns: tuple[Column, ...],
    primary_key: tuple[str, ...],
) -> str:
    """Return the column that is an alias of the rowid, or ""."""
    if len(primary_key) != 1:
        return ""
    kind = next(c.type for c in columns if c.name == primary_key[0])
    # WITHOUT ROWID and "PRIMARY KEY DESC" tables index the primary key instead.
    indexes = connection.execute(f"PRAGMA index_list({quoted(table)})")
    if kind.upper() != "INTEGER" or any(row[3] == "pk" for row in indexes):
        return ""
    return primary_key[0]


def read_table(
    connection: sqlite3.Connection, name: str, names: dict[str, str]
) -> Table:
    columns, primary_key = read_columns(connection, name)
    return Table(
        "main",
        name,
        columns,
        primary_key,
        read_uniques(connection, name),
        read_foreign_keys(connection, name, names),
        rowid=rowid_alias(connection, name, columns, primary_key),
    )


def read_sqlite(connection: sqlite3.Connection) -> list[Table]:
    names = {
        name.lower(): name
        for schema, name, kind, *_ in connection.execute("PRAGMA table_list")
        if schema == "main" and kind == "table" and not name.startswith("sqlite_")
    }
    return [read_table(connection, name, names) for name in sorted(names.values())]


def error_name(exc: Exception) -> str:
    """Name an SQLite error without its message, which quotes the input."""
    return getattr(exc, "sqlite_errorname", type(exc).__name__)


def limit(connection: sqlite3.Connection) -> float:
    """Stop a script that runs, or grows, without end. Return the deadline."""
    # A deadline, because the cost of one instruction has no bound.
    deadline = time.monotonic() + MAX_SECONDS
    connection.set_progress_handler(lambda: time.monotonic() > deadline, STEP_INTERVAL)
    # Temporary tables and sorts stay in memory, where the heap limit covers them.
    # The limit holds for the whole process and can only be lowered.
    connection.execute("PRAGMA temp_store = MEMORY")
    connection.execute(f"PRAGMA hard_heap_limit = {MAX_HEAP_BYTES}")
    # Python 3.11+; before that only the authorizer forbids ATTACH.
    if hasattr(connection, "setlimit"):
        connection.setlimit(sqlite3.SQLITE_LIMIT_ATTACHED, 0)
        connection.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, MAX_VALUE_BYTES)
        # One LIKE is one instruction: the deadline cannot interrupt it.
        connection.setlimit(sqlite3.SQLITE_LIMIT_LIKE_PATTERN_LENGTH, MAX_LIKE_PATTERN)
    for schema in ("main", "temp"):
        connection.execute(f"PRAGMA {schema}.max_page_count = {MAX_PAGES}")
    # Last, as it denies the pragmas above. The handler counts per statement, so
    # many short and slow ones never reach it.
    connection.set_authorizer(
        lambda *args: sqlite3.SQLITE_DENY
        if time.monotonic() > deadline
        else authorize(*args)
    )
    return deadline


def check_deadline(deadline: float, where: object) -> None:
    """Report a stopped script as such: SQLite only says denied or interrupted."""
    if time.monotonic() > deadline:
        raise SchemaError(
            f"{where}: the time limit of {MAX_SECONDS} seconds was exceeded"
        )


def read_database(path: Path) -> list[Table]:
    # immutable: SQLite creates no journal or shared memory file beside it.
    uri = f"{path.as_uri()}?mode=ro&immutable=1"
    try:
        connection = sqlite3.connect(uri, uri=True)
        try:
            connection.set_authorizer(authorize)
            return read_sqlite(connection)
        finally:
            connection.close()
    except (sqlite3.Error, UnicodeDecodeError) as exc:
        raise SchemaError(f"{path}: {error_name(exc)}") from exc


def read_scripts(paths: list[Path]) -> list[Table]:
    """Apply SQLite scripts, in order, to a database in memory."""
    connection = sqlite3.connect(":memory:")
    deadline = float("inf")  # limit() may fail before it returns one
    try:
        deadline = limit(connection)
        for path in paths:
            try:
                connection.executescript(path.read_text(encoding="utf-8-sig"))
            except UnicodeDecodeError as exc:
                raise SchemaError(f"cannot read {path}: not UTF-8 text") from exc
            except OSError as exc:
                raise SchemaError(f"cannot read {path}: {exc.strerror}") from exc
            except (sqlite3.Error, sqlite3.Warning, ValueError, MemoryError) as exc:
                check_deadline(deadline, path)
                raise SchemaError(
                    f"{path}: SQLite rejected the script: {error_name(exc)}. Only SQLite "
                    "scripts, SQLite databases and pg_dump schema dumps are read."
                ) from exc
        return read_sqlite(connection)
    except (sqlite3.Error, MemoryError) as exc:
        check_deadline(deadline, "cannot read the schema")
        raise SchemaError(f"cannot read the schema: {error_name(exc)}") from exc
    finally:
        connection.close()


def mask(line: str, quote: Optional[str]) -> tuple[str, Optional[str]]:
    """Blank the literals and drop the comment of a line.

    Return the rest of the line and the delimiter still open at its end. Quoted
    identifiers are kept: they are names. Literals may hold data.
    """
    kept, position = [], 0
    while position < len(line):
        if quote:
            end = line.find(quote, position)
            stop = len(line) if end < 0 else end + len(quote)
            if quote == '"':
                kept.append(line[position:stop])
            if end < 0:
                break
            if quote != '"':
                kept.append("''")
            position, quote = stop, None
            continue
        found = OPENER.search(line, position)
        if not found:
            kept.append(line[position:])
            break
        kept.append(line[position : found.start()])
        if found[0] == "--":
            break
        quote, position = found[0], found.end()
        if quote == '"':
            kept.append(quote)
    return "".join(kept), quote


def is_unfinished(text: str, depth: int) -> bool:
    """Say whether a line of a table body goes on in the next one."""
    return depth > 0 or bool(text) and not text.startswith(")") and text[-1] != ","


def statement_lines(source: Iterable[str]) -> Iterator[tuple[int, Optional[str]]]:
    """Yield (number, line), joining the lines that a literal spans.

    COPY data is skipped. A table column is joined up to its comma or the closing
    parenthesis of the table, because pg_dump wraps CASE expressions. A None line
    is unterminated.
    """
    quote, parts, start, depth = None, [], 0, 0
    in_copy = in_table = False
    for number, raw in enumerate(source, 1):
        line = raw.rstrip("\r\n")
        if in_copy:  # rows are data: never parsed, never kept
            in_copy = line != "\\."
            continue
        # The last column of a table has no comma: ")" ends it.
        if in_table and parts and not quote and line.startswith(")"):
            yield start, "\n".join(parts).rstrip()
            parts, depth = [], 0
        start = start if parts else number
        if not parts and line.startswith("\\"):  # psql command
            yield number, line
            continue
        code, quote = mask(line, quote)
        parts.append(code)
        bare = re.sub(r'"[^"]*"', "", code)
        depth += bare.count("(") - bare.count(")")
        text = "\n".join(parts).rstrip()
        if quote or (in_table and is_unfinished(text, depth)):
            continue
        parts, depth = [], 0
        in_copy = text.startswith("COPY ") and text.endswith("FROM stdin;")
        in_table = bool(CREATE_TABLE.fullmatch(text)) or (
            in_table and not text.startswith(")")
        )
        yield start, text
    if parts:
        yield start, None


def unquote(name: str) -> str:
    return name[1:-1].replace('""', '"') if name.startswith('"') else name


def column_names(column_list: str) -> tuple[str, ...]:
    """Return the names of "a, b"; an opclass or order after a name is dropped."""
    items = re.findall(r'(?:"[^"]*"|[^,"])+', column_list)
    # "PERIOD valid" in a temporal foreign key; a column of that name is quoted.
    items = [re.sub(r"^PERIOD\s+", "", item.strip()) for item in items]
    names = [re.match(IDENTIFIER, item) for item in items]
    if not all(names):
        raise SchemaError("not a list of columns")
    return tuple(unquote(name[0]) for name in names)


def dump_column(name: str, definition: str) -> Column:
    definition = " ".join(definition.split())
    found = COLUMN_END.search(f"{definition} ")
    end = found.start() if found else len(definition)
    constraints = definition[end:]
    # "IS NOT NULL" inside a default or generated expression is not a constraint.
    previous = None
    while previous != constraints:
        previous, constraints = constraints, re.sub(r"\([^()]*\)", "", constraints)
    return Column(unquote(name), definition[:end], " NOT NULL" in constraints)


class DumpReader:
    """Collect the tables of a pg_dump, one line at a time."""

    def __init__(self) -> None:
        self.database = ""
        self.tables: dict[tuple[str, str, str], Table] = {}
        self.current: Optional[tuple[str, str, str]] = None
        self.altered: Optional[tuple[str, str, str]] = None
        self.closed: Optional[tuple[str, str, str]] = None  # its ")" just read

    def key(self, schema: str, name: str) -> tuple[str, str, str]:
        return (self.database, unquote(schema), unquote(name))

    def group(self, schema: str) -> str:
        return f"{self.database}.{schema}" if self.database else schema

    def read(self, line: str) -> bool:
        """Take one line; False if pg_dump does not write it inside a table."""
        if self.current:
            return self.read_column(line)
        altered, self.altered = self.altered, None
        closed, self.closed = self.closed, None
        if closed and (found := INHERITS.fullmatch(line)):
            self.inherit(closed, found[1])
        elif found := CONNECT.match(line):
            self.database = next(g for g in found.groups() if g is not None)
        elif found := CREATE_TABLE.fullmatch(line):
            self.current = self.key(*found.groups())
            _, schema, name = self.current
            self.tables[self.current] = Table(
                self.group(schema), name, (), (), (), (), schema
            )
        elif found := ALTER_TABLE.fullmatch(line):
            self.altered = self.key(*found.groups())
        elif found := ADD_CONSTRAINT.match(line):
            if altered in self.tables:
                self.add_constraint(altered, *found.groups()[:5])
        elif found := UNIQUE_INDEX.fullmatch(line):  # a WHERE index does not match
            key = self.key(found[1], found[2])
            columns = found[3]
            # An expression index has parentheses and does not match either.
            if key in self.tables:
                table = self.tables[key]
                uniques = (*table.uniques, column_names(columns))
                self.tables[key] = replace(table, uniques=uniques)
        return True

    def read_column(self, line: str) -> bool:
        if line.startswith(")"):
            self.closed, self.current = self.current, None
            return True
        if line.startswith("    CONSTRAINT "):  # CHECK: never drawn
            return True
        found = COLUMN.fullmatch(line)
        if not found:
            return False
        table = self.tables[self.current]
        columns = (*table.columns, dump_column(found[1], found[2]))
        self.tables[self.current] = replace(table, columns=columns)
        return True

    def inherit(self, key: tuple[str, str, str], parents: str) -> None:
        names = tuple(
            f"{unquote(schema)}.{unquote(name)}"
            for schema, name in re.findall(QUALIFIED, parents)
        )
        self.tables[key] = replace(self.tables[key], parents=names)

    def add_constraint(
        self,
        key: tuple[str, str, str],
        name: str,
        kind: str,
        columns: str,
        schema: Optional[str],
        target: Optional[str],
    ) -> None:
        table, names = self.tables[key], column_names(columns)
        if kind == "PRIMARY KEY":
            table = replace(table, primary_key=names)
        elif kind == "UNIQUE":
            table = replace(table, uniques=(*table.uniques, names))
        elif target:
            foreign_key = ForeignKey(
                unquote(name),
                names,
                (self.group(unquote(schema)), unquote(target)),
                # Outside quoted names, which can hold the same text.
                bool(re.search(r",\s*PERIOD\s", re.sub(r'"[^"]*"', '""', columns))),
            )
            table = replace(table, foreign_keys=(*table.foreign_keys, foreign_key))
        self.tables[key] = table


def check_complete(path: Path) -> None:
    """Refuse a truncated dump: it would be drawn without what was cut."""
    kind = TEXT_DUMP_HEADER.search(read_header(path))[1] or b""
    with path.open("rb") as source:
        source.seek(max(0, source.seek(0, 2) - 4096))
        tail = source.read()
    trailer = rb"^-- PostgreSQL database %sdump complete\r?$" % kind
    if not re.search(trailer, tail, re.MULTILINE):
        raise SchemaError(
            f"{path}: the dump is truncated: its last 'dump complete' line is missing"
        )


def read_dump(path: Path) -> list[Table]:
    reader = DumpReader()
    try:
        check_complete(path)
        with path.open(encoding="utf-8", errors="replace") as source:
            for number, line in statement_lines(source):
                try:
                    taken = line is not None and reader.read(line)
                except SchemaError:
                    taken = False
                if not taken:
                    raise SchemaError(
                        f"{path}:{number}: not a line written by pg_dump"
                    )
    except OSError as exc:
        raise SchemaError(f"cannot read {path}: {exc.strerror}") from exc
    return list(reader.tables.values())


def read_header(path: Path) -> bytes:
    try:
        with path.open("rb") as source:
            return source.read(4096)
    except OSError as exc:
        raise SchemaError(f"cannot read {path}: {exc.strerror}") from exc


def load_tables(paths: list[Path]) -> list[Table]:
    """Recognize the input by its content and read its tables."""
    readers = []
    for path in paths:
        header = read_header(path)
        if header.startswith(CUSTOM_DUMP_HEADER):
            raise SchemaError(
                "custom-format dump; convert it first: "
                f"pg_restore --schema-only -f schema.sql {path}"
            )
        if header.startswith(SQLITE_HEADER):
            readers.append(read_database)
        elif TEXT_DUMP_HEADER.search(header):
            readers.append(read_dump)
    if not readers:
        return read_scripts(paths)
    if len(paths) > 1:
        raise SchemaError("a database or a dump must be the only input")
    return readers[0](paths[0])


def erd_text(text: str) -> str:
    """Escape a quoted text of an erDiagram, which Mermaid reads as Markdown."""
    # An "_" inside a word is not emphasis; keeping it leaves names readable.
    label = mermaid_label(display_text(text))
    label = re.sub(r"(?<![^\W_])_|_(?![^\W_])", "#95;", label)
    # "~x~" is drawn as the generic "<x>".
    return label.replace("*", "#42;").replace("~", "#126;")


def not_emphasis(word: str) -> str:
    """Return an unquoted word, which takes no entity, without an "_..._" pair."""
    if word.startswith("_") and word.endswith("_") and word.strip("_"):
        return word.rstrip("_")
    return word


def type_word(kind: str) -> str:
    # The quotes of 'public."Role"' are not part of the name of the type.
    kind = kind.replace('"', "").strip()
    word = TYPE_REJECTED.sub("_", re.sub(r"\s", "_", kind)) or "_"
    accepted = TYPE_START.match(word) and not KEY_WORD.match(word)
    return not_emphasis(word if accepted else f"_{word}")


def is_attribute_name(name: str) -> bool:
    return bool(NAME_ACCEPTED.fullmatch(name)) and not KEY_WORD.fullmatch(name)


def attribute_line(table: Table, column: Column) -> str:
    keys = [
        key
        for key, present in (
            ("PK", column.name in table.primary_key),
            ("FK", any(column.name in f.columns for f in table.foreign_keys)),
            ("UK", (column.name,) in table.uniques),
        )
        if present
    ]
    name, notes = column.name, []
    if not is_attribute_name(name):
        name = re.sub(r"[^A-Za-z0-9_]", "_", name)
        name = name if is_attribute_name(name) else f"_{name}"
    name = not_emphasis(name)
    if name != column.name:
        notes.append(column.name)
    if column.not_null:
        notes.append("NOT NULL")
    line = f"{type_word(column.type)} {name}"
    if keys:
        line += f" {', '.join(keys)}"
    if notes:
        line += f' "{erd_text("; ".join(notes))}"'
    return line


def entity_lines(alias: str, table: Table, columns: str) -> list[str]:
    in_a_key = set(table.primary_key)
    in_a_key.update(c for f in table.foreign_keys for c in f.columns)
    in_a_key.update(u[0] for u in table.uniques if len(u) == 1)
    attributes = [
        f"        {attribute_line(table, column)}"
        for column in table.columns
        if columns == "all" or column.name in in_a_key
    ]
    head = f'    {alias}["{erd_text(table.name)}"]'
    return [f"{head} {{", *attributes, "    }"] if attributes else [head]


def relationship_shape(child: Table, foreign_key: ForeignKey) -> str:
    """Return the crow's foot shape, read from the referenced table."""
    columns = set(foreign_key.columns)
    never_null = {c.name for c in child.columns if c.not_null} | {child.rowid}
    mandatory = columns <= never_null
    # A temporal key allows one row per period, so it never gives one to one.
    one_to_one = not foreign_key.period and (
        columns == set(child.primary_key)
        or any(columns == set(unique) for unique in child.uniques)
    )
    identifying = columns <= set(child.primary_key)
    return (
        ("||" if mandatory else "|o")
        + ("--" if identifying else "..")
        + ("o|" if one_to_one else "o{")
    )


def render_diagram(
    tables: list[Table], drawable: dict, columns: str, title: str
) -> tuple[str, list[tuple[str, str]]]:
    """Return one erDiagram and its (relationship, constraint) rows."""
    aliases = {table.key: f"t{index}" for index, table in enumerate(tables)}
    # Mermaid titles do not decode entities and treat "<...>" as HTML.
    title = title.replace("<", "‹").replace(">", "›")
    lines = ["---", f"title: {json.dumps(title, ensure_ascii=False)}"]
    # The default look can draw a crossed dashed line solid: identifying.
    lines += ["config:", "  look: classic", "---", "erDiagram"]
    for table in tables:
        lines.extend(entity_lines(aliases[table.key], table, columns))
    rows = []
    for table in tables:
        for foreign_key in table.foreign_keys:
            parent = drawable.get(foreign_key.target)
            if parent is None:
                continue
            if parent.key not in aliases:  # another schema: no attributes
                aliases[parent.key] = f"t{len(aliases)}"
                name = erd_text(f"{parent.schema}.{parent.name}")
                lines.append(f'    {aliases[parent.key]}["{name}"]')
            shape = relationship_shape(table, foreign_key)
            label = erd_text(", ".join(foreign_key.columns))
            lines.append(
                f"    {aliases[parent.key]} {shape} {aliases[table.key]}"
                f' : "{label}"'
            )
            other = parent.group != table.group
            parent_name = f"{parent.schema}.{parent.name}" if other else parent.name
            rows.append((f"{parent_name} {shape} {table.name}", foreign_key.name))
    return "\n".join(lines) + "\n", rows


def markdown_section(
    title: str, diagram: str, rows: list[tuple[str, str]], texts: dict[str, str]
) -> str:
    section = f"## {table_cell(title)}\n\n```mermaid\n{diagram}```\n"
    if not rows:
        return section
    columns = ("column_relationship", "column_constraint", "column_status")
    section += f"\n| {' | '.join(table_cell(texts[key]) for key in columns)} |\n"
    section += "|---|---|---|\n"
    for relationship, constraint in rows:
        cells = (relationship, constraint, texts["status_verified"])
        shown = (table_cell(display_text(cell)) for cell in cells)
        section += f"| {' | '.join(shown)} |\n"
    return section


def inherited_notes(tables: Iterable[Table]) -> list[str]:
    """Warn about each table with parents and return what the Markdown lists."""
    notes = []
    for table in tables:
        if table.parents:
            parents = display_text(", ".join(table.parents))
            print(
                f"Warning: {display_text(table.name)} inherits from {parents}; the "
                "inherited columns are not drawn.",
                file=sys.stderr,
            )
            name = display_text(f"{table.schema}.{table.name}")
            notes.append(f"{name} ({parents})")
    return notes


def markdown_legend(
    source: str, omitted: list[str], inherited: list[str], texts: dict[str, str]
) -> str:
    notes = [
        texts["erd_legend"],
        texts["erd_source_note"].replace("{source}", source),
    ]
    if omitted:
        notes.append(texts["erd_omitted"].replace("{names}", ", ".join(omitted)))
    if inherited:
        names = "; ".join(inherited)
        notes.append(texts["erd_inherits"].replace("{names}", names))
    items = "".join(f"- {table_cell(note)}\n" for note in notes)
    return f"## {table_cell(texts['legend_title'])}\n\n{items}"


def is_excluded(table: Table, patterns: list[str]) -> bool:
    return any(fnmatch.fnmatchcase(table.name, pattern) for pattern in patterns)


def warn_missing_targets(kept: list[Table], tables: list[Table]) -> None:
    known = {table.key for table in tables}
    for table in kept:
        for foreign_key in table.foreign_keys:
            if foreign_key.target not in known:
                print(
                    f"Warning: {display_text(table.name)}: "
                    f"{display_text(foreign_key.name)} "
                    "references a table that is not in the source; not drawn.",
                    file=sys.stderr,
                )


def select_groups(tables: list[Table], wanted: list[str]) -> list[str]:
    found = sorted({table.group for table in tables})
    unknown = [group for group in wanted if group not in found]
    if found and unknown:
        raise SchemaError(
            f"unknown schema: {', '.join(unknown)}. Found: {', '.join(found)}"
        )
    return [group for group in found if not wanted or group in wanted]


def render_outputs(
    tables: list[Table], args: argparse.Namespace, source: str, texts: dict[str, str]
) -> dict[str, str]:
    """Return the text of each output format; "mmd" only for a single diagram."""
    selected = set(select_groups(tables, args.schema))
    kept = [t for t in tables if not is_excluded(t, args.exclude_table)]
    drawable = {table.key: table for table in kept}
    warn_missing_targets(kept, tables)
    groups: dict[str, list[Table]] = {}
    for table in sorted(kept, key=lambda table: (table.group, table.name)):
        if table.group in selected:
            groups.setdefault(table.group, []).append(table)
    if not groups:
        raise SchemaError("no tables found")
    diagrams, sections = [], []
    for group, members in groups.items():
        title = texts["erd_title"].replace("{name}", display_text(group))
        title = title.replace("{source}", source)
        diagram, rows = render_diagram(members, drawable, args.columns, title)
        check_size(group, len(members), diagram)
        diagrams.append(diagram)
        sections.append(markdown_section(title, diagram, rows, texts) + "\n")
    omitted = [
        display_text(f"{t.group}.{t.name}" if t.schema else t.name)
        for t in tables
        if t.group in selected and is_excluded(t, args.exclude_table)
    ]
    inherited = inherited_notes(t for members in groups.values() for t in members)
    markdown = "".join(sections) + markdown_legend(source, omitted, inherited, texts)
    outputs = {"md": markdown}
    if len(diagrams) == 1:
        outputs["mmd"] = diagrams[0]
    elif args.format == "mmd":
        raise SchemaError(
            f"mmd holds one diagram and there are {len(diagrams)}; choose one "
            "with --schema"
        )
    return outputs


def check_size(group: str, tables: int, diagram: str) -> None:
    if len(diagram) > MERMAID_MAX_CHARACTERS:
        raise RuntimeError(
            f"schema '{group}' needs {len(diagram)} characters and Mermaid draws at "
            f"most {MERMAID_MAX_CHARACTERS}; use --exclude-table or --columns keys."
        )
    if tables > RECOMMENDED_TABLES:
        print(
            f"Warning: schema '{group}' has {tables} tables; above "
            f"{RECOMMENDED_TABLES} the diagram is hard to read.",
            file=sys.stderr,
        )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Draw the entity-relationship diagram of a database schema."
    )
    parser.add_argument(
        "--input",
        required=True,
        nargs="+",
        help="A SQLite database, a plain-text pg_dump, or SQLite scripts applied in "
        "the given order.",
    )
    parser.add_argument(
        "--output",
        default="erd",
        help="Output path without extension, or an output filename, relative to the "
        "current directory.",
    )
    parser.add_argument("--format", default="all", choices=("all", *ALL_FORMATS))
    parser.add_argument(
        "--lang",
        default=None,
        help="Language of the fixed texts. Defaults to the one in assets/locales.json.",
    )
    parser.add_argument(
        "--schema",
        action="append",
        default=[],
        metavar="NAME",
        help="Draw only this schema (database.schema in a cluster dump); repeatable.",
    )
    parser.add_argument(
        "--exclude-table",
        action="append",
        default=[],
        metavar="GLOB",
        help="Leave out the tables whose name matches; repeatable.",
    )
    parser.add_argument(
        "--columns",
        default="keys",
        choices=("keys", "all"),
        help="Draw only the primary, foreign and unique key columns, or all.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        check_output(args.output)
        texts = load_texts(args.lang)
        paths = [resolve_argument(value, "--input") for value in args.input]
        tables = load_tables(paths)
        source = ", ".join(display_text(path.name) for path in paths)
        outputs = render_outputs(tables, args, source, texts)
    except ValueError as exc:
        print(f"Error: {display_text(str(exc))}", file=sys.stderr)
        return 2
    except RuntimeError as exc:
        print(f"Error while generating diagram: {display_text(str(exc))}", file=sys.stderr)
        return 1

    try:
        output_path = safe_output(args.output, Path.cwd())
        formats = ALL_FORMATS if args.format == "all" else (args.format,)
        if "mmd" in formats and "mmd" not in outputs:
            print(
                "Warning: mmd omitted: it holds one diagram and there are several; "
                "choose one with --schema.",
                file=sys.stderr,
            )
            formats = ("md",)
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
