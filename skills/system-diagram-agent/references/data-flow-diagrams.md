# Data flow diagrams

Use this reference to choose, build and review data flow diagrams (DFD). Sourced rules carry a marker such as [YOU-1]; the URLs are at the end. Those marked **Skill guideline** are the skill's own decisions, not part of a standard.

## Definition and purpose

A DFD pictures a system as a network of processes connected by flows and stores of data [YOU-1]. It shows how data moves between the external entities, the processes and the data stores [DFD-2].

It answers these questions:

- Which data enters the system, and from whom?
- Which process transforms each piece of data, and into what?
- Where is data kept, and which processes read or write it?
- Which data leaves the system, and to whom?

It has no control flow: no decision rules and no loops [WIKI-2]. It does not say whether a process asks for its input or simply receives it; such procedural details belong in a flowchart (`flow-diagrams.md`) [YOU-1]. It hides when, how often and in what volume the data flows [DFD-1]. The processes are asynchronous, and their numbers do not imply an order of execution [YOU-1].

## Choosing the diagram

| Need | Diagram |
|---|---|
| Which data moves between processes, data stores and external entities | DFD |
| The whole system as one process, with its external entities | DFD context diagram. See `context-diagrams.md` |
| Steps, decisions and errors of a process | Flowchart. See `flow-diagrams.md` |
| Who calls whom and in what order | Sequence. See `sequence-diagrams.md` |
| Applications and data stores, with their technology | C4 containers. See `c4-diagrams.md` |
| Structure of the stored data: entities, keys and cardinality | ERD. See `entity-relationship-diagrams.md` |
| Which tables or columns a dataset is derived from, through which jobs of a data pipeline | Data lineage diagram. See `data-pipeline-diagrams.md` |
| Threats to the data that crosses a trust boundary | DFD with trust boundaries. See `threat-model-diagrams.md` |

**Skill guideline:** a process is a function of the system, not a service or a deployable unit. If the nodes are applications, draw containers.

## Elements

Two notations are common. The difference between the process shapes is purely cosmetic; what matters is to use the same shape for every process [YOU-1].

| Element | Meaning | Yourdon/DeMarco [YOU-1] | Gane-Sarson [DFD-2] | Mermaid [MER-1] |
|---|---|---|---|---|
| Process | Transforms inputs into outputs [YOU-1] | Circle, also called bubble | Rectangle with rounded corners, with the number above the name | `id(("1<br/>Name"))` |
| Data flow | Data in motion [YOU-1]; the arrow shows the direction [WIKI-2] | Named arrow | Named arrow | `-->` with a label |
| Data store | Data at rest [YOU-1] | Two parallel lines | Rectangle with an identifier such as D1 on its left | `id["Name"]` and, on another line, `id@{ shape: datastore }` |
| External entity, also called terminator, source or sink | Person, organization or system outside the system that communicates with it [YOU-1][DFD-2] | Rectangle | Rectangle | `id["Name"]` |

**Skill guideline:** in Mermaid, use the Yourdon/DeMarco shapes. A circle and a rectangle are easy to tell apart, and Mermaid has a shape for the parallel lines.

## Levels

- **Context diagram:** one process for the whole system. Its rules, and the ambiguous name of the levels, are in "DFD context diagram" in `context-diagrams.md`.
- **Level 0**, which Yourdon calls "Figure 0": the major processes, data flows and data stores of the system [DFD-1][YOU-1].
- **Lower levels:** one diagram for each process that needs detail. The processes inside process 2 are numbered 2.1, 2.2 and so on, and the diagram takes the number and the name of its parent [YOU-1].
- **Balancing:** the flows that enter and leave a process must correspond to the flows that enter and leave the diagram that describes it [YOU-1][DFD-1].
- Show a store at the highest level where two or more processes share it, and again in every lower diagram of those processes. A store used inside a single process appears only in the lower diagram [YOU-1].
- Some processes may need more levels than others [YOU-1]. Decompose only as far as needed to understand the functions and the flows [DFD-1].

