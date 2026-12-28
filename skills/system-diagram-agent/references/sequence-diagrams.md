# Sequence diagrams

Use this reference to choose, build and review sequence diagrams. Sourced rules carry a marker such as [UMLD-1]; the URLs are at the end. Those marked **Skill guideline** are the skill's own decisions, not part of a standard. UML rules cite the specification [UML-1] by section; a rule that only a secondary source states keeps that source's marker.

## Definition and purpose

A sequence diagram is the most common kind of UML interaction diagram. It focuses on the messages exchanged between lifelines [UML-1 §17.8]. Time runs from top to bottom [UML-1 §17.3.3.1], and the participants are placed from left to right [IBM-1].

It answers these questions:

- Who starts the interaction, and who takes part in it?
- Which messages are sent, and in what order?
- Which calls wait for an answer and which do not?
- What changes when a condition holds, a call fails or a step repeats?

It shows one scenario, or a few variants of it. It does not show every path of an algorithm, the internal structure of the participants or how long each step takes.

## Choosing the diagram

This table is a **skill guideline**.

| Need | Diagram |
|---|---|
| Order of the messages between a few participants in one scenario | Sequence |
| The same messages, when the links between the participants matter more than the order | Communication diagram. See `communication-diagrams.md` |
| How the state of each participant changes along a time axis, with durations and deadlines | Timing diagram. See `timing-diagrams.md` |
| How several interactions follow one another, with decisions between them | Interaction overview diagram. See `interaction-overview-diagrams.md` |
| Steps, decisions and parallel branches of a process, whoever performs them | Flowchart or activity diagram. See `flow-diagrams.md` and `activity-diagrams.md` |
| A business transaction that spans several services, with its events and compensations | Saga or event flow diagram. See `event-driven-diagrams.md` |

## Elements

| Element | Meaning and UML notation | Mermaid [MER-1] |
|---|---|---|
| Lifeline | One participant of the interaction: a box with a vertical line below it [UML-1 §17.12.17, §17.3.4.1] | `participant API as Orders API`, or `actor` for a person |
| Synchronous call | The sender waits for the response [UMLD-2]. Filled arrowhead [UML-1 §17.4.4.1] | `A->>B: Text` |
| Asynchronous message | The sender continues without waiting [UMLD-2]. Open arrowhead [UML-1 §17.4.4.1] | `A-)B: Text` |
| Reply | Dashed line with an open or a filled arrowhead [UML-1 §17.4.4.1]. Reply messages are optional [IBM-1] | `B-->>A: Text` |
| Execution, informally activation | Period in which the participant executes a behavior [UML-1 §17.12.8] or waits for a reply [UMLD-1]. Thin rectangle on the lifeline [UML-1 §17.2.4.4] | `A->>+B`, then `B-->>-A`; or `activate B` and `deactivate B` |
| Creation | Dashed line with an open arrowhead [UML-1 §17.4.4.1] that points to the head of the created lifeline [UMLD-2] | `create participant W`, then the message that creates it |
| Destruction | An X at the bottom of the lifeline; nothing may appear below it [UML-1 §17.4.4.2, §17.12.6] | `destroy W`, then a message from or to `W` |
| Combined fragment | A frame with an operator and one or more operands, each with an optional guard in square brackets [UML-1 §17.6.4.2, §17.6.4.3] | `alt`, `opt`, `loop`, `par`, `break` … `end` |

**Skill guideline:** use only these three arrows. `-->>` draws the reply with a filled arrowhead, which UML allows [UML-1 §17.4.4.1]. Do not use `--)` for replies: Mermaid describes it as asynchronous [MER-1]. `->` and `-->` draw a line with no arrowhead: do not use them.

## Combined fragments

| Operator | Meaning [UML-1 §17.6.3] | Mermaid [MER-1] |
|---|---|---|
| `alt` | Alternatives: at most one operand is chosen, the one whose guard is true. `else` is the negation of all the other guards. If no guard is true, none is executed | `alt guard` … `else guard` … `end` |
| `opt` | The single operand happens or nothing happens | `opt guard` … `end` |
| `loop` | The operand repeats. It may have a minimum and a maximum number of iterations and a guard; without bounds it runs from zero to unlimited times [UML-1 §17.6.4.9] | `loop text` … `end` |
| `break` | A scenario that is performed instead of the rest of the enclosing fragment when its guard is true. Without a guard the choice is non-deterministic [UML-1 §17.6.3.9]: always give it a guard [UMLD-3] | `break guard` … `end` |
| `par` | The operands may run in parallel: their messages may interleave in any way that keeps the order inside each operand | `par text` … `and text` … `end` |

