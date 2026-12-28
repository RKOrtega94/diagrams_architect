# Entity-relationship diagrams

Use this reference to choose, build and review entity-relationship diagrams (ERD). Sourced rules carry a marker such as [CHEN-1]; the URLs are at the end. Those marked **Skill guideline** are the skill's own decisions, not part of a standard.

## Definition and purpose

An entity is a "thing" which can be distinctly identified, and a relationship is an association among entities [CHEN-1]. An ERD draws the entities of a domain, their attributes and the relationships between them.

It answers these questions:

- Which data does the system keep?
- What identifies each entity?
- How many entities of one kind relate to one of another, and is the relationship mandatory?
- Which entity cannot exist or be identified without another?

It does not show which process reads or writes the data, the order of the operations or the behavior of the code.

## Choosing the diagram

This table is a **skill guideline**.

| Need | Diagram |
|---|---|
| Stored entities, their keys and the cardinality of their relationships | ERD |
| Classes of the code, with their operations and inheritance | Class diagram. See `class-diagrams.md` |
| Which process reads or writes each data store, and which data moves | DFD. See `data-flow-diagrams.md` |
| Where a piece of data comes from and which transformations it goes through | Data lineage diagram. See `data-pipeline-diagrams.md` |
| The database as one box among the applications | C4 containers. See `c4-diagrams.md` |

## Levels

There is a tradition of building the model at two or three levels of abstraction [WIKI-1]. The third column is a **skill guideline**.

| Level | What it is [WIKI-1] | What to draw |
|---|---|---|
| Conceptual | The least detail; it sets the scope of the model | Entities and relationships with business names, no attributes. A many-to-many relationship may be drawn directly |
| Logical | The details of each entity and its relationships, independent of the database management system | Attributes and keys, with generic types |
| Physical | Enough detail to produce the database; it depends on the technology | Tables, columns, types and constraints with the names of the schema, including join tables |

State the level in the title. Do not mix levels in one diagram. What is read from migrations or from an ORM is the physical model; a conceptual model needs the names that the business uses. **Skill guideline.**

## Notation

- **Chen:** a rectangle for each entity set and a diamond for each relationship set; "1", "m" and "n" in the diagram state how many entities take part. A relationship may join more than two entity sets, or only one [CHEN-1].
- **Crow's foot:** entities are boxes and relationships are lines; the shapes at the ends of the lines state the cardinality. A relationship cannot have attributes: when it needs them, it becomes an entity [WIKI-1].
- Mermaid draws crow's foot [MER-1] and has no diamonds. Draw a relationship with attributes, or with more than two entities, as an entity. **Skill guideline.**

Each end of a line has two symbols: the outer one is the maximum and the inner one is the minimum. A ring is zero, a dash is one and the crow's foot is many [WIKI-1][MER-1].
So `||` is exactly one; `|o` (written `o|` on the right) is zero or one; `}o` (`o{` on the right) is zero or more; `}|` (`|{` on the right) is one or more.

The symbol beside an entity counts the entities of that kind for one of the other. `PROPERTY ||--|{ ROOM : contains` reads: a property contains one or more rooms, and a room belongs to exactly one property [MER-1]. The label is mandatory and describes the relationship from the first entity [MER-1].

## Identifying relationships, weak entities and join tables

- Some entities are identified by their own attributes. Others are identified by a relationship with another entity, on which their existence depends: the dependents of an employee. Chen stores them in a "weak entity relation", whose primary key includes the primary key of the other entity [CHEN-1].
- A relationship is identifying, also called strong, when the primary key of the related entity contains the primary key of the parent. Otherwise it is non-identifying, also called weak [WATT-1]. The terms cross: a weak entity has a strong relationship.
- Mermaid draws an identifying relationship (`--`) with a solid line and a non-identifying one (`..`) with a dashed line [MER-1].
- A many-to-many relationship is implemented with a composite entity, also called bridge entity or join table, that contains at least the primary keys of the two tables [WATT-1].
- **Skill guideline:** Mermaid explains identification by whether an entity can exist without the other [MER-1]. Decide by the keys, as in [WATT-1]: it can be checked in the schema. When every table has its own generated `id`, almost every line is dashed; that is correct.

## Deriving the ERD from the code

This whole section is a **skill guideline**.

1. Find the definition of the schema: migrations, a schema file (`schema.rb`, `schema.prisma`, `structure.sql`), DDL scripts or ORM models. Prefer the one that creates the database.
2. With migrations, work out the final state: later migrations rename, drop and add columns and constraints.
3. List tables, primary keys, foreign keys, unique constraints and nullability.
4. Translate each foreign key with the table below.
5. Draw what is stored, not the classes: an ORM may rename, keep a class hierarchy in one table, or create join tables that have no class (`@JoinTable`, `has_and_belongs_to_many`, an implicit many-to-many field).
6. Note the file and the symbol or constraint of each relationship. Say which source you read; the deployed database may differ.

