# Flowcharts

Use this reference to choose, build and review flowcharts. Sourced rules carry a marker such as [ISO-1]; the URLs are at the end. Those marked **Skill guideline** are the skill's own decisions, not part of a standard.

## Definition and purpose

A flowchart represents a process or algorithm: it shows the steps and their order with symbols connected by arrows [WIKI-1].

It answers these questions:

- What starts the process and how can it end?
- Which steps run and in what order?
- Which condition decides each path?
- What happens when something fails?

It does not show the structure of the system, the messages between participants or the deployment well. It does not suit recursion either [WIKI-1].

## Choosing the diagram

| Need | Diagram |
|---|---|
| Steps, conditions and results of a process | Flowchart |
| The same steps, with who is responsible for each one | Flowchart with swimlanes, also called *cross-functional* [WIKI-1] |
| Concurrent branches that are synchronized, or objects passed between steps, in UML notation | Activity. See `activity-diagrams.md` |
| A business process in BPMN notation: events, lanes and messages between participants | BPMN. See `bpmn-diagrams.md` |
| Who calls whom and in what order | Sequence. See `sequence-diagrams.md` |
| Situations an entity goes through and what changes them | State machine. See `state-diagrams.md` |
| Which data moves between processes, data stores and entities | Data flow diagram (DFD). See `data-flow-diagrams.md` |
| Which datasets a table is derived from in a data pipeline | Data lineage diagram. See `data-pipeline-diagrams.md` |
| Who uses the system and for what | Use cases. See `use-case-diagrams.md` |
| Which screens exist and how the user moves between them | Site map or navigation diagram. See `navigation-diagrams.md` |
| An overview of topics, without order | Mind map. See `mind-maps.md` |
| A plain sequence of steps, with no decisions | Basic flow map. See "Basic flow map" below |

**A flowchart and a DFD are not the same.** A DFD has no control flow: it shows no decisions or loops [WIKI-2]. In a flowchart, the arrow indicates which step comes next; in a DFD, which data moves. Do not mix both meanings.

If the request says only "flow", use a flowchart when the question is what happens and under which condition. Use a sequence diagram (`sequence-diagrams.md`) when the communication between participants matters. **Skill guideline.**

### Basic flow map

A flow map shows events as a sequence [HYERLE-1]. It comes from Thinking Maps, a set of teaching diagrams, not from a software standard. **Skill guideline:** draw it as a `flowchart LR` with only steps and arrows, and say in the title that it shows only the main path. As soon as a condition, a loop or a failure matters, use a full flowchart; the rule against showing only the successful case applies there, not here.

```mermaid
---
title: "Order shipping: main path only"
---
flowchart LR
    Receive["Receive the order"] --> Charge["Charge the payment"] --> Pack["Pack the items"] --> Ship["Ship the package"]
```

Rendered with Mermaid 12.4.1.

## Symbols

ISO 5807 defines symbols and conventions for data, program and system flowcharts [ISO-1]. These are the usual shapes and their equivalent in Mermaid:

| Meaning | Usual shape [WIKI-1] | Mermaid [MER-1] |
|---|---|---|
| Start or end | Oval or rectangle with rounded ends | `id(["Text"])` |
| Step | Rectangle | `id["Text"]` |
| Decision | Rhombus | `id{"Question?"}` |
| Input or output | Parallelogram | `id[/"Text"/]` |
| Process defined elsewhere | Rectangle with double side borders | `id[["Text"]]` |
| Data store | Cylinder | `id[("Text")]` |
| Parallel split or join | Bar | `id@{ shape: fork }` |
| Order of execution | Arrow | `-->` |

The `fork` shape needs Mermaid 11.3.0 or later [MER-1].

Use only the shapes the reader needs. Start, step and decision are enough in most cases. **Skill guideline.**

## Construction rules

**Sourced**

- Choose a level of detail that lets the reader understand the parts and their relationship as a whole. The usual approach is an overview and, below it, more detailed views of one or more parts [ISO-1].
- Use unambiguous names, without abbreviations if possible and identical throughout the documentation [ISO-1].
- Draw from top to bottom or from left to right [WIKI-1].
- In parallel processes, mark where they split and where they join. The join waits for all of them to finish [WIKI-1].

**Skill guideline**

- A single process per diagram, with a start that names the event that triggers it.
- One end for each distinct result, with its name: "Order confirmed", not "End".
- Steps with a verb and an object: "Request the charge".
- Decisions written as a question. All their exits carry a label and do not overlap.
- Error, rejection and timeout paths are included, not only the successful case.
- Each loop shows its exit condition. If there is a maximum number of retries, it is stated.
- The same level of detail in all steps. Do not mix "Process the order" with "Increment `i`".
- With more than about fifteen nodes, extract a part into another diagram and represent it with the shape for a process defined elsewhere.

## Deriving the flow from the code

This whole section is a **skill guideline**, except where indicated.

1. Choose a specific entry point: route, command, message consumer or scheduled task.
2. Follow the calls to each result. Read the code; do not deduce steps from the name of a function.
3. Turn the conditions that change the business result into decisions. Omit those that only affect logging or formatting.
4. Look for early exits and failures.
5. Note the file and symbol of each decision.
6. Check the paths against the existing tests.
7. Mark what you cannot confirm.

