# BPMN diagrams

Use this reference to choose, build and review business process diagrams in BPMN notation. Sourced rules carry a marker such as [BPMN-1 §9.4]; the URLs are at the end. Those marked **Skill guideline** are the skill's own decisions, not part of a standard.

## Definition and purpose

BPMN (Business Process Model and Notation) is an OMG standard [BPMN-1], also published as ISO/IEC 19510:2013 [ISO-1]. Its goal is a notation that business analysts, the developers who implement the process and the business people who manage it can all read [BPMN-1 §1.1]. It also defines an XML format to exchange process definitions between tools [BPMN-1 §7.2].

A BPMN diagram answers which event starts the process, which events delay it and how it can end; which tasks are performed, in what order and by whom; where it splits into alternative or parallel paths and where they meet; and which messages it exchanges with other participants. It does not show the structure of the software, the data model or the states of an entity.

## Choosing the diagram

The table and the advice of this section are a **skill guideline**. Draw BPMN when the user asks for BPMN or for a business process diagram, or when the events and the messages between participants are the question. Otherwise a flowchart needs fewer symbols. Do not mix notations: a BPMN diagram has no start oval, no fork bar and no question inside the diamond.

| Need | Diagram |
|---|---|
| Steps, decisions and errors of one process, when no notation is requested | Flowchart. See `flow-diagrams.md` |
| A business process that business and technical readers share: its events, who performs each task and the messages exchanged with other participants | BPMN |
| The same behavior in UML: concurrent branches, partitions and object flow | Activity. See `activity-diagrams.md` |
| Situations of one entity (an order, a claim) and the events that change them | State machine. See `state-diagrams.md` |
| Messages between participants in one scenario, in order | Sequence. See `sequence-diagrams.md` |
| A business transaction across services with its compensations, or a process as events, commands and policies | Saga or event storming. See `event-driven-diagrams.md` |
| A process model that a BPMN tool imports or an engine executes | A BPMN XML file, not a drawing. See the next paragraph |

**Executable and interchangeable models.** A Mermaid block is a drawing. A BPMN model that a tool imports or an engine executes is an XML file with the root element `<bpmn:definitions>` [BPMN-1 §15.3.1]; the spec separates executable processes from those modeled only to document [BPMN-1 §7.2.1]. If the user needs that file, say that Mermaid does not serve and that the skill does not generate or validate BPMN XML. Offer the diagram with its evidence table as the input for a person to model it in a BPMN editor. If the repository already has `.bpmn` files, they are the model: draw from them, never replace them.

## Elements

The spec groups the elements by conformance class. The "Descriptive" class, for high-level modeling, has pools, lanes, tasks, sub-processes, start and end events, exclusive and parallel gateways, sequence flows and message flows; the "Analytic" class adds inclusive and event-based gateways and intermediate events [BPMN-1 §2.2]. This table has what the skill draws.

| Element | Meaning and BPMN notation [BPMN-1] | Mermaid [MER-1] |
|---|---|---|
| Start event | Where the process starts; no sequence flow enters it. Circle with a single thin line [§10.5.2] | `id(("Name"))` |
| Intermediate event | Something that happens between the start and the end: a message that is expected or sent, a delay. Circle with a double thin line [§10.5.4] | `id((("Name")))` |
| End event | Where the process ends; no sequence flow leaves it. Circle with a single thick line [§10.5.3] | `id(("Name"))` with the class `endEvent` of the example |
| Task | Work that is not broken down further. Rectangle with rounded corners [§10.3.3] | `id("Name")` |
| Exclusive gateway | Alternative paths: only one is taken. Diamond; the "X" marker is optional, but use it on all or on none [§10.6.2] | `id{"X"}` |
| Parallel gateway | Creates parallel paths without checking conditions; as a join, it waits for all the incoming flows. Diamond with a plus sign [§10.6.4] | `id{"+"}` |
| Inclusive gateway | All the conditions are evaluated and every true path is taken. Diamond with a circle [§10.6.3] | `id{"O"}` |
| Sequence flow | Order of the events, activities and gateways. Solid line with a solid arrowhead [§8.4.13] | `-->` |
| Message flow | Message between two participants. Dashed line with an open circle at the start and an open arrowhead [§9.4] | `-.->` with the name of the message |
| Pool | A participant of a collaboration: a company or a role such as buyer or seller. It may show its process or be a "black box" [§9.3] | See "Writing it in Mermaid" |
| Lane | Sub-partition of a process, used to organize and categorize the activities [§7.3.1][§9.3.2] | One top-level `subgraph` of `swimlane-beta` [MER-2] |

## Construction rules

**Sourced**

