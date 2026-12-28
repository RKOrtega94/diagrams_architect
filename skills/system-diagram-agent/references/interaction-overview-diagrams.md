# Interaction overview diagrams

Use this reference to choose, build and review UML interaction overview diagrams. Sourced rules carry a marker such as [UML-1 §17.10]; the URLs are at the end. Those marked **Skill guideline** are the skill's own decisions, not part of a standard.

## Definition and purpose

An interaction overview diagram gives an overview of the flow of control between interactions. Its nodes are interactions or uses of interactions; lifelines and messages do not appear at this level [UML-1 §17.10]. It borrows the notation of the activity diagram, but UML warns that the semantics differ and that it must not be read as an activity diagram [UML-1 §17.1.4].

## Choosing the diagram

This section is a **skill guideline**. A sequence diagram is almost always enough: draw one with `alt`, `opt` and `loop`, and split it only when it grows. See `sequence-diagrams.md`.

| Need | Diagram |
|---|---|
| The messages of one scenario | Sequence. See `sequence-diagrams.md` |
| How three or more scenarios, each with its own sequence diagram, follow one another | Interaction overview |
| Steps and decisions of a process, whoever performs them | Flowchart or activity diagram. See `flow-diagrams.md` and `activity-diagrams.md` |

Use it when a flow chains several use cases or requests, or when a sequence diagram was split because it had too many participants or messages. Do not use it when its nodes would be steps of code and not interactions, or when the parts have no sequence diagram and nobody will draw one: that is a flowchart.

## Elements

| Element | Meaning and UML notation | Mermaid `flowchart` |
|---|---|---|
| Interaction use | A reference to an interaction that is defined elsewhere. A frame with the operator `ref` and the name [UML-1 §17.7.4.1] | `Pay["ref<br/>Charge the order"]` |
| Decision and merge | Alternatives, as an `alt` fragment [UML-1 §17.10.1.1]. A diamond [UML-1 §15.3.4]; the guard goes on the branch [UML-1 §17.10.2] | `D{" "}` and `-->\|"[guard]"\|` |
| Fork and join | Parallel branches, as a `par` fragment [UML-1 §17.10.1.1]. A line segment [UML-1 §15.3.4] | `F@{ shape: fork }` |
| Initial and final node | Taken from the activity diagram [UML-1 §17.10.1.1]. A solid circle, and a solid circle within a hollow circle [UML-1 §15.3.4] | `Start@{ shape: f-circ }` and `End@{ shape: fr-circ }` |

A repetition, as a `loop` fragment, is a simple cycle [UML-1 §17.10.1.1]: an arrow back to an earlier node. Branches must be properly nested: each decision closes in its own merge and each fork in its own join. This is stricter than in an activity diagram [UML-1 §17.10.1.1]. A node may also hold a whole interaction diagram, and the heading may list the lifelines involved [UML-1 §17.10.1.1]; Mermaid can draw neither.

## Construction rules

This whole section is a **skill guideline**.

- Name the flow in the title, together with whether it is the current or the proposed behavior.
- Every node except the control nodes is one interaction, named as its sequence diagram is titled. Do not write messages or participants in the nodes.
- Three to about nine interactions. With fewer, describe the order in a sentence.
- Label every exit of a decision with a guard in square brackets, and use `[else]` for the last one. In a cycle, state the bound in the guard: `[declined, attempts < 3]`. If the code sets none, as when the client repeats the request, write it: `[declined, no limit in the code]`.

## Deriving it from the code

This whole section is a **skill guideline**.

| What to look for | What it represents |
|---|---|
| An orchestrator, a saga, a process manager or a workflow definition that calls several operations | The interactions and their order |
| A client that makes several requests in a row: checkout steps, a wizard, a batch job with stages | One interaction per request |
| An event that one operation publishes and another consumes | An arrow between two interactions. Inferred unless both ends are in the repository |
| Conditions between the operations, retries of a whole operation, operations started together | Decision, cycle, fork |

