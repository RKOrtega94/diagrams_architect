# Data pipeline and lineage diagrams

Use this reference to choose, build and review diagrams of data pipelines (ETL, ELT) and of data lineage. Sourced rules carry a marker such as [OL-1]; the URLs are at the end. Those marked **Skill guideline** are the skill's own decisions, not part of a standard. No standard notation exists for these diagrams: the shapes are a skill guideline.

## Definition and purpose

ETL (extract, transform, load) is a data integration process that consolidates data from several sources into one data store; a separate engine transforms the data. ELT differs only in where the transformation takes place: in the target data store [MS-1]. A lineage graph is built from jobs and datasets: a job is a process that consumes or produces datasets, and a dataset is an abstract representation of data, such as a table or an object in a bucket [OL-1].

The diagram answers where a dataset or a column comes from, which jobs produce it and from what, and what stops being correct downstream if a source or a job changes. It does not show the structure of the data, the order and the branches of the tasks, or the infrastructure that runs them.

## Choosing the diagram

This whole section is a **skill guideline**.

| Need | Diagram |
|---|---|
| Which datasets a dataset or a column is derived from, through which jobs | Lineage diagram |
| Which data moves between the functions of a system, its stores and its external entities | DFD. See `data-flow-diagrams.md` |
| Structure of the stored data: entities, keys and cardinality | ERD. See `entity-relationship-diagrams.md` |
| Order of the tasks of a job, its branches, retries and failures | Flowchart. See `flow-diagrams.md` |
| Build, test and deployment of the code (a CI/CD pipeline) | Flowchart; what is deployed where, in `deployment-diagrams.md` |
| A program structured as filters and pipes | "Pipeline architecture" in `architecture-patterns.md` |

**Lineage is not a DFD.** In a DFD the processes are functions of one system, the flows are named after the data and two stores are never connected. In a lineage diagram the nodes are real tables, files or topics, the arrow means "is derived from", and one dataset can point to the next when the job needs no node.

**Lineage is not the task graph.** The control flow of a pipeline orders its tasks; the data flow extracts, transforms and loads [MS-1]. An Airflow Dag is concerned with the order in which the tasks run, not with what happens inside them [AIR-1]: `extract >> load` proves an order, not that data passes from one task to the other.

## Elements

| Element | Meaning | Mermaid [MER-1] |
|---|---|---|
| Dataset | A table, a view, a file or folder, a topic [OL-1] | `id[("schema.table")]` |
| Job | The process that reads and writes datasets: a task of an orchestrator, a model, a query [OL-1] | `id(["name"])` |
| Consumer | Dashboard, report, export or application that reads the last dataset | `id[/"name"/]` |
| Derivation | The dataset at the head is produced from the dataset at the tail | `-->` |
| Layer | Group of datasets of one stage: sources, staging, marts | `subgraph` |
| Column and its transformation, in column-level lineage | One node per column, inside the `subgraph` of its table. The label of the arrow says how the input column is used [OL-2] | `id["column"]` |

The table level shows datasets and jobs: it says that a dependency exists. The column level shows which input columns produce which output columns, and in what way [OL-2]. A direct transformation derives the output value from the input: as it is (identity), transformed, or aggregated. An indirect one only affects it: the column is used in a join, a filter, a grouping, a sort, a window or a condition [OL-2]. **Skill guideline:** draw the table level first, and the column level for one target table at a time. Never mix both levels in one diagram. At the column level, label each arrow with the transformation and write "(indirect)" on the indirect ones.

## Construction rules

**Sourced**

- A run is one occurrence of a job in time [OL-1]. Lineage declared at design time and lineage observed in runs are different things [OL-1]: say which one the diagram shows.
- In dbt, `ref()` is how one model references another, and dbt builds its dependency graph from those references [DBT-1]. Each `ref()` is an arrow.
- Say where the transformation runs: in a separate engine (ETL) or in the target store (ELT) [MS-1].

**Skill guideline**

