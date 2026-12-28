# State machine diagrams

Use this reference to choose, build and review UML state machine diagrams, also called state diagrams. Sourced rules carry a marker such as [UML-1 §14.2.3.7]; the URLs are at the end. Those marked **Skill guideline** are the skill's own decisions, not part of a standard.

## Definition and purpose

A state machine models discrete, event-driven behavior with a finite state machine formalism, based on an object-oriented variant of Harel's statecharts [UML-1 §14.1]. A state is a situation during which some condition holds, usually implied by its name [UML-1 §14.2.3.4]. The machine stays in a state until an event triggers a transition to another state [UML-1 §14.2.3.3].

The diagram answers in which situations one entity can be, which event moves it from one to another and under which condition, what the system does when that happens, and which changes are not possible. It does not show the steps of a process, the messages between participants or the order in which different entities change.

## Choosing the diagram

This whole section is a **skill guideline**.

| Need | Diagram |
|---|---|
| Situations of one entity (an order, a session, a connection, a job) and the events that change them | State machine |
| Steps, decisions and errors of a process | Flowchart. See `flow-diagrams.md` |
| Concurrent actions, partitions or objects passed between actions | Activity. See `activity-diagrams.md` |
| Tasks of a business process, who performs them and the events that start or delay it | BPMN. See `bpmn-diagrams.md` |
| Which screens exist and how the user moves between them | Navigation diagram. See `navigation-diagrams.md`. Use a state machine for the states of one screen or component: loading, empty, error |
| Messages between the participants that cause the changes | Sequence. See `sequence-diagrams.md` |

A node is a state if the entity can stay in it while it waits for an event. If the node is something that the system does, it is a step: draw a flowchart (`flow-diagrams.md`).

## Elements

| Element | Meaning and UML notation [UML-1] | Mermaid [MER-1] |
|---|---|---|
| State | Rectangle with rounded corners and the name inside [§14.2.4.4] | `Paid`, or `state "Awaiting payment" as Awaiting` |
| Initial pseudostate | Starting point of a region; at most one per region. Its transition has no trigger and no guard [§14.2.3.7]. Small filled circle [§14.2.4.6] | `[*] --> Awaiting` |
| Final state | The enclosing region has completed [§14.2.3.6]. Circle around a small filled circle [§14.2.4.5] | `Delivered --> [*]` |
| Transition | Arc from a source to a target, labelled `trigger [guard] / effect`; the three parts are optional [§14.2.4.8] | `A --> B: trigger [guard] / effect` |
| Entry, exit and do behaviors | `entry /` runs on entry, `exit /` on exit and `do /` while the entity is in the state [§14.2.4.4] | `Awaiting: entry / reserve stock`, after the name |
| Internal transition | Reacts to an event without leaving the state: no exit or entry behavior runs [§14.2.3.8.1]. Written inside the state as `trigger [guard] / effect` [§14.2.4.4] | `Awaiting: reminder due / send email` |
| Composite state | State that contains substates [§14.2.3.4.1]. A transition that leaves it leaves all its substates [§14.2.3.8.2] | `state Name { … }` |
| Orthogonal regions | Parts of a composite state that may execute concurrently [§14.2.3.2], divided by dashed lines [§14.2.4.3] | `--` between the regions |
| Choice | Branch whose guards are evaluated when it is reached. Diamond [§14.2.3.7][§14.2.4.6] | `state name <<choice>>` |
| Fork and join | Split a transition into orthogonal regions, or bring them together. Short heavy bar [§14.2.3.7][§14.2.4.6] | `state name <<fork>>`, `state name <<join>>` |
| History | Target that restores the last active substate (shallow, `H`) or the whole configuration below it (deep, `H*`) [§14.2.3.4.4][§14.2.4.6] | None. See "Writing it in Mermaid" |
| Note | Comment | `note right of A : Text` |

UML also has junctions, entry and exit points, the terminate pseudostate [UML-1 §14.2.3.7] and submachine states [UML-1 §14.2.3.4.1]. Mermaid has none of them. **Skill guideline:** leave them out, or explain them in a note.