| What to look for | What it represents |
|---|---|
| `if`, `match`, `switch`, *guards*, validations | Decision |
| Early `return`, `raise`, `throw` | End or error path |
| `try`/`except`, `catch` | Failure exit of the protected step |
| Loops and retry policies | Loop with an exit condition |
| Timeout, cancellation | No-response path |
| Transactions | Steps that are committed or rolled back together |
| Publishing to queues, background tasks | The flow continues in another process; state where |
| *Middleware*, decorators, *feature flags* | Steps or decisions that are not visible in the main function |

The diagram is a summary, not a copy of the code. A control flow graph does represent the instructions and control transfers of a module [NIST-1]. Do not present the diagram as if it had that accuracy.

Cyclomatic complexity helps to decide whether to split. McCabe proposed a limit of 10 per module, and limits of up to 15 have also been used successfully. NIST reserves limits above 10 for projects with advantages such as experienced staff and a complete test plan [NIST-1]. It is a limit for code, not for diagrams: take it only as a signal.

## Evidence and uncertainty

- Accompany the diagram with a table: decision or step, evidence (`file:symbol`) and status: verified, inferred or unverified.
- Draw inferred paths with a dashed line (`-.->`) and write "(inferred)" in the label.
- If the code does not handle a case, do not invent the path. State it outside the diagram, for example: "No handling was found for the timeout".
- Distinguish the current process from the proposed one in the title.

If the user asked only for the diagram, omit the table and mention only what is inferred or unverified.

## Writing it in Mermaid

- Put all texts in double quotes. This avoids errors with parentheses and other characters [MER-1].
- With Mermaid 12.4.1 and its default look, a dashed arrow (`-.->`) that another arrow crosses can be drawn solid, **with no error**, so an inferred path looks confirmed. If a dashed arrow is crossed, add `look: classic` under `config` in the front matter and check the rendered image.
- Do not use lowercase `end` as an identifier: it closes a subgraph [MER-1] and produces a syntax error.
- Leave a space after the link. `A---oB` and `A---xB` draw a circle or a cross at the end [MER-1] and raise no error.
- Encode conflicting characters as `#35;` [MER-1]. Do not use the HTML form `&#35;`: the `&` stays visible.
- For swimlanes, start with `swimlane-beta` and use one top-level `subgraph` per responsible party [MER-2]. `swimlane-beta` needs Mermaid 11.16.0 or later; the word `swimlane` only exists since version 13 [MER-2]. If the viewer does not support it, use `flowchart` with the same subgraphs: if their nodes connect to the outside, Mermaid ignores the subgraph's own direction [MER-1]. Do not use a front matter `title` with `swimlane-beta`: Mermaid 12.4.1 draws it over the lane names. Write the title above the block.

## Example

```mermaid
---
title: "Order checkout: current process"
---
flowchart TD
    Start(["Buyer confirms the order"]) --> Stock{"Is there stock?"}
    Stock -->|"No"| NoStock(["Order rejected: out of stock"])
    Stock -->|"Yes"| Charge["Request the charge"]
    Charge --> Paid{"Charge result?"}
    Paid -->|"Approved"| Save["Save the order"]
    Paid -->|"Declined"| Failed(["Order rejected: payment failed"])
    Paid -.->|"No response (inferred)"| Review(["Charge to review"])
    Save --> Done(["Order confirmed"])
```

## Common mistakes

- Showing only the successful case.
- Leaving a decision with a single exit or with unlabeled exits.
- Leaving steps without an exit that are not an end.
- Using a rhombus for an action or a rectangle for a question.
- Copying every line of code as a step.
- Drawing components or services as if they were steps.
- Mixing order of execution and data movement in the arrows.
- Presenting a desired process as if it were the current one.

## Review checklist

- Does the title say which process it is and whether it is the current or the proposed one?
- Is there a clear start and an end for each result?
- Is each decision a question with all its exits labeled?
- Do all paths reach an end?
- Do the failures handled by the code appear?
- Do the loops have an exit condition?
- Do the steps have the same level of detail?
- Does each decision have evidence or is it marked as inferred?
- Was the diagram rendered and checked for missing text?

## Sources

Checked against the original text on 2026-12-27.

- [ISO-1] ISO 5807:1985. Only the preview was consulted: introduction, scope and first definitions. The symbol shapes come from [WIKI-1]: https://www.vde-verlag.de/iec-normen/preview-pdf/info_iso5807%7Bed1.0%7Den.pdf
- [NIST-1] NIST SP 500-235, *Structured Testing*, 1996: https://nvlpubs.nist.gov/nistpubs/Legacy/SP/nistspecialpublication500-235.pdf
- [WIKI-1] Secondary source: https://en.wikipedia.org/wiki/Flowchart
- [WIKI-2] Secondary source: https://en.wikipedia.org/wiki/Data-flow_diagram
- [MER-1] Mermaid, flowcharts: https://mermaid.js.org/syntax/flowchart.html
- [MER-2] Mermaid, swimlanes: https://mermaid.js.org/syntax/swimlanes.html
- [HYERLE-1] David Hyerle, "Thinking Maps: Seeing Is Understanding", ASCD, 1995-12-01: https://ascd.org/el/articles/thinking-maps-seeing-is-understanding

The behavior of `end`, `A---oB`, `&#35;`, the quotes, the subgraph direction, `swimlane-beta`, the `fork` shape and the crossed dashed arrow was checked with Mermaid 12.4.1.