UML has more operators, among them `critical`, `strict`, `seq` and `neg` [UML-1 §17.6.3], and a `ref` frame that uses another interaction [UML-1 §17.7.4.1]. Mermaid has no `ref`. Mermaid's `critical` … `option` block adds conditional handling [MER-1], which the UML critical region does not have: that one only forbids interleaving [UML-1 §17.6.3.14]. **Skill guideline:** do not use `critical`; for a part that is drawn in another diagram, write a note such as `Note over A,B: ref: Charge the order`.

## Construction rules

This whole section is a **skill guideline**.

- One scenario per diagram, named in the title together with whether it is the current or the proposed behavior.
- All the participants at one level: systems, or containers, or classes. Do not mix a service with one of its classes. With more than about seven participants or twenty messages, split the scenario.
- Place the initiator on the left and then the participants in the order in which they first take part, so that most arrows are short.
- Name a call after the operation or the request (`POST /orders`, `Request the charge`) and a reply after what it returns. Draw a reply only when it carries something that the reader needs: a result, a status or an error.
- Give every `alt`, `opt`, `loop` and `break` a guard that the reader can check. In a `loop`, state the bound: "up to 3 attempts", or "no limit in the code" when the code sets none.
- Include the failure that matters most for the scenario, not only the successful case. Leave the full decision logic to a flowchart.
- Draw a queue or a topic as a participant. Publishing is an asynchronous message to it, with no reply.
- Show a database transaction with its own messages (`BEGIN`, `COMMIT`, `ROLLBACK`), or with a note over the participants when a framework manages it. `critical` is not a transaction.

## Deriving the sequence from the code

This whole section is a **skill guideline**.

1. Choose one entry point and one scenario: a route, a command, a message consumer or a scheduled task, with a concrete outcome.
2. Decide the level of the participants and follow the calls. Read their code; do not deduce a message from the name of a function. Draw a message only when it crosses from one participant to another.
3. Note the file and symbol of each message, and mark what you cannot confirm.

| What to look for | What it represents |
|---|---|
| Function call, HTTP or gRPC request, query that the caller awaits | Synchronous call, and its reply if it matters |
| Publishing to a queue or a topic, event emitters, `@Async`, a task that is started and not awaited | Asynchronous message |
| `if`, `match`, checks on a result | `alt` or `opt` with the condition as guard |
| Early `return`, `raise`, `throw`, handlers of a failed call | `break` with the failure as guard |
| Loops, retry policies | `loop` with its bound |
| `Promise.all`, `gather`, threads, parallel streams | `par` |
| `@Transactional`, `with transaction`, explicit begin and commit | Transaction messages or a note |
| Middleware, interceptors, decorators, event listeners | Messages that the main function does not show |

In a Java or Kotlin project, the code graph gives the path between two methods. See `code-graph.md`. The code shows that a message is published, not who consumes it, unless the consumer is in the same repository. Ask, or declare it as a limitation.

## Evidence and uncertainty

- Accompany the diagram with a table: message, evidence (`file:symbol`) and status: verified, inferred or unverified.
- Here the dashed line means reply, not inferred. Mark an inferred message with "(inferred)" in its text.
- If the code does not handle a failure, do not invent the fragment: state it outside the diagram. Do not copy tokens, personal data, hosts or real payload values into the messages.
- If the user asked only for the diagram, omit the table and mention only what is inferred or unverified.

## Writing it in Mermaid

- Declare every participant at the top: participants are drawn in the order in which they appear in the source [MER-1].
- Give each participant a short identifier and a label: `participant DB as Orders database`. Do not use `end` as an identifier: it is a parse error.
- `#` cuts the text without warning: `A->>B: Order #42 created` shows only "Order". The same happens in notes and in participant labels. Write `#35;` [MER-1]. `;` in a message is a parse error: write `#59;` [MER-1].
- An activation that is never closed is not drawn, with no error. Closing one that is not open raises "Trying to inactivate an inactive participant". When the replies are inside an `alt`, do not put `-` on each: write `deactivate` after the `end`.
- `else` belongs only to `alt`, and `and` only to `par`. `else` inside `opt` or `par` is a parse error.
- After `create participant W`, the next message must go to `W`; otherwise Mermaid raises an error. Creation and destruction exist since Mermaid 10.3.0 [MER-1].
- A long note can stick out of its box: break it with `<br/>` into lines of about 18 characters.
- Mermaid ends a destroyed lifeline with a second box, not with an X. `destroy W` with no later message from or to `W` is ignored without warning. A message to a participant that is already destroyed is drawn as an arrow that points to nothing.