## Construction rules

**Sourced**

- A transition without a guard behaves as if its guard were always true [UML-1 §14.2.3.8]. A transition that leaves a state without a trigger is a completion transition: it fires when the state has finished its behaviors or, in a composite state, when its regions have reached their final state [UML-1 §14.2.3.8.3].
- If two transitions leave the same state on the same event and both guards are true, only one fires [UML-1 §14.2.3.9.3]. The transition of a substate has priority over that of the state that contains it [UML-1 §14.2.3.9.4]. Write guards that exclude each other.
- If no guard of a choice is true, the model is ill formed: give every choice an `[else]` exit [UML-1 §14.2.3.7]. The transitions that leave a fork or enter a join have no guard and no trigger [UML-1 §14.2.3.7].
- At the top level, the initial transition may be labelled with the event that creates the object; otherwise it has no label [UML-1 §14.2.4.6].
- A time trigger is written "after" and a duration: `after 30 min` [UML-1 §13.3.4].
- Avoid showing the same named state twice in a diagram [UML-1 §14.2.4.4].
- A flat diagram needs a state for every combination, and their number grows exponentially. When the same event leads several states to the same target, group them in a composite state and draw one arrow; when two aspects are independent, use orthogonal regions [HAR-1].

**Skill guideline**

- One entity per diagram. The title names it and says whether the behavior is the current or the proposed one.
- Name a state after the situation ("Paid", "Awaiting payment"), not after an action ("Charge the order"). Name a trigger after the event: a fact ("charge approved") or a request ("cancel").
- Every state can be reached from the initial one, and every state either has an exit or goes to `[*]`.
- With more than about ten states, group them in composite states or split the diagram.
- Draw regions only for aspects that the code keeps apart, such as the payment status and the shipment status of an order. Otherwise draw two diagrams.
- The diagram does not say what happens to an event that has no transition in the current state. If the code rejects it or ignores it, say so below the diagram.

## Deriving it from the code

This whole section is a **skill guideline**.

1. Find where the state is kept: an enum, a status column, constants, or the definition of a state machine library or of a workflow. Its values are the candidate states.
2. Find every place that writes it. Read the code; do not deduce a transition from the names of two values.
3. For each write, note the state required before it, the handler that reaches it, the other conditions and what else the handler does.
4. Check the result against the tests and the constraints of the database.
5. Note the file and symbol of each transition, and mark what you cannot confirm.

| What to look for | What it represents |
|---|---|
| Enum, constants, check constraint, table of statuses | States |
| Default of the column, value set by the constructor | Initial transition |
| `status = X` after `if status == Y`; `UPDATE … SET status = X WHERE status = Y` | Transition from Y to X |
| Declaration of states and transitions in a state machine library or a workflow file | States and transitions as declared. Check also who fires them |
| A write that does not check the current state | A transition from any state. Report it; do not choose a source for it |
| Route, command, message consumer, scheduled task, timeout | Trigger |
| Conditions other than the current state | Guard |
| What the same handler does; hooks on entering or leaving a state | Effect; entry or exit behavior |
| Two status fields that change separately | Orthogonal regions, or two diagrams |
| A stored previous status, code that resumes where it was | History |

The repository does not show the changes that another system, a migration or a manual query makes to a shared table. Ask, or declare it as a limitation.

## Evidence and uncertainty

- Accompany the diagram with a table: source state, trigger, guard, target state, effect, evidence (`file:symbol`) and status: verified, inferred or unverified.
- Mermaid has no dashed transition here. Mark an inferred transition with "(inferred)" at the end of its label.
- Report what the graph reveals, and do not repair it: values that no code assigns (unreachable states), states that nothing leaves and that are not an end, writes that do not check the current state, transitions that a test expects and the code lacks.
- Do not invent a transition to connect a state. Draw the state alone and name it in the report.
- If the user asked only for the diagram, omit the table and mention only what is inferred, unverified or unreachable.

## Writing it in Mermaid

Use `stateDiagram-v2` [MER-1]. These behaviors were checked with Mermaid 12.4.1; all of them except the two parse errors **raise no error**:

