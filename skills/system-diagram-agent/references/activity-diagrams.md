# Activity diagrams

Use this reference to choose, build and review UML activity diagrams. Sourced rules carry a marker such as [UML-1 §15.3.3.4]; the URLs are at the end. Those marked **Skill guideline** are the skill's own decisions, not part of a standard. An activity diagram shares most of its work with a flowchart: the steps to derive a process from the code, the evidence rules and the general Mermaid rules are in `flow-diagrams.md` and are not repeated here.

## Definition and purpose

An activity is a behavior specified as a graph of nodes connected by edges. Executable nodes, the actions, are its steps; object nodes hold the data that the actions take and produce; control nodes sequence the actions. It is what is commonly called a "control and data flow" model [UML-1 §15.1]. Two nodes that no edge orders may execute concurrently [UML-1 §15.2.3.2]. The diagram answers which actions run and in what order, which branches run concurrently and where they wait for each other, which condition selects each path, who is responsible for each action and which objects pass between actions.

## Activity diagram or flowchart

This whole section is a **skill guideline**. Both diagrams show the steps and decisions of a process. Draw a flowchart (`flow-diagrams.md`) by default: it needs fewer symbols. Draw an activity diagram when the user asks for UML or for an activity diagram, or when the second or third row of this table is the question. Do not mix the notations: in an activity diagram the decision carries no question and the ends carry no name.

| Need | Diagram |
|---|---|
| Steps, decisions, loops and error paths of one process | Flowchart. See `flow-diagrams.md` |
| Branches that run concurrently and must all finish before the process continues, or a branch that ends without stopping the others | Activity |
| Who is responsible for each action in a UML model (partitions), or which objects one action produces and another consumes (object nodes) | Activity |
| A business process with events and messages between participants, in BPMN notation | BPMN. See `bpmn-diagrams.md` |
| Messages between participants, in order | Sequence. See `sequence-diagrams.md` |
| Situations of one entity and the events that change them | State machine. See `state-diagrams.md` |

## Elements

| Element | Meaning [UML-1] | UML notation [UML-1] | Mermaid [MER-1] |
|---|---|---|---|
| Action | A step of the activity [§15.1] | Rectangle with rounded corners [§16.2.4.1] | `id("Verb and object")` |
| Edge | Control flow, which orders two actions, or object flow, which carries data [§15.2.3.3] | Line with an open arrowhead [§15.2.4] | `-->` |
| Guard | Condition that must be true for the flow to pass along an edge [§15.2.3.3] | Text in square brackets near the tail of the edge [§15.2.4] | `-->\|"[in stock]"\|` |
| Initial node | Starting point. Several initial nodes start concurrent flows [§15.3.3.1] | Solid circle [§15.3.4.1] | `id@{ shape: f-circ }` |
| Activity final node | Stops all the flows of the activity [§15.3.3.2] | Solid circle within a hollow circle [§15.3.4.1] | `id@{ shape: fr-circ }` |
| Flow final node | Ends one flow, with no effect on the others [§15.3.3.2] | Circle with an X inside [§15.3.4.1] | `id@{ shape: cross-circ }` |
| Decision and merge nodes | A decision chooses between outgoing flows: each token takes at most one [§15.3.3.6]. A merge brings several flows together without synchronization [§15.3.3.5] | Diamond [§15.3.4.3] | `id{" "}` |
| Fork and join nodes | A fork splits a flow into several concurrent flows [§15.3.3.3]. A join synchronizes several flows: by default it waits for a token on every incoming edge [§15.3.3.4] | Line segment [§15.3.4.2] | `id@{ shape: fork }` |
| Object node | Data that is input to and output from the actions [§15.1] | Rectangle with the name inside [§15.4.4.1] | `id["Name"]` |
| Partition | Group of nodes with a common characteristic, often an organizational unit. It does not affect the flow [§15.6.3.1] | Swimlane: two parallel lines and the name in a box at one end [§15.6.4.1] | One top-level `subgraph` of `swimlane-beta` [MER-2] |

## Construction rules

**Sourced**

- A fork has exactly one incoming edge [UML-1 §15.3.3.3]. A join and a merge have exactly one outgoing edge [UML-1 §15.3.3.4][UML-1 §15.3.3.5].
- The order in which the guards of a decision are evaluated is not defined: arrange that at most one is true. The guard `else` may be used on at most one outgoing edge [UML-1 §15.3.3.6].
- A merge does not wait: every token that arrives goes on [UML-1 §15.3.3.5]. If a decision follows a fork, merge its alternative paths before the join; otherwise the join waits for both, and only one arrives [FAK-1].
- An activity final node also stops the branches that are still running. To end one branch only, use a flow final node [UML-1 §15.3.3.2].

**Skill guideline**

- The construction rules of `flow-diagrams.md` apply: one process per diagram, actions named with a verb and an object, error paths included, one level of detail.
- Leave the decision diamond empty and write a guard on each of its outgoing edges, with `[else]` for the remaining case. Close every fork: each branch reaches the join or ends in a flow final node.
- Draw an object node only when the reader needs to know what passes between two actions. One partition per responsible party, and about five at most.
- UML has its own symbols for sending a signal [UML-1 §16.3.4] and for waiting for an event or a time [UML-1 §16.10.4]. Draw them as actions and say it in the text: "Send OrderShipped", "Wait 30 min". Leave out pins, connectors and interruptible regions.

## Deriving it from the code