| What the schema says | What to draw |
|---|---|
| Foreign key column that is `NOT NULL` | `\|\|` beside the referenced entity |
| Nullable foreign key column | `\|o` beside the referenced entity |
| Foreign key without a unique constraint | `o{` beside the entity that holds it |
| Foreign key with a unique constraint | `o\|` beside the entity that holds it: one to one |
| Foreign key that is part of the primary key | Identifying relationship, `--`. Any other foreign key: non-identifying, `..` |
| Table whose primary key is made of two foreign keys | Join table: an entity with two identifying relationships |

A temporal foreign key, with a `PERIOD` column, is never one to one (`o{`): the referenced side counts the key, not its periods.

A schema seldom forces the side that holds the foreign key to have at least one row. Draw `|{` or `||` on that side only when a rule in the code requires it, and cite it.

In a Java or Kotlin project, the code graph lists the JPA and Room entities with their tables. See `code-graph.md`.

### With the script

`scripts/generate_erd.py` applies the table above to a SQLite database, to scripts in the SQLite dialect applied to a database in memory in the order given, or to a plain-text `pg_dump` or `pg_dumpall` file. The input is recognized by its content:

```bash
python "<skill>/scripts/generate_erd.py" \
  --input ./db/V1__init.sql ./db/V2__orders.sql \
  --output ./erd \
  --format md
```

For PostgreSQL, prefer a dump of the schema only. `pg_dump` connects to a running server:

```bash
pg_dump --schema-only -f schema.sql store
python "<skill>/scripts/generate_erd.py" --input schema.sql --output ./erd --format md
```

A custom-format dump that already exists is converted without any server; only `pg_restore -f` works that way:

```bash
pg_restore --schema-only -f schema.sql store.dump
python "<skill>/scripts/generate_erd.py" --input schema.sql --output ./erd --format md
```

The dump is not parsed as SQL: the script reads the lines that `pg_dump` writes for tables, primary, unique and foreign key constraints and unique indexes. It was checked with pg_dump and pg_restore 18.7 and with a dump written by pg_dump 18.6; other versions were not checked. Rows in `COPY` blocks are skipped. A dump without its last `dump complete` line is rejected as truncated.

What a dump holds and is not drawn as written:

- **Partitions** are written as separate tables. They are drawn without the foreign keys of their parent table; leave them out with `--exclude-table`, for example `--exclude-table 'events_*'`.
- **Inheritance:** the inherited columns are not copied into the child. A warning and the `.md` file name the child and its parents.
- `CREATE TABLE ... OF` a type and `CREATE FOREIGN TABLE` are left out.

There is one diagram for each schema, or for each database and schema in a cluster dump. A table of another schema that a foreign key references is repeated without attributes, named `schema.table`. `--schema NAME`, repeatable, chooses the diagrams. The `.mmd` file holds one diagram, so it is written only when there is a single one.

With `--format md` it writes `erd.md`, which adds the relationships with their constraints and the legend; `--format mmd` writes `erd.mmd`. `--columns all` draws every column instead of the key columns; `--exclude-table GLOB`, repeatable, leaves out tables such as the control table of a migration tool. A shell expands `*.sql` in alphabetical order, where `V10` comes before `V2`: list versioned migrations in their order.

What it does not do:

- A SQLite `INTEGER PRIMARY KEY` is never null, although its column carries no "NOT NULL" comment.
- It draws only declared constraints. A column named like a key without a foreign key, or a relationship that only the ORM knows, is not drawn: add it yourself, marked "(inferred)".
- It does not read SQL of other database engines, or PostgreSQL SQL written by hand such as migrations. An input that SQLite rejects is an error.
- Scripts cannot attach or write files, set other pragmas than the ones a migration needs or create virtual tables; such a statement is an error.
- A database is opened as an unchanging file: changes that are still only in its write-ahead log are not read.
- A script is stopped when it runs or grows without end: 20 seconds for all the scripts together, 256 MB of memory, which holds the database, temporary tables and sorts, and, with Python 3.11 or later, 1 MB in one value or 100 bytes in a `LIKE` or `GLOB` pattern. A single statement with slow functions can still exceed the time limit.
- It never writes rows, default values, checks or comments to the output. Names of tables, columns, types and constraints are written: review them before sharing.
- It does not split a large schema. Above twelve tables it warns; above the 50000 characters that Mermaid draws by default it stops.

A name that Mermaid does not accept as an attribute is drawn with other characters, and the real name is in the comment.

## Evidence and uncertainty

- Accompany the diagram with a table: relationship, evidence (`file:symbol` or constraint name) and status: verified, inferred or unverified.
- Here the dashed line means non-identifying, not inferred. Mark an inferred relationship with "(inferred)" in its label.
- These are inferred until a constraint proves them: a column named like a key (`coupon_code`, `user_id`) without a foreign key, an ORM relationship declared without a database constraint, and a polymorphic reference (a type column plus an id column). The last one points to several tables: explain it in a note outside the diagram.
- Do not invent a cardinality: if the schema does not decide it, say so. Show names and types, never rows or values. Leave out columns that would reveal sensitive details and say that you did.
- If the user asked only for the diagram, omit the table and mention only what is inferred or unverified.

## Writing it in Mermaid