- The arrow goes from the source to what is derived from it, in every diagram.
- Omit the job node when each job writes one dataset, as a dbt model does: the dataset stands for both. Draw the job when it reads or writes several datasets or when its schedule matters.
- Name each dataset as the code does, with its schema: `shop.orders`. Never copy hosts, accounts or credentials.
- Write the schedule in the job and the partition key in the dataset only when they answer the question. Data quality checks go in the evidence table.
- Bound the diagram: one target with what is upstream of it, or one source with what is downstream. With more than about fifteen nodes, split by layer and say what was left out.
- A table derived from its own rows has an arrow from its node to itself, labeled with the operation. A flow that configuration switches off stays in the diagram, with the setting in its label, such as "(off: `NIGHTLY_LOAD_ENABLED`)".

## Deriving the lineage from the code

This whole section is a **skill guideline**, except where indicated.

Choose the target dataset, or the source, and the level. Find the code that writes each dataset, then what that code reads, and repeat upstream until a source that the repository does not produce. Note the file and line of each read and each write.

| What to look for | What it represents |
|---|---|
| dbt: `ref()` [DBT-1] and `source()` in the SQL of a model | Arrow from the referenced model or source to this model |
| SQL: the target of `INSERT INTO … SELECT`, `CREATE TABLE … AS SELECT`, `MERGE` or a view, and the tables of its `FROM` and `JOIN` | Arrows from the tables that are read to the table that is written |
| Airflow: `outlets=[Asset(…)]` in a task [AIR-1]; the SQL, tables or paths in the arguments of each operator | Datasets that the task writes and reads |
| Airflow: `>>`, `set_downstream` [AIR-1] | Order of the tasks only. Not an arrow of lineage |
| Spark, pandas and similar: calls that read a table or a path, and calls that write one | Datasets read and written by the job |
| `schedule=` of a Dag [AIR-1], cron entries; partition clauses and incremental filters by date; tests, expectations and assertions on the data | Schedule of the job; partition of the dataset; quality checks, for the evidence table |
| Table names built from variables or configuration, dynamic SQL, `SELECT *`, user-defined functions | What cannot be resolved by reading. `SELECT *` hides the column level |

The repository shows only its own jobs: another team may write the same table. If the user can export the lineage that a tool recorded at run time, such as an OpenLineage backend [OL-1], it is stronger evidence than the code.

## Evidence and uncertainty

This whole section is a **skill guideline**.

- Accompany the diagram with a table: source, target, job, evidence (`file:line` of the read and of the write) and status: verified, inferred or unverified.
- Draw inferred derivations with a dashed line (`-.->`) and write "(inferred)" in the label.
- Do not invent the source of a dataset that no code in the repository writes: draw it as a source and say so. If the user asked only for the diagram, omit the table and mention only what is inferred or unverified.

## Writing it in Mermaid

Mermaid has no lineage diagram type; use `flowchart LR`. The rules of "Writing it in Mermaid" in `flow-diagrams.md` apply. These were checked with Mermaid 12.4.1:

- Add `look: classic` in the front matter when there are dashed arrows. With the default look, a dashed arrow that another arrow crosses can be drawn solid, **with no error**.
- In column-level lineage, give each column an identifier that includes its table: `o_id["order_id"]`. Two columns with the same identifier are one node: it is drawn in the first table only, and **it raises no error**.
- Do not use `sankey-beta` [MER-2]. It draws quantities, has no dashed line and no node for the job, and it adds up what enters a node: two inputs of 950 rows joined into 950 rows are drawn as 1900.

## Example

This pipeline is fictitious: in a real project, each solid arrow needs evidence.

```mermaid
---
title: "Orders pipeline: table-level lineage (current)"
config:
  look: classic
---
flowchart LR
    subgraph sources ["Sources"]
        shop_orders[("shop.orders<br/>PostgreSQL")]
        shop_payments[("shop.payments<br/>PostgreSQL")]
    end
    load(["load_shop<br/>Airflow, daily 02:00"])
    subgraph staging ["Staging"]
        stg_orders[("stg_orders")]
        stg_payments[("stg_payments")]
    end
    subgraph marts ["Marts"]
        fct_orders[("fct_orders<br/>partition: order_date")]
    end
    dash[/"Revenue dashboard"/]
    shop_orders --> load
    shop_payments --> load
    load --> stg_orders
    load --> stg_payments
    stg_orders --> fct_orders
    stg_payments --> fct_orders
    fct_orders -.->|"(inferred)"| dash
```

