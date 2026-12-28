# Communication diagrams

Use this reference to choose, build and review UML communication diagrams, called collaboration diagrams in UML 1.x [UMLD-1]. Sourced rules carry a marker such as [UML-1 §17.9]; the URLs are at the end. Those marked **Skill guideline** are the skill's own decisions, not part of a standard.

## Definition and purpose

A communication diagram shows an interaction "through an architectural view": the lines between the participants carry the messages and their order [UML-1 §17.1.4]. The order is given by a numbering scheme, not by the position [UML-1 §17.9].

It corresponds to a simple sequence diagram that uses no combined fragments and no interaction uses [UML-1 §17.9]. It answers these questions:

- Which participants talk to each other in this scenario, and which never do?
- Which messages travel on each link, and in what order?

It does not show conditions with several branches, parallel blocks, activations or replies. For how to read the calls in the code, see `sequence-diagrams.md`.

## Choosing the diagram

This section is a **skill guideline**. A sequence diagram is almost always enough: choose it unless the reader's question is about the links.

| Need | Diagram |
|---|---|
| Order of the messages, calls that wait, conditions, loops | Sequence. See `sequence-diagrams.md` |
| Who talks to whom in one scenario, with few messages | Communication |
| Which elements depend on which, in every scenario | A structure diagram, not an interaction. See `component-diagrams.md` or `package-diagrams.md` |

Do not use it when the scenario has more than about ten messages, when it needs an `alt` with two branches, a `loop` over several messages or a `par`, or when the difference between synchronous and asynchronous messages matters: the numbers become harder to follow than the arrows of a sequence diagram.

## Elements

| Element | Meaning and UML notation | Mermaid `flowchart` |
|---|---|---|
| Lifeline | One participant. A rectangle with no line below it [UMLD-1] | `API["Orders API"]` |
| Message | A line between two lifelines, with the sequence expression, the message name and a small arrow that gives the direction [UML-1 §17.9.1.2] | `A -->\|"1.1: Request the charge"\| B` |

## Sequence numbers

All of this is [UML-1 §17.9.1.3]. A sequence expression is a list of terms separated by dots, followed by a colon. UML does not prescribe the format of the guard or of the clause.

| Form | Meaning |
|---|---|
| `1`, `2`, `3` | Messages in order at the same level |
| `1.1`, `1.2` | Messages sent while message `1` is handled, in order. Each term is one level of nesting |
| `1.1a`, `1.1b` | Concurrent messages at that level |
| `1.2 [guard]:` | The message is sent only if the guard is true |
| `1.2 *[clause]:` | The message repeats. The clause may be omitted. `*\|\|` means that the repetitions run in parallel |

## Construction rules

This whole section is a **skill guideline**.

- One scenario per diagram, named in the title together with whether it is the current or the proposed behavior.
- All the participants at one level, as in a sequence diagram.
- Number from the message that starts the scenario (`1`). Give a nested number to every message that a participant sends while it handles another.
- Do not draw replies. Name each message after the operation or the request.
- One arrow per message. When several messages go the same way between the same two participants, put them in one label, one per line, joined with `<br/>`.

## Deriving it from the code

**Skill guideline.** Follow "Deriving the sequence from the code" in `sequence-diagrams.md`: one entry point, one scenario, a message only when a call crosses from one participant to another. Then:

1. Number the calls in the order in which the code makes them. A call made inside the handler of message `1` is `1.1`.
2. Turn an `if` around one call into a guard, and a loop around one call into `*[clause]`.
3. Calls started together and not awaited one by one (`Promise.all`, `gather`) get a letter: `1.2a`, `1.2b`.

Apply "Evidence and uncertainty" of `sequence-diagrams.md`, with the number of each message as the first column of the table. Mark an inferred message with "(inferred)" in its text, not with a dashed line.

## Writing it in Mermaid

Mermaid has no communication diagram. Use `flowchart` [MER-1]. It draws the arrowhead on the line, not beside the message, and it draws no frame.

- Always quote the label: `-->|"1.2 [approved]: Save the order"|`. Without quotes, `[` or `(` in the label is a parse error.
- Mermaid wraps a message of more than about 25 characters, **with no error**. Check that a wrapped message does not read as two; if it does, shorten it or give it its own arrow.
- Write the brackets as they are inside the quotes. `&#91;` **raises no error** and is drawn as `&[`.

## Example

This system is fictitious: in a real project, each message needs evidence. It is the approved path of the example in `sequence-diagrams.md`, without the transaction messages and the replies.

```mermaid
---
title: "Place an order: current behavior"
---
flowchart LR
    Buyer["Buyer"]
    API["Orders API"]
    Pay["Payment gateway"]
    DB[("Orders database")]
    Queue["Events queue"]
    Buyer -->|"1: POST /orders"| API
    API -->|"1.1: Request the charge"| Pay
    API -->|"1.2 [approved]: Save the order<br/>1.3 [approved]: Save the order lines"| DB
    API -->|"1.4 [approved]: OrderPlaced (inferred)"| Queue
```

Legend: rectangle, participant; cylinder, database; arrow, one or more messages in the direction of the arrow; `1.1`, message sent while message `1` is handled; `[approved]`, guard.

## Common mistakes

- Using it for a scenario with branches or many messages, where a sequence diagram reads better.
- Numbering `1`, `2`, `3` throughout, so that the nesting of the calls is lost.
- Drawing lines without messages: that is a structure diagram, not an interaction.

## Review checklist

- Would a sequence diagram answer the question better?
- Does every arrow carry at least one numbered message, and is no number repeated or skipped?
- Does the nesting of the numbers match the calls in the code?
- Does each message have evidence or is it marked "(inferred)"?
- Was it rendered and checked for missing brackets and labels?

## Sources

Checked against the original text on 2026-12-27.

- [UML-1] OMG, *Unified Modeling Language*, version 2.5.1, formal/2017-12-05: https://www.omg.org/spec/UML/2.5.1/PDF. The site rejects automated requests; the copy of 2026-10-20 at https://web.archive.org/web/20261020011506/https://www.omg.org/spec/UML/2.5.1/PDF was read.
- [UMLD-1] Secondary source: Kirill Fakhroutdinov, "UML Communication Diagrams Overview", https://www.uml-diagrams.org/communication-diagrams.html. Read in the copy of 2025-01-20 at web.archive.org. The name "collaboration diagram" does not appear in UML 2.5.1; it rests on this source.
- [MER-1] Mermaid, flowcharts: https://mermaid.js.org/syntax/flowchart.html

The labels with brackets, `&#91;`, the joined messages, the wrapped message and the example were rendered with Mermaid 12.4.1, which has no communication diagram type.