- A sequence flow can cross the lanes of a pool, but not the boundary of a pool. The interaction between pools is shown with message flows [BPMN-1 §9.3].
- A message flow connects two separate pools, never two objects of the same pool [BPMN-1 §9.4].
- A gateway does not represent work [BPMN-1 §10.6]. The check is a task; the gateway only routes its result.
- If no condition of an exclusive gateway is true and there is no default path, the process fails at run time [BPMN-1 §10.6.2]. Design an inclusive gateway so that at least one path is taken [BPMN-1 §10.6.3].
- Name a task with an object and a verb in the infinitive, and an event with an object and the state it has reached: "Invoice paid", not "Invoice processed". Name a lane after the role or the system that performs its tasks. Do not name parallel gateways or gateways that join. Avoid the names of classes, methods and technical services [CAM-1].
- Model from left to right. Use a gateway, not conditions on the flows that leave a task. Show the start and the end events. Split and join with two separate gateways, and pair them so that the reader sees where a block opens and closes [CAM-2].

**Skill guideline**

- One process per diagram, and one end event for each distinct result. Close a parallel split with a parallel join when what follows waits for all its branches; if nothing waits for them, let each branch end in its own end event, which BPMN admits [BPMN-1 §10.5.3], and do not draw a join. Close an exclusive split with an exclusive merge or with separate end events. A parallel join after an exclusive split waits for a path that never arrives.
- [CAM-1] asks for a question on the exclusive gateway. In Mermaid the diamond holds the marker, so write the conditions on the outgoing flows so that they read alone: "In stock", "Out of stock".
- Keep to the elements of the table. Leave out data objects, annotations, groups, compensation, transactions and choreographies unless the user asks for them. Draw another participant as a black-box pool unless its internal process is known and matters.

## Deriving the process from the code

This whole section is a **skill guideline**, except where indicated. Follow "Deriving the flow from the code" in `flow-diagrams.md`, and add this table.

| What to look for | What it represents |
|---|---|
| `.bpmn` files, whose root element is `<bpmn:definitions>` [BPMN-1 §15.3.1]: `startEvent`, `userTask`, `serviceTask`, `exclusiveGateway`, `parallelGateway`, `sequenceFlow`, `lane`, `participant`, `messageFlow` [BPMN-1 §2.2] | The process itself. Copy its names; do not rename or regroup |
| A workflow written as code for a workflow engine, such as a Temporal Workflow Definition [TEM-1], or a saga or an orchestrator class (for the saga, see `event-driven-diagrams.md`) | A process that exists only as code. The activities it calls are the tasks; its conditions, the gateways; its timers and waits, the intermediate events |
| A queue of human tasks: a table with an assignee or a role and a status, approval endpoints, inbox screens | User tasks, and the lane of each role |
| Scheduled jobs, message consumers, webhooks; timeouts, reminders, escalations | Start events by time or by message; intermediate events with a time |
| Calls to the API of another organization, emails and notifications | Message flows to another pool |
| The status column or enum of an entity | A hint of the tasks that change it. The states themselves go in a state machine diagram |

A `.bpmn` file says what was modeled; the engine may run another version. Check which file is deployed. When the process is only code, the diagram is a reconstruction: say so in the title or below it. The role that performs a task is a claim too: cite the permission check, the queue or the assignment rule.

## Evidence and uncertainty

This whole section is a **skill guideline**.

- Accompany the diagram with a table: element, type (user task, service task, timer event), evidence (`file:symbol` or the `id` in the `.bpmn` file) and status: verified, inferred or unverified.
- Write "(inferred)" in the label of an inferred flow. Do not use a dashed line for that: here the dashed line is the message flow.
- If the code does not handle a case, do not invent the path: state it outside the diagram. Say in the title whether the process is the current or the proposed one. If the user asked only for the diagram, omit the table and mention only what is inferred or unverified.

## Writing it in Mermaid

Mermaid has no BPMN diagram type: it is not in the list of its documentation [MER-1], and `bpmn` raises "No diagram type detected". The rules of "Writing it in Mermaid" in `flow-diagrams.md` apply. These were checked with Mermaid 12.4.1:

- One pool with lanes: `swimlane-beta LR` with one top-level `subgraph` per lane [MER-2]. The border and the name of the pool are lost: name the pool in the title. Draw another participant as one more lane, named "(separate pool)", with a single rectangle in it; an empty `subgraph` is drawn out of place, over another lane, **with no error** (in a `flowchart` it loses its border).
- Two pools that both show their process: `flowchart LR` with one `subgraph` per pool and a nested `subgraph` per lane. The lanes are boxes, not bands.
- With `swimlane-beta LR`, the arrow of a loop can end in empty space beside its target, **with no error**. Look at the end of every loop; if an arrow ends in the air, try `swimlane-beta TD`, reorder the edges and render again.
- Write the title above the block. A front matter `title` in `swimlane-beta` is drawn over the diagram, **with no error**.
- Add `look: classic` in the front matter. With the default look, a message flow of a `flowchart` that another arrow crosses can be drawn solid, **with no error**: it then reads as a sequence flow that crosses a pool, which BPMN forbids.
- The marker of a gateway is drawn very small. Add the class `gateway` of the example.
- The open circle and the open arrowhead of the message flow are lost: `a o-.-> b` draws no circle and raises no error. The icons of events and tasks (envelope, clock, person, gear) are lost. Put the trigger in the name of the event ("24 h elapsed") and the type of each task in the evidence table. An event cannot be attached to the border of a task: draw it after the task and say in the label that it interrupts it.
- Mermaid 12.4.1 contains node shapes named `bpmn-start`, `bpmn-gateway` and similar. They are not in its documentation, and an `icon` on them is drawn as a question mark with no error. Do not use them.