Legend: cylinder, dataset; rounded box, job with its schedule; slanted box, consumer; arrow, "is derived from", in the direction the data moves; dashed arrow, inferred. The mart is a dbt model, so it has no job node. The lineage was read in the code (design time), not observed in runs; the transformation runs in the warehouse (ELT). Column-level lineage of `fct_orders` (current):

```mermaid
flowchart LR
    subgraph stg_orders ["stg_orders"]
        o_id["order_id"]
        o_status["status"]
    end
    subgraph stg_payments ["stg_payments"]
        p_amount["amount"]
    end
    subgraph fct_orders ["fct_orders"]
        f_id["order_id"]
        f_total["total_paid"]
    end
    o_id -->|"identity"| f_id
    p_amount -->|"aggregation: SUM"| f_total
    o_status -->|"filter (indirect)"| f_total
```

## Generating the diagram with the script

`scripts/generate_model_diagram.py` draws the table-level or the column-level lineage from a JSON model that you write, as Mermaid (`.mmd`) and Markdown with a legend and a table of derivations with their status and evidence. It needs no Graphviz. It checks the model and draws it; it does not read the code.

```json
{
  "type": "lineage",
  "title": "Orders pipeline: table-level lineage (current)",
  "notes": ["Read in the code (design time), not observed in runs. The transformation runs in the warehouse (ELT)."],
  "elements": [
    {"id": "sources", "kind": "layer", "name": "Sources"},
    {"id": "shop_orders", "kind": "dataset", "parent": "sources", "name": "shop.orders", "detail": "PostgreSQL"},
    {"id": "shop_payments", "kind": "dataset", "parent": "sources", "name": "shop.payments", "detail": "PostgreSQL"},
    {"id": "load", "kind": "job", "name": "load_shop", "detail": "Airflow, daily 02:00"},
    {"id": "staging", "kind": "layer", "name": "Staging"},
    {"id": "stg_orders", "kind": "dataset", "parent": "staging", "name": "stg_orders"},
    {"id": "stg_payments", "kind": "dataset", "parent": "staging", "name": "stg_payments"},
    {"id": "marts", "kind": "layer", "name": "Marts"},
    {"id": "fct_orders", "kind": "dataset", "parent": "marts", "name": "fct_orders", "detail": "partition: order_date"},
    {"id": "dash", "kind": "consumer", "name": "Revenue dashboard"}
  ],
  "relationships": [
    {"from": "shop_orders", "to": "load", "status": "verified", "evidence": "dags/load_shop.py:12"},
    {"from": "shop_payments", "to": "load", "status": "verified", "evidence": "dags/load_shop.py:18"},
    {"from": "load", "to": "stg_orders", "status": "verified", "evidence": "dags/load_shop.py:24"},
    {"from": "load", "to": "stg_payments", "status": "verified", "evidence": "dags/load_shop.py:30"},
    {"from": "stg_orders", "to": "fct_orders", "status": "verified", "evidence": "models/marts/fct_orders.sql:8"},
    {"from": "stg_payments", "to": "fct_orders", "status": "verified", "evidence": "models/marts/fct_orders.sql:9"},
    {"from": "fct_orders", "to": "dash", "status": "inferred"}
  ]
}
```

```json
{
  "type": "column-lineage",
  "title": "Column-level lineage: fct_orders (current)",
  "elements": [
    {"id": "stg_orders", "kind": "table", "name": "stg_orders"},
    {"id": "o_id", "kind": "column", "parent": "stg_orders", "name": "order_id"},
    {"id": "o_status", "kind": "column", "parent": "stg_orders", "name": "status"},
    {"id": "stg_payments", "kind": "table", "name": "stg_payments"},
    {"id": "p_amount", "kind": "column", "parent": "stg_payments", "name": "amount"},
    {"id": "fct_orders", "kind": "table", "name": "fct_orders"},
    {"id": "f_id", "kind": "column", "parent": "fct_orders", "name": "order_id"},
    {"id": "f_total", "kind": "column", "parent": "fct_orders", "name": "total_paid"}
  ],
  "relationships": [
    {"from": "o_id", "to": "f_id", "label": "identity", "status": "verified", "evidence": "models/marts/fct_orders.sql:2"},
    {"from": "p_amount", "to": "f_total", "label": "aggregation: SUM", "status": "verified", "evidence": "models/marts/fct_orders.sql:3"},
    {"from": "o_status", "to": "f_total", "label": "filter (indirect)", "status": "verified", "evidence": "models/marts/fct_orders.sql:10"}
  ]
}
```