## Example

This system is fictitious: in a real project, each message needs evidence.

```mermaid
---
title: "Place an order: current behavior"
---
sequenceDiagram
    autonumber
    actor Buyer as Buyer
    participant API as Orders API
    participant DB as Orders database
    participant Pay as Payment gateway
    participant Queue as Events queue
    Buyer->>+API: POST /orders
    API->>+Pay: Request the charge
    Pay-->>-API: Charge result
    alt charge approved
        API->>DB: BEGIN
        API->>DB: Save the order and its lines
        API->>DB: COMMIT
        API-)Queue: OrderPlaced (inferred)
        API-->>Buyer: 201 Created
    else charge declined
        API-->>Buyer: 402 Payment Required
    end
    deactivate API
```

Legend: solid line with filled arrowhead, synchronous call; solid line with open arrowhead, asynchronous message; dashed line, reply; thin rectangle, the participant is executing or waiting; `alt` frame, alternatives with their guards.

## Common mistakes

- Drawing every message with the same arrow, so that nobody can tell which calls wait.
- Drawing a reply from a queue, or a synchronous call for a published event.
- Mixing levels: a user, a service and a private method as participants.
- Showing every branch of the code: that is a flowchart (`flow-diagrams.md`) or an activity diagram (`activity-diagrams.md`).
- Fragments without a guard, or a `loop` without a bound or "no limit in the code".
- Using a dashed line to mean "inferred" or "optional".

## Review checklist

- Does the title name the scenario and say whether it is the current or the proposed behavior?
- Are all the participants at the same level, with the initiator on the left?
- Can the reader tell synchronous calls, asynchronous messages and replies apart, and is there a legend?
- Does every fragment have a guard, and every loop a bound or "no limit in the code"?
- Do the main failure of the scenario and, when they matter, the transaction boundaries and the published events appear?
- Does each message have evidence or is it marked "(inferred)"?
- Was the diagram rendered and checked for cut texts, missing activations and arrows that point to nothing?

## Sources

Checked against the original text on 2026-12-27. The [UMLD] pages and [IBM-1] are secondary sources, cited only for what the specification does not state. The uml-diagrams.org site failed the certificate check, so its archived copies were read.

- [UML-1] OMG, *Unified Modeling Language*, version 2.5.1, formal/2017-12-05: https://www.omg.org/spec/UML/2.5.1/PDF. The site rejected the automated download; the copy of 2026-10-20 at https://web.archive.org/web/20261020011506/https://www.omg.org/spec/UML/2.5.1/PDF was read: clause 17; the figures were not seen.
- [UMLD-1] Kirill Fakhroutdinov, "UML Sequence Diagrams": http://web.archive.org/web/20241126193047/https://www.uml-diagrams.org/sequence-diagrams.html
- [UMLD-2] Kirill Fakhroutdinov, "UML Message": http://web.archive.org/web/20240906210113/https://www.uml-diagrams.org/interaction-message.html
- [UMLD-3] Kirill Fakhroutdinov, "Combined Fragment": http://web.archive.org/web/20240914041551/https://www.uml-diagrams.org/sequence-diagrams-combined-fragment.html
- [IBM-1] Donald Bell, "UML basics: The sequence diagram", IBM developerWorks, 2004-02-16. Secondary source, written for the draft of UML 2.0. Archived copy: http://web.archive.org/web/20181224094618/https://www.ibm.com/developerworks/rational/library/3101.html
- [MER-1] Mermaid, sequence diagrams: https://mermaid.js.org/syntax/sequenceDiagram.html

The arrows, the activations, `alt`, `opt`, `loop`, `par`, `break`, `critical`, the notes, `autonumber`, creation, destruction, every failure described in "Writing it in Mermaid" and the example were rendered with Mermaid 12.4.1.