Read the code that chains the operations; do not deduce the order from their names. Derive each interaction as `sequence-diagrams.md` says.

Accompany the diagram with a table: interaction, where its sequence diagram is (or "pending"), evidence of the step that leads to it (`file:symbol`) and status: verified, inferred or unverified. Mark an inferred interaction, guard or arrow with "(inferred)" in its text (`-->|"(inferred)"|`), not with a dashed line. If the user asked only for the diagram, omit the table and mention what is inferred and which sequence diagrams are pending.

## Writing it in Mermaid

Mermaid has no interaction overview diagram, and its sequence diagram has no `ref`. Use `flowchart` [MER-1]. It draws no frame.

- Draw the initial node as `Start@{ shape: f-circ }`. The shape `sm-circ` is drawn hollow, ignores a fill and loses its label, **with no error**.
- Add `style <id> fill:#000,stroke:#000` to each `fork` node: without it the bar is hollow, although [MER-1] calls the shape "Filled Rectangle". Its label is never drawn.
- Write an empty decision as `D{" "}` and quote the guards: `-->|"[else]"|`. `D{}` and an unquoted `[` are parse errors.
- Do not name a node `end`: it is a parse error. Shapes set by name need Mermaid 11.3.0 or later [MER-1]; an unknown name raises "No such shape".

## Example

This system is fictitious: in a real project, each interaction needs its sequence diagram and its evidence.

```mermaid
---
title: "Checkout: overview of the interactions, current behavior"
---
flowchart TD
    Start@{ shape: f-circ }
    Cart["ref<br/>Review the cart"]
    Pay["ref<br/>Charge the order"]
    Paid{" "}
    Fork@{ shape: fork }
    Mail["ref<br/>Send the confirmation"]
    Ship["ref<br/>Request the shipment"]
    Join@{ shape: fork }
    Release["ref<br/>Release the stock (inferred)"]
    Merge{" "}
    End@{ shape: fr-circ }
    Start --> Cart --> Pay --> Paid
    Paid -->|"[charge approved]"| Fork
    Paid -->|"[else]"| Release
    Fork --> Mail --> Join
    Fork --> Ship --> Join
    Join --> Merge --> End
    Release --> Merge
    style Fork fill:#000,stroke:#000
    style Join fill:#000,stroke:#000
```

Legend: filled circle, start; rectangle with `ref`, an interaction described in its own sequence diagram; diamond, decision or merge; text in square brackets, guard; filled bar, start or end of parallel branches; circle with a dot, end.

## Common mistakes

- Nodes that are steps or messages, not interactions: that is a flowchart (`flow-diagrams.md`) or a sequence diagram (`sequence-diagrams.md`).
- `ref` nodes whose sequence diagram does not exist and is not listed as pending.
- Decisions with unlabeled exits, or branches that never merge.

## Review checklist

- Are there at least three interactions, and would one sequence diagram not be enough?
- Is every node an interaction, with its sequence diagram located or listed as pending, and is what is inferred marked "(inferred)"?
- Does every exit of a decision have a guard, every cycle a bound or "no limit in the code", each decision its merge and each fork its join?
- Was it rendered and checked: filled start, filled bars, guards with both brackets?

## Sources

Checked against the original text on 2026-12-27.

- [UML-1] OMG, *Unified Modeling Language*, version 2.5.1, formal/2017-12-05: https://www.omg.org/spec/UML/2.5.1/PDF. The site rejects automated requests; the copy of 2026-10-20 at https://web.archive.org/web/20261020011506/https://www.omg.org/spec/UML/2.5.1/PDF was read.
- [MER-1] Mermaid, flowcharts: https://mermaid.js.org/syntax/flowchart.html

The shapes `sm-circ`, `f-circ`, `fork` and `fr-circ`, the fills, the empty decision, the guards, the node named `end`, the cycle and the example were rendered with Mermaid 12.4.1, which has no interaction overview diagram type.