```bash
python "<skill>/scripts/generate_model_diagram.py" \
  --input ./lineage.json \
  --output ./lineage \
  --format md
```

The paths in the examples are fictitious.

- `type` is `lineage` or `column-lineage`. `type`, `title` and `elements` are required; `notes` is a list of sentences written under the legend of the `.md` file, such as where the lineage comes from.
- Each element has `id`, `kind` and `name`, and may have `parent`. The kinds of `lineage` are `dataset`, `job`, `consumer` and `layer`, which holds datasets and jobs; the first three take `detail` (a second line). Those of `column-lineage` are `table` and `column`, and a column requires its table as `parent`.
- Each relationship has `from`, `to`, `label` (optional in `lineage`; required in `column-lineage`, where it states the transformation), `status` (`verified`, `inferred` or `unverified`, which is the default) and `evidence`, required by `verified`. Any other status is written in the text and drawn dashed.
- The script rejects, with exit code 2 and no output, an arrow between two jobs, an arrow that starts at a consumer, an arrow to a layer or to a table, a layer or a table with nothing inside, a column outside a table, an arrow without a label in a `column-lineage`, an unknown or repeated key and a `verified` relationship without evidence. It warns above fifteen nodes in a `lineage`.
- More than 500 arrows or 50000 characters is exit code 1: split the model.
- **The script does not check whether the evidence is true**, or whether an arrow is a derivation and not an order of tasks. Review the model and look at the rendered diagram.
- `--format` chooses `mmd` or `md`. `--output` is relative to the current directory and defaults to `model-diagram`. `--lang` chooses the language of the fixed texts; the texts of the model are drawn as written.

## Common mistakes

- Copying the task graph of the orchestrator and calling it lineage.
- Mixing tables and columns in one diagram, or drawing a derivation from the names of two tables, without the code that writes one from the other.
- Presenting the lineage read in the code as what the runs do, or the reverse.

## Review checklist

- Does the title say which pipeline or dataset, which level, and whether it is the current or the proposed one? Does the diagram or its legend say whether the lineage comes from the code or from runs?
- Does every arrow go from a source to what is derived from it, and does none mean only "runs after"?
- Does every dataset have a job or code that writes it, or is it drawn as a source?
- Does each derivation have evidence of the read and of the write, or is it marked as inferred?
- Was it rendered and checked for dashed arrows drawn solid, missing columns and lost text?

## Sources

Checked against the original text on 2026-12-27.

- [OL-1] OpenLineage 1.56.0, "Object Model": https://openlineage.io/docs/spec/object-model/
- [OL-2] OpenLineage 1.56.0, "Column Level Lineage Dataset Facet": https://openlineage.io/docs/spec/facets/dataset-facets/column_lineage_facet/
- [DBT-1] dbt documentation, "About ref function": https://docs.getdbt.com/reference/dbt-jinja-functions/ref
- [AIR-1] Apache Airflow 3.4.1, "Dags": https://airflow.apache.org/docs/apache-airflow/stable/core-concepts/dags.html, and "Asset-Aware Scheduling": https://airflow.apache.org/docs/apache-airflow/stable/authoring-and-scheduling/asset-scheduling.html
- [MS-1] Microsoft, Azure Architecture Center, "Extract, transform, and load (ETL)", updated 2025-10-30: https://learn.microsoft.com/en-us/azure/architecture/data-guide/relational-data/etl
- [MER-1] Mermaid, flowcharts: https://mermaid.js.org/syntax/flowchart.html
- [MER-2] Mermaid, Sankey diagrams: https://mermaid.js.org/syntax/sankey.html

The two examples, the column drawn in one table only and the Sankey sum were rendered with Mermaid 12.4.1. The rows of the derivation table without a marker (SQL, Spark, pandas, partitions, tests) are a skill guideline and were not checked against the documentation of each tool.