## Construction rules

**Sourced**

- Every flow has a process on at least one end [WIKI-2][DFD-2]. Data does not move directly between two stores, between an external entity and a store, or between two external entities [DFD-1]. Relationships between external entities are not shown [YOU-1].
- A process with outputs and no input would make data from nothing: a "miracle" [DFD-1], or "spontaneous generation" [YOU-1]. A process with inputs and no output is a "black hole" [DFD-1][YOU-1]. Both usually mean a missing flow.
- Be wary of a store that is only read or only written [YOU-1]. The missing flow may be in another diagram of the same system [WIKI-2].
- A flow has one direction. A read followed by an update is drawn as two arrows, because they happen at different times. A flow cannot return directly to the process it leaves [DFD-1].
- The outputs of a process differ from its inputs [DFD-1]. The same value under another name is another flow: a phone number enters a validation and a valid phone number leaves it [YOU-1].
- Name each process with a verb and an object, and each flow, store and external entity with a noun [DFD-1][DFD-2]. A store usually takes the plural of what it holds [YOU-1].
- An unnamed flow or process is a warning: it may hide unrelated data packed together, or a flowchart disguised as a DFD [YOU-1].
- Number the processes, so that they can be referenced and decomposed, and keep about half a dozen per diagram [YOU-1]. Other sources say about seven [DFD-1] or a maximum of six to nine and a minimum of three [WIKI-2]. The context diagram is the exception.

**Skill guideline**

- One system and one level per diagram. The title states the level and whether it is the current or the proposed system.
- Name every flow, in the context diagram too, although Yourdon accepts unnamed flows to and from a store [YOU-1] and Wikipedia accepts them when the information is obvious [WIKI-2].
- Yourdon admits a store that an external entity reads or writes directly [YOU-1]. Follow the stricter rule above and draw the process that moves the data.
- Wikipedia accepts a two-headed arrow for a question and its answer [WIKI-2]. Draw two named flows: the data is different.
- A client that uploads or downloads with a signed URL talks to the storage directly: draw the storage service as a process, with the bucket as its data store. In a threat model that process has its own trust boundary (`threat-model-diagrams.md`).
- With too many flows to read, group related processes into one and detail it in a lower level.
- Do not draw decisions. If a process produces different data depending on the outcome, draw one named flow per outcome.
- Draw a queue or a topic that the system owns as a data store: like a store, it lets two processes work at their own pace [DFD-1].

## Deriving the DFD from the code

This whole section is a **skill guideline**.

1. Set the boundary and the external entities with "Deriving the context from the code" in `context-diagrams.md`.
2. List the entry points: routes, message consumers, scheduled tasks and commands. Group them into processes by what they do to the data. At level 0, a process is a major function, not an endpoint.
3. Follow each process in the code to every read and every write. Do not deduce a flow from the name of a function.
4. Name each flow after the data it carries: the request or event schema, the object that is saved, the fields that are read.
5. Check the inputs and outputs of each process and the readers and writers of each store. A gap is either code you have not read or a finding: report it and do not fill it.
6. Note the file and symbol of each flow, and check the balancing against the level above.

| What to look for | What it represents |
|---|---|
| Route handlers, consumers, scheduled tasks, commands | Processes, grouped by function |
| Tables, collections, files, buckets, caches | Data stores |
| Queues and topics that the system owns | Data store between the process that publishes and the one that consumes |
| `INSERT`, `UPDATE`, `DELETE`, `save`, `put`, publishing | Flow from the process to the store |
| `SELECT`, `find`, `get`, consuming | Flow from the store to the process |
| Request and response schemas, DTOs, event payloads | Name and content of the flows |
| Lazy loading, cache decorators, database triggers | Reads and writes that the main function does not show |

The repository does not show who else reads or writes a shared database, a bucket or a topic. Ask, or declare it as a limitation. Name the kind of data, such as "Card token"; never copy values, hosts or credentials.