- Start with `erDiagram` and write each relationship as `FIRST ||--o{ SECOND : "label"`, with the label in double quotes. Without them, `CUSTOMER ||--o{ ORDER : is placed by` keeps "is" as the label and adds two entities, "placed" and "by", with no error. A relationship without a label is a parse error.
- Use names without spaces, such as `ORDER_LINE`. `ORDER LINE ||--o{ PRODUCT : "has"` draws a loose entity "ORDER" and relates "LINE", with no error. A name with spaces needs double quotes [MER-1].
- An attribute is `type name`, then optional keys and an optional comment in double quotes. The keys are `PK`, `FK` and `UK`; join several with a comma, as in `PK, FK` [MER-1]. A line with a single word is a parse error.
- Mermaid has no key for nullability. It accepts `?` after the type (`bigint? coupon_id`) since 11.16.0 [MER-1]; older renderers were not checked. **Skill guideline:** write it in the comment: `bigint customer_id FK "NOT NULL"`. Outside the quotes, `NOT NULL` becomes a new attribute row of type "NOT" and name "NULL", with no error.
- Add `look: classic` in the front matter when a diagram has dashed lines. With the default look of 12.4.1, a dashed line that another line crosses can be drawn solid, which reads as identifying, and **it raises no error**.
- A comment cannot contain double quotes [MER-1]; `\"` is a parse error.
- A relationship of an entity with itself is drawn as a small loop whose symbols overlap. State its cardinality in the text as well.
- **Skill guideline:** show the keys and the attributes that the question needs; a small subset is often enough [MER-1]. With more than about twelve entities, split the diagram by subject and repeat the shared entities without attributes.

## Example

This schema is fictitious: in a real project, each relationship needs evidence.

```mermaid
---
title: "Store: physical data model (current schema)"
config:
  look: classic
---
erDiagram
    CUSTOMER ||..o{ ORDER : "places"
    ORDER ||--o{ ORDER_LINE : "contains"
    PRODUCT ||..o{ ORDER_LINE : "is ordered in"
    PRODUCT ||--o{ PRODUCT_CATEGORY : "is classified by"
    CATEGORY ||--o{ PRODUCT_CATEGORY : "groups"
    COUPON |o..o{ ORDER : "discounts (inferred)"
    CUSTOMER {
        bigint id PK
        varchar email UK
    }
    ORDER {
        bigint id PK
        bigint customer_id FK "NOT NULL"
        varchar coupon_code "No constraint"
    }
    ORDER_LINE {
        bigint order_id PK, FK
        int line_no PK
        bigint product_id FK "NOT NULL"
    }
    PRODUCT_CATEGORY {
        bigint product_id PK, FK
        bigint category_id PK, FK
    }
```

Legend: solid line, identifying relationship; dashed line, non-identifying relationship; double dash, exactly one; ring and dash, zero or one; ring and crow's foot, zero or more. `ORDER_LINE` is a weak entity and `PRODUCT_CATEGORY` is a join table.

## Common mistakes

- Writing the cardinality on the wrong side: `}o--||` instead of `||--o{` inverts the relationship and raises no error.
- Drawing "one or more" where the schema only guarantees "zero or more".
- Reading a dashed line as inferred or optional.
- Copying the ORM classes, with their methods or inheritance, instead of the tables.
- Drawing a many-to-many line in a physical model and hiding the join table.
- Reading only the first migration, or only the models when the migrations differ.
- Deducing a relationship from a column name and drawing it as verified.

## Review checklist

- Does the title state the level and whether the schema is the current or the proposed one?
- Does every relationship have a quoted label that reads from the first entity?
- Does each cardinality match the nullability and uniqueness of its foreign key?
- Is each line solid only when the foreign key is part of the primary key, and do the join tables appear in a physical model?
- Does each relationship have evidence or is it marked "(inferred)"?
- Are there no values, rows or sensitive columns?
- Was the diagram rendered and checked for extra entities, extra attribute rows and missing text?

## Sources

Checked against the original text on 2026-12-27.

- [CHEN-1] Peter Pin-Shan Chen, "The Entity-Relationship Model: Toward a Unified View of Data", *ACM Transactions on Database Systems*, vol. 1, no. 1, March 1976. Scanned copy, read through its text view; the figures were not seen: https://archive.org/details/entityrelationshx00chen
- [WATT-1] Adrienne Watt, *Database Design*, 2nd edition, chapter 8, "The Entity Relationship Data Model". Open textbook. Archived copy; the original site rejects automated requests: http://web.archive.org/web/20250116100709/https://opentextbc.ca/dbdesign01/chapter/chapter-8-entity-relationship-model/
- [WIKI-1] Secondary source, used for the levels and for the crow's foot notation, whose original article (Everest, 1976) was not consulted: https://en.wikipedia.org/wiki/Entity%E2%80%93relationship_model
- [MER-1] Mermaid, entity relationship diagrams: https://mermaid.js.org/syntax/entityRelationshipDiagram.html

The cardinality symbols, the two kinds of line, the keys, the comments, the title, the relationship of an entity with itself, every failure described in "Writing it in Mermaid" and the example were rendered with Mermaid 12.4.1.