- An identifier is one word. `In progress --> Done` creates two states, "In" and "progress". Write `state "In progress" as InProgress`.
- Identifiers are global. The same identifier inside two composite states is one state: it is drawn once, in the last one, and the arrows of the other point there.
- `;` ends the statement: `C --> D: a; b` shows the label "a" and adds two states, ";" and "b". Do not use `;` in a label. `#` and `:` are drawn as written.
- The first `Id: text` line replaces the name of the state; the following ones go below a line. `Reading: do / blink cursor` alone draws a state named "do / blink cursor". Declare the name first.
- A choice with a description, `state "Approved?" as c` after `state c <<choice>>`, is drawn as an ordinary state. Leave the choice without text and put the guards on its exits.
- There is no history. `state H <<history>>` draws an ordinary state "H" outside the composite state, and `Active[H]` creates a state with that name. **Skill guideline:** end the transition at the composite state and write in a note that it returns to the last substate.
- `--` is accepted only inside a composite state; at the top level it is a parse error. `-.->` is a parse error too.
- The documentation says that a transition between substates of two different composite states cannot be defined [MER-1]. Mermaid 12.4.1 draws it, across the name of the composite state. Prefer a transition to the composite state.

## Example

This system is fictitious: in a real project, each transition needs evidence.

```mermaid
---
title: "Order: life cycle (current behavior)"
---
stateDiagram-v2
    state "Awaiting payment" as Awaiting
    Awaiting: entry / reserve stock
    state result <<choice>>
    state "In fulfilment" as Fulfilment {
        [*] --> Picking
        Picking --> Packed: items picked
        Packed --> Shipped: carrier collects / send tracking email
        Shipped --> [*]: delivery confirmed
    }
    [*] --> Awaiting: order placed
    Awaiting --> result: charge answered
    result --> Fulfilment: [approved]
    result --> Cancelled: [else] / release stock
    Awaiting --> Cancelled: after 30 min / release stock
    Fulfilment --> Cancelled: cancel [not shipped] (inferred)
    Fulfilment --> Delivered
    Delivered --> [*]
    Cancelled --> [*]
    note right of Cancelled : No refund transition was found
```

Legend: rounded rectangle, state; box with a title, composite state; filled circle, start; double circle, end; diamond, choice; label, `trigger [guard] / effect`; arrow without label, the composite state has finished.

## Common mistakes

- Drawing actions as states: that is a flowchart (`flow-diagrams.md`).
- Leaving a transition without a trigger when an event causes it, guards that overlap, or a choice without `[else]`.
- Listing the enum values and connecting them in the order of the enum.
- Mixing the states of two entities, such as the order and its payment, in one flat diagram.
- Hiding an unreachable state or adding a transition so that the graph looks complete.

## Review checklist

- Does the title name the entity and say whether the behavior is the current or the proposed one?
- Is every node a situation in which the entity can stay?
- Is there one start, can every state be reached from it, and are the states that nothing leaves real ends?
- Does every transition have its trigger, do the guards of the same event exclude each other, and does every choice have an `[else]` exit?
- Does each transition have evidence or is it marked "(inferred)"?
- Was the diagram rendered and checked for states that the text did not declare, lost names and lost labels?

## Sources

Checked against the original text on 2026-12-27.

- [UML-1] OMG, *Unified Modeling Language*, version 2.5.1, formal/2017-12-05: https://www.omg.org/spec/UML/2.5.1/PDF. The site rejected the automated download; the copy of 2026-10-20 at https://web.archive.org/web/20261020011506/https://www.omg.org/spec/UML/2.5.1/PDF was read.
- [HAR-1] David Harel, "Statecharts: A Visual Formalism for Complex Systems", *Science of Computer Programming* 8 (1987), pages 231-274. Pages 231 to 234 were read, from a scanned copy: https://www.state-machine.com/doc/Harel87.pdf
- [MER-1] Mermaid, state diagrams: https://mermaid.js.org/syntax/stateDiagram.html

Every behavior of "Writing it in Mermaid", the elements of the table and the example were rendered with Mermaid 12.4.1.