## Evidence and uncertainty

- Accompany the diagram with a table: flow, source, target, evidence (`file:symbol`) and status: verified, inferred or unverified.
- Draw inferred flows with a dashed line (`-.->`) and write "(inferred)" in the label.
- Do not invent a flow to make a process or a level balance. State the gap outside the diagram.
- If the user asked only for the diagram, omit the table and mention only what is inferred or unverified.

## Writing it in Mermaid

- Mermaid has no DFD diagram type; use `flowchart`. Its `datastore` shape is described as "Data flow diagram data store" [MER-1].
- Shapes set by name, such as `datastore`, exist since Mermaid 11.3.0 [MER-1]. For an older viewer, use the cylinder `id[("Name")]` and explain it in the legend.
- Set the text with `id["…"]` and the shape on another line. A `label` inside `@{ }` is read as Markdown: `**x**` becomes bold and loses the asterisks, **with no error**.
- Put all texts in double quotes. The rules of "Writing it in Mermaid" in `flow-diagrams.md` also apply here.
- A circle grows with its text. Write the number on the first line, then `<br/>` and a short name.
- Write two opposite flows as two statements; Mermaid draws two arrows, each with its label. `A <-->|"Text"| B` draws a single two-headed arrow with one label and raises no error.
- In `flowchart`, a crossed dashed arrow can be drawn solid with no error: see "Writing it in Mermaid" in `flow-diagrams.md`.

## Example

This system is fictitious: in a real project, each solid arrow needs evidence.

```mermaid
---
title: "Level 0 DFD: Store (current)"
---
flowchart LR
    buyer["Buyer"]
    payments["Payment gateway"]
    p1(("1<br/>Take order"))
    p2(("2<br/>Charge order"))
    p3(("3<br/>Confirm order"))
    orders["Orders"]
    orders@{ shape: datastore }
    buyer -->|"Order details"| p1
    p1 -->|"Pending order"| orders
    orders -->|"Amount due"| p2
    p2 -->|"Charge request"| payments
    payments -->|"Charge result"| p2
    p2 -->|"Payment status"| orders
    orders -->|"Paid order"| p3
    p3 -.->|"Order confirmation (inferred)"| buyer
```

Legend: circle, process; parallel lines, data store; rectangle, external entity; arrow, named data in the direction it moves; dashed arrow, inferred flow.

## Generating the diagram with the script

`scripts/generate_model_diagram.py` draws the data flow diagram from a JSON model that you write, as Mermaid (`.mmd`) and Markdown with a legend and a table of flows with their status and evidence. It needs no Graphviz. It checks the model and draws it; it does not read the code.

```json
{
  "type": "dfd",
  "title": "Level 0 DFD: Store (current)",
  "elements": [
    {"id": "buyer", "kind": "external", "name": "Buyer"},
    {"id": "payments", "kind": "external", "name": "Payment gateway"},
    {"id": "p1", "kind": "process", "name": "Take order", "number": "1"},
    {"id": "p2", "kind": "process", "name": "Charge order", "number": "2"},
    {"id": "p3", "kind": "process", "name": "Confirm order", "number": "3"},
    {"id": "orders", "kind": "store", "name": "Orders"}
  ],
  "relationships": [
    {"from": "buyer", "to": "p1", "label": "Order details", "status": "verified", "evidence": "orders/routes.py:create_order"},
    {"from": "p1", "to": "orders", "label": "Pending order", "status": "verified", "evidence": "orders/service.py:save_order"},
    {"from": "orders", "to": "p2", "label": "Amount due", "status": "verified", "evidence": "billing/charge.py:load_order"},
    {"from": "p2", "to": "payments", "label": "Charge request", "status": "verified", "evidence": "billing/client.py:charge"},
    {"from": "payments", "to": "p2", "label": "Charge result", "status": "verified", "evidence": "billing/client.py:charge"},
    {"from": "p2", "to": "orders", "label": "Payment status", "status": "verified", "evidence": "billing/charge.py:mark_paid"},
    {"from": "orders", "to": "p3", "label": "Paid order", "status": "verified", "evidence": "mail/confirm.py:load_order"},
    {"from": "p3", "to": "buyer", "label": "Order confirmation", "status": "inferred"}
  ]
}
```