## Example

Online store, order fulfilment: current process. This system is fictitious: in a real project, each task and flow needs evidence.

```mermaid
---
config:
  look: classic
---
swimlane-beta LR
    subgraph buyer ["Customer (separate pool)"]
        customer["Customer"]
    end
    subgraph sales ["Sales"]
        received(("Order<br/>received"))
        check("Check stock")
        stock{"X"}
        reject("Reject order")
        rejected(("Order<br/>rejected"))
    end
    subgraph warehouse ["Warehouse"]
        split{"+"}
        pack("Pack items")
        join{"+"}
        ship("Ship order")
        shipped(("Order<br/>shipped"))
    end
    subgraph finance ["Finance"]
        charge("Charge payment")
    end
    received --> check --> stock
    stock -->|"In stock"| split
    stock -->|"Out of stock"| reject --> rejected
    split --> pack --> join
    split --> charge --> join
    join --> ship --> shipped
    customer -.->|"Order"| received
    reject -.->|"Rejection notice"| customer
    ship -.->|"Shipping notice (inferred)"| customer
    classDef gateway font-size:22px,font-weight:bold
    classDef endEvent stroke-width:4px
    class stock,split,join gateway
    class rejected,shipped endEvent
```

Legend: thin circle, start event; thick circle, end event; rounded rectangle, task; diamond with X, exclusive gateway; diamond with +, parallel gateway; solid arrow, sequence flow; dashed arrow, message flow; band, lane or separate pool.

## Common mistakes

- Drawing a sequence flow between two pools, or a message flow inside one.
- Putting the work in the gateway ("Check stock?") instead of in a task before it.
- Joining with a parallel gateway the paths that an exclusive gateway opened.
- Presenting a Mermaid drawing as a BPMN model that a tool can import, or the process of a `.bpmn` file as the current one without checking what is deployed.

## Review checklist

- Does the title say which process it is, of which participant, and whether it is the current or the proposed one?
- Is there a start event, and an end event for each result? Does every sequence flow stay inside its pool, and does every message flow join two pools?
- Does each exclusive gateway cover every case, and is each parallel split closed by a parallel join, or does each of its branches reach its own end event?
- Is each task named with an object and a verb, and each event with a state? Does each task, lane and message have evidence or is it marked as inferred?
- Was it rendered and checked for message flows drawn solid, a title over the lanes, loop arrows that end in empty space and lost text?

## Sources

Checked against the original text on 2026-12-27.

- [BPMN-1] OMG, *Business Process Model and Notation (BPMN)*, version 2.0.2, formal/2013-12-09: https://www.omg.org/spec/BPMN/2.0.2/PDF. The site rejected the automated download; the copy of 2026-11-13 at https://web.archive.org/web/20261113023958/https://www.omg.org/spec/BPMN/2.0.2/PDF was read. The figures were not: the notation comes from the sentences of the text.
- [ISO-1] ISO/IEC 19510:2013, catalogue page only; it says the standard is identical to OMG BPMN 2.0.1 and was confirmed in 2022. Read in the copy of 2026-11-18 at web.archive.org: https://www.iso.org/standard/62652.html
- [CAM-1] Camunda 8.10 documentation, "Naming BPMN elements". A vendor's guide, not a standard: https://docs.camunda.io/docs/components/best-practices/modeling/naming-bpmn-elements/
- [CAM-2] Camunda 8.10 documentation, "Creating readable process models". A vendor's guide, not a standard: https://docs.camunda.io/docs/components/best-practices/modeling/creating-readable-process-models/
- [TEM-1] Temporal documentation, "Workflow Definition": https://docs.temporal.io/workflow-definition
- [MER-1] Mermaid, flowcharts: https://mermaid.js.org/syntax/flowchart.html
- [MER-2] Mermaid, swimlanes: https://mermaid.js.org/syntax/swimlanes.html

The missing diagram type, the shapes, the gateway marker, the title over the lanes, the message flow drawn solid, `o-.->`, the empty subgraph, the `bpmn-*` shapes, the loop arrow that ends in empty space and the example were rendered with Mermaid 12.4.1. The message flow drawn solid was reproduced in a `flowchart`, not in `swimlane-beta`. The derivation table, except its first row, is a skill guideline and was not checked against the documentation of each engine.