This whole section is a **skill guideline**. Follow "Deriving the flow from the code" in `flow-diagrams.md`, and add this table:

| What to look for | What it represents |
|---|---|
| `Promise.all`, `gather`, threads that are joined, parallel streams | Fork, then join |
| Several `await` in a row, a loop that awaits each item | A plain sequence: asynchronous is not concurrent |
| A task that is started and not awaited, an event published to a queue | A branch of a fork that ends in a flow final node. Say where it continues |
| `Promise.race`, a wait with a timeout, "first result wins" | Not a plain join, which waits for all. Draw the join and state the rule below the diagram |

Concurrency is a claim: cite the construct that creates it. A partition is one too: verify in the code which module, service or role performs each step. If you cannot tell whether a task is awaited, mark the join as unverified in the evidence table; do not draw a join that the code does not have. The evidence table and the dashed line with "(inferred)" are those of `flow-diagrams.md`.

## Writing it in Mermaid

Mermaid has no activity diagram type. Use `flowchart`, or `swimlane-beta` when there are partitions [MER-2]. The rules of "Writing it in Mermaid" in `flow-diagrams.md` apply. These were checked with Mermaid 12.4.1:

- Shapes set by name exist since Mermaid 11.3.0, under other names: `f-circ` is its "Junction", `fr-circ` its "Stop" and `cross-circ` its "Summary" [MER-1]. Its "Start", `sm-circ`, is a hollow circle: do not use it. `f-circ`, `fr-circ`, `cross-circ` and `fork` show no text: a `label` is lost without error. Name the outcome in the last action or in a guard.
- Write the empty diamond as `id{" "}`, with a space: `id{""}` is a parse error. Quote the guard, `-->|"[in stock]"|`: without quotes, the bracket is a parse error.
- Mermaid draws the bar as an outlined rectangle across the flow, filled arrowheads instead of open ones, and the same arrow for control and object flows. The rectangle is what identifies an object flow.
- Add `look: classic` in the front matter when there are dashed edges. With the default look, a dashed edge of a `flowchart` that another edge crosses can be drawn solid, **with no error**.
- Do not use a front matter `title` with `swimlane-beta`: it is drawn over the names of the lanes. Write the title above the block. A node belongs to one lane [MER-2]: place a fork or a join in the lane of one of the actions it connects.

## Example

Fulfil an order: current behavior. This system is fictitious: in a real project, each action and edge needs evidence.

```mermaid
---
config:
  look: classic
---
swimlane-beta TD
    subgraph sales ["Sales"]
        start@{ shape: f-circ }
        receive("Receive order")
        stock{" "}
        reject("Reject order")
        notify("Notify buyer")
        merge{" "}
        done@{ shape: fr-circ }
    end
    subgraph warehouse ["Warehouse"]
        split@{ shape: fork }
        pack("Pack items")
        sync@{ shape: fork }
        ship("Ship package")
        tracking["Tracking number"]
    end
    subgraph finance ["Finance"]
        charge("Charge order")
    end
    start --> receive --> stock
    stock -->|"[in stock]"| split
    stock -->|"[else]"| reject
    split --> pack --> sync
    split --> charge --> sync
    sync --> ship --> tracking
    tracking -.->|"(inferred)"| notify --> merge
    reject --> merge --> done
```

Legend: rounded rectangle, action; rectangle, object; filled circle, start; double circle, end of the activity; diamond, decision or merge; bar, fork or join; column, partition; text in brackets, guard; dashed arrow, inferred.

## Common mistakes

- Drawing a flowchart with UML shapes when nothing is concurrent and no object or partition matters.
- Joining with a bar the alternative paths of a decision: the join waits for a path that never arrives.
- Meeting two concurrent branches in a diamond: the merge does not wait [UML-1 §15.3.3.5], and what follows runs twice.
- Ending a secondary branch in an activity final node, which stops the whole activity, or drawing sequential `await` calls as a fork.

## Review checklist

- Is an activity diagram justified, or would a flowchart say the same?
- Does every decision have a guard on each exit, with no overlap?
- Does every fork have its join, or a flow final node on the branches that do not return? Do alternative paths meet in a merge and concurrent ones in a join?
- Does each fork cite the code that makes the branches concurrent, and each partition a verified responsible party?
- Was the diagram rendered and checked for dashed edges drawn solid, edges over the lane names and lost text?

## Sources

Checked against the original text on 2026-12-27.

- [UML-1] OMG, *Unified Modeling Language*, version 2.5.1, formal/2017-12-05: https://www.omg.org/spec/UML/2.5.1/PDF. The site rejected the automated download; the copy of 2026-10-20 at https://web.archive.org/web/20261020011506/https://www.omg.org/spec/UML/2.5.1/PDF was read.
- [FAK-1] Kirill Fakhroutdinov, "UML Activity Diagram Controls". Secondary source; it states that it describes UML versions up to 2.5. The original site failed the certificate check, so the archived copy was read: http://web.archive.org/web/20250303230138/https://www.uml-diagrams.org/activity-diagrams-controls.html
- [MER-1] Mermaid, flowcharts: https://mermaid.js.org/syntax/flowchart.html
- [MER-2] Mermaid, swimlanes: https://mermaid.js.org/syntax/swimlanes.html

The shapes, the lost labels, `{""}`, the unquoted guard, the bar, the title over the lanes and the example were rendered with Mermaid 12.4.1. The dashed edge drawn solid was reproduced in a `flowchart`, not in `swimlane-beta`; `look: classic` kept every dashed edge in both.