```bash
python "<skill>/scripts/generate_model_diagram.py" \
  --input ./dfd.json \
  --output ./dfd \
  --format md
```

The paths in the example are fictitious.

- `type` is `dfd`. `type`, `title` and `elements` are required; `notes` is a list of sentences that are written under the legend of the `.md` file.
- Each element has `id`, `kind` (`process`, `store` or `external`) and `name`. A process also has `number`, as a string of digits that can be separated by dots, such as `"2"` or `"2.1"`. Elements have no status or evidence: the evidence belongs to the flows.
- Each relationship has `from`, `to` and `label`. `status` accepts `verified`, `inferred` and `unverified`, which is the default. `verified` requires `evidence`. Any other status is drawn dashed and written in the label.
- The script rejects, with exit code 2 and no output, a flow without a process on either end, a flow that returns to the process it leaves, a missing, malformed or repeated process number, a flow without a label, an unknown or repeated key and a `verified` flow without evidence.
- It warns on stderr, and still draws, about a process without an input or an output, a store that is only written or only read, an external entity without a flow, and more than nine processes. A warning means a missing flow or one that is in another diagram: do not invent it.
- More than 500 flows or 50000 characters is exit code 1: split the model.
- **The script does not check whether the evidence is true**, or whether the names are well chosen. Review the model and look at the rendered diagram.
- `--format` chooses `mmd` or `md`. `--output` is relative to the current directory and defaults to `model-diagram`. `--lang` chooses the language of the fixed texts; the texts of the model are drawn as written.

## Common mistakes

- Drawing decisions, loops or the order of the steps: that is a flowchart (`flow-diagrams.md`).
- Leaving a process with only inputs or only outputs.
- Connecting two stores, two external entities, or an external entity and a store.
- Naming a flow with a verb ("Send order") or a process with a noun ("Orders").
- Drawing services, containers or classes as processes.
- Adding or losing a flow of the parent process when decomposing it.
- Presenting it as a threat model without trust boundaries.

## Review checklist

- Does the title state the level and whether the system is the current or the proposed one?
- Does every flow touch a process and carry a noun as its name?
- Does every process have at least one input and one output, and a verb with an object as its name?
- Does every store have a reader and a writer, here or in another diagram that is named?
- Are there no decisions, loops or arrows that only mean "next step"?
- Do the flows of each diagram match those of its parent process?
- Are there about half a dozen processes or fewer?
- Does each flow have evidence or is it marked as inferred?
- Was the diagram rendered and checked for missing text?

## Sources

Checked against the original text on 2026-12-27.

- [YOU-1] Edward Yourdon, *Just Enough Structured Analysis*, chapter 9, "Dataflow Diagrams". Archived copy; the original site no longer serves it: http://web.archive.org/web/20160117123045/http://yourdon.com/strucanalysis/wiki/index.php?title=Chapter_9
- [DFD-1] Teaching material from King Saud University. The diagramming rules are images on slides 19 to 22: https://faculty.ksu.edu.sa/sites/default/files/3_-_struct_analys_fnctnal_design-of-iis_-_p2_-_dfd_ams_feb20_19_-_ii.pdf
- [DFD-2] Article on formal consistency rules between DFDs; its Table 1 shows the Gane-Sarson symbols: https://arxiv.org/pdf/1011.0278
- [WIKI-2] Secondary source: https://en.wikipedia.org/wiki/Data-flow_diagram
- [MER-1] Mermaid, flowcharts: https://mermaid.js.org/syntax/flowchart.html

The shapes, the two opposite flows, `<-->`, the `label` read as Markdown and the example were rendered with Mermaid 12.4.1. The cylinder fallback was not tried in a viewer older than 11.3.0.
