# Event-driven diagrams

Use this reference to choose, build and review saga diagrams, event flow diagrams and event storming boards. Sourced rules carry a marker such as [RIC-1]; the URLs are at the end. Those marked **Skill guideline** are the skill's own decisions, not part of a standard. None of the three is a standard notation: the sources define the concepts, and the way to draw them is the skill's.

## Definition and purpose

When the parts of a system communicate through events, the flow that runs over them is not explicit in any program text, and it is easy to lose sight of it [FOW-1]. These diagrams make that flow visible. They answer these questions:

- Which service publishes each event, through which topic or queue, and which services consume it?
- In which order do the local transactions of a business transaction run, and what undoes them when one fails?
- Which events, commands and policies make up a business process?

They do not define the patterns. CQRS, event-driven architecture and the transactional outbox are in `architecture-patterns.md`.

## Choosing the diagram

This whole section is a **skill guideline**.

| Need | Diagram | Mermaid type |
|---|---|---|
| The steps of one saga in order, with a failure and its compensations | Saga diagram | `sequenceDiagram` |
| Who publishes, through which topic or queue, and who consumes; outbox, retries, dead letters | Event flow diagram | `flowchart` |
| A business process as events, commands and policies, as the domain experts tell it | Event storming board | `flowchart` |
| The write side and the read side of a CQRS design that are synchronized by events | Event flow diagram: command, write model, event, projection, read model. Draw the query as an arrow from the client to the read model, labeled with the query. | `flowchart` |
| Messages of one scenario with no compensation | Sequence diagram. See `sequence-diagrams.md` | |
| Applications, topics and data stores as static structure | C4 container diagram. See `c4-diagrams.md` | |
| The states that an order or a saga goes through | State machine diagram. See `state-diagrams.md` | |
| Tasks of a business process, who performs them and the messages between participants, in BPMN notation | BPMN. See `bpmn-diagrams.md` | `swimlane-beta` |

## Saga diagram

**Sourced**

- A saga is a sequence of local transactions that implements a business transaction spanning several services. Either all the steps complete or, if one fails because it violates a business rule, compensating transactions undo the completed ones [RIC-1]. The original paper defined it for long lived transactions in a database system [GAR-1].
- Each transaction Ti has a compensating transaction Ci that undoes it from a semantic point of view; it does not necessarily return the database to its previous state. The system runs either T1 … Tn, or T1 … Tj followed by Cj … C1 [GAR-1]: compensations run in reverse order.
- Other transactions can see the effects of a partial saga execution [GAR-1]. A saga has no isolation [RIC-1].
- There are two ways to coordinate it. In choreography, each local transaction publishes domain events that trigger local transactions in other services. In orchestration, an orchestrator tells the participants which local transactions to execute [RIC-1].
- Each service must update its database and publish its message atomically, with event sourcing or a transactional outbox [RIC-1].
- A client that starts the saga with a synchronous request needs a way to learn the outcome: a late response, polling or a notification [RIC-1].

**Skill guideline**

- One saga per diagram. The title names it, says whether it is a choreography or an orchestration and whether it is the current or the proposed behavior.
- Participants: the services, and each topic in a choreography or the orchestrator in an orchestration. Every message is asynchronous except the request that starts the saga and its response.
- Write each local transaction as a note over its service, numbered T1, T2 and so on, and each compensation as C1 with the transaction it compensates.
- Draw at least one failure, in an `alt` with the business rule as guard, with every compensation it triggers.
- In an orchestration, name the messages "Command:" and "Reply:".

## Event flow diagram

**Sourced**

- With a transactional outbox, the service stores the message in its database in the same transaction as the business change, and a separate process, the message relay, sends it to the broker. Messages must reach the broker in the order in which the service sent them [RIC-2].
- A broker that guarantees at-least-once delivery can invoke a consumer repeatedly for the same message, so the consumer must be idempotent, for example by recording the IDs of the processed messages [RIC-3].

**Skill guideline**

- The arrow follows the event: from the publisher to the topic and from the topic to each consumer. Its label is the name of the event. Number the labels when the order matters.
- Draw each topic or queue, not the broker, as "The abstractions" in `c4-diagrams.md` explains.
- Write the role of each node in its text: `[publisher]`, `[consumer group: name]`, `[topic, key: field]`, `[dead-letter topic]`.
- A table that the code uses as a queue is a `[("…")]` node with the role `[table used as queue]`. A failed event that stays in its table is a status named in the text of that node, not a dead-letter topic.
- Write what the code shows about ordering, idempotency, retries and dead letters on the node or the label that it affects. If the code shows nothing, say so outside the diagram; never draw a guarantee that you did not find.

## Event storming board

Event storming is a workshop format for exploring business domains [BRA-1]. Its board is a timeline that runs from left to right [DDD-1]. Its three levels are big picture, process modelling and software design [DDD-1].

| Element | Meaning | Sticky note |
|---|---|---|
| Domain event | Something meaningful that happened in the domain [BRA-1], written as a verb in the past tense [DDD-1] | Orange [BRA-1] |
| Command, or action | A decision or an intent, started by an actor or by an automated process [DDD-1] | Blue [BRA-1] |
| Actor | A person, a team or a department involved around an event [DDD-1] | Small yellow [DDD-1] |
| Policy | "Whenever X happens, we do Y", between an event and a command [DDD-1] | Lilac [DDD-1] |
| System | A deployable IT system [DDD-1] | Pink [DDD-1] |
| Query model, or information | What an actor needs in order to decide [DDD-1] | Green [DDD-1] |
| Constraint, formerly aggregate | A restriction that applies when a command is performed [DDD-1]; in 2013 the aggregate was the part that receives a command and decides whether to execute it [BRA-1] | Pale yellow [DDD-1] |
| Hotspot | A conflict, a question or a pain point [DDD-1] | Neon pink [DDD-1] |

**Skill guideline**

- Write the type in the text of every note, as in the example. The color repeats it and is never the only signal.
- The board records what people said in a workshop. If you derive it from the code, say so in the title, and add a hotspot for each question that the code does not answer.
- Join the notes with plain lines only to keep them in order; they are not calls.

## Deriving the diagrams from the code

This whole section is a **skill guideline**.

| What to look for | What it represents |
|---|---|
| Calls to a producer or publisher client, event classes and schemas, AsyncAPI files | Publishers, events and topics |
| Listener annotations, subscriptions, handler registrations, consumer group names | Consumers |
| Topic, queue and exchange names in the configuration and in infrastructure code | Topics and queues |
| An outbox table in the migrations, a relay job or a change data capture connector | Outbox |
| Saga or process manager classes, status fields such as `PENDING`, handlers that cancel, refund, release or reject | Orchestrator, local transactions and compensations |
| Tables of processed messages, unique keys on a message ID, upserts | Idempotency |
| Message or partition keys, FIFO group IDs | Ordering |
| Retry policies and dead-letter settings | Retries and dead letters |

Follow one event from the line that publishes it to every handler that consumes it, and read the handlers; do not deduce a step from the name of an event.

The repository does not show the consumers that live in other repositories, the subscriptions created by hand, the delivery guarantee that the broker is configured with, or whether a compensation really undoes its transaction. Ask, or declare it as a limitation.

## Evidence and uncertainty

This whole section is a **skill guideline**.

- Accompany the diagram with a table: message or event, publisher, consumer, evidence (`file:symbol`) and status: verified, inferred or unverified.
- In a saga diagram the dashed line means reply: write "(inferred)" in the text of the message. In an event flow diagram, draw the inferred arrow dashed and write "(inferred)" in its label.
- If the user asked only for the diagram, omit the table and mention only what is inferred or unverified.

## Writing it in Mermaid

- Saga: the rules of "Writing it in Mermaid" in `sequence-diagrams.md` apply. `participant T@{ "type": "queue" } as order-events` draws the topic as a horizontal cylinder [MER-1]. Use a note for a local transaction: the text of a message from a participant to itself is crossed by the lifeline. Keep each line of a note to about 18 characters and break it with `<br/>`: a longer line sticks out of its box.
- Event flow and event storming: add `look: classic` in the front matter, as in the examples; see "Writing it in Mermaid" in `flow-diagrams.md`. A topic is `id["…"]` and, on another line, `id@{ shape: das }`, available since Mermaid 11.3.0 [MER-2]; a `label` inside `@{ }` is read as Markdown. Write brackets as `#91;` and `#93;`.
- Mermaid has an `eventmodeling` type [MER-3]. It draws event modeling, another method, which describes a system as one timeline without branches [EM-1]. Do not use it for event storming: it has only five element types (`ui`, `processor`, `command`, `readmodel`, `event`), a name cannot contain spaces, and commands and read models share a lane and differ only in color. The `title` of the front matter is not drawn, and **it raises no error**.

## Examples

These systems are fictitious: in a real project, each message needs evidence.

```mermaid
---
title: "Create order saga, choreography: current behavior"
---
sequenceDiagram
    autonumber
    actor Buyer as Buyer
    participant Orders as Order service
    participant Topic@{ "type": "queue" } as order-events
    participant Customers as Customer service
    Buyer->>Orders: POST /orders
    Note over Orders: T1: create order<br/>as PENDING
    Orders-->>Buyer: 202 Accepted, order id
    Orders-)Topic: OrderCreated
    Topic-)Customers: OrderCreated
    alt credit available
        Note over Customers: T2: reserve credit
        Customers-)Topic: CreditReserved
        Topic-)Orders: CreditReserved
        Note over Orders: T3: approve order
    else credit limit exceeded
        Customers-)Topic: CreditLimitExceeded
        Topic-)Orders: CreditLimitExceeded
        Note over Orders: C1: reject order<br/>(compensates T1)
    end
```

```mermaid
---
title: "Order events: current flow"
config:
  look: classic
---
flowchart LR
    orders["Order service<br/>#91;publisher#93;"]
    outbox[("outbox table<br/>#91;orders database#93;")]
    relay["Message relay<br/>#91;publisher#93;"]
    topic["order-events<br/>#91;topic, key: order id#93;"]
    topic@{ shape: das }
    customers["Customer service<br/>#91;consumer group: customers#93;"]
    mail["Notification service<br/>#91;consumer group: mail#93;"]
    dlq["order-events.dlq<br/>#91;dead-letter topic#93;"]
    dlq@{ shape: das }
    orders -->|"1. Saves OrderCreated<br/>in the order transaction"| outbox
    outbox -->|"2. Unsent rows,<br/>read by polling"| relay
    relay -->|"3. Publishes OrderCreated"| topic
    topic -->|"4. OrderCreated<br/>(idempotent: processed_messages)"| customers
    topic -.->|"4. OrderCreated<br/>(consumer inferred)"| mail
    customers -->|"After 3 failed attempts"| dlq
```

```mermaid
---
title: "Event storming, process level: place an order (from a workshop)"
config:
  look: classic
---
flowchart LR
    a1["Actor:<br/>Buyer"]:::actor
    c1["Command:<br/>Place order"]:::command
    e1["Event:<br/>Order placed"]:::event
    p1["Policy:<br/>Whenever an order is placed,<br/>reserve credit"]:::policy
    c2["Command:<br/>Reserve credit"]:::command
    s1["System:<br/>Customer service"]:::system
    e2["Event:<br/>Credit reserved"]:::event
    e3["Event:<br/>Credit limit exceeded"]:::event
    h1["Hotspot:<br/>Who tells the buyer<br/>about the rejection?"]:::hotspot
    a1 --- c1 --- e1 --- p1 --- c2 --- s1
    s1 --- e2
    s1 --- e3 --- h1
    classDef actor fill:#fff27a,color:#000,stroke:#000
    classDef command fill:#6cb7f5,color:#000,stroke:#000
    classDef event fill:#ff9d48,color:#000,stroke:#000
    classDef policy fill:#d7b8f3,color:#000,stroke:#000
    classDef system fill:#f8bbd9,color:#000,stroke:#000
    classDef hotspot fill:#ff4f9a,color:#000,stroke:#000
```

Legend of the saga: solid line with filled arrowhead, synchronous call; open arrowhead, asynchronous message; dashed line, reply; note, local transaction (T) or compensation (C); cylinder, topic. Legend of the flow: box, service; cylinder, table; horizontal cylinder, topic; arrow, the event in the direction it travels; dashed arrow, inferred.

## Generating the diagram with the script

`scripts/generate_model_diagram.py` draws the event flow diagram, not a saga or an event storming board, from a JSON model that you write, as Mermaid (`.mmd`) and Markdown with a legend and a table of messages with their status and evidence. It needs no Graphviz. It checks the model and draws it; it does not read the code.

```json
{
  "type": "events",
  "title": "Order events: current flow",
  "elements": [
    {"id": "orders", "kind": "service", "name": "Order service", "detail": "[publisher]"},
    {"id": "outbox", "kind": "store", "name": "outbox table", "detail": "[orders database]"},
    {"id": "relay", "kind": "service", "name": "Message relay", "detail": "[publisher]"},
    {"id": "topic", "kind": "topic", "name": "order-events", "detail": "[topic, key: order id]"},
    {"id": "customers", "kind": "service", "name": "Customer service", "detail": "[consumer group: customers]"},
    {"id": "mail", "kind": "service", "name": "Notification service", "detail": "[consumer group: mail]"},
    {"id": "dlq", "kind": "topic", "name": "order-events.dlq", "detail": "[dead-letter topic]"}
  ],
  "relationships": [
    {"from": "orders", "to": "outbox", "label": "1. Saves OrderCreated in the order transaction", "status": "verified", "evidence": "orders/OrderService.java:create"},
    {"from": "outbox", "to": "relay", "label": "2. Unsent rows, read by polling", "status": "verified", "evidence": "relay/Poller.java:poll"},
    {"from": "relay", "to": "topic", "label": "3. Publishes OrderCreated", "status": "verified", "evidence": "relay/Poller.java:publish"},
    {"from": "topic", "to": "customers", "label": "4. OrderCreated (idempotent: processed_messages)", "status": "verified", "evidence": "customers/OrderCreatedListener.java:on"},
    {"from": "topic", "to": "mail", "label": "4. OrderCreated", "status": "inferred"},
    {"from": "customers", "to": "dlq", "label": "After 3 failed attempts", "status": "verified", "evidence": "customers/application.yml:retry"}
  ]
}
```

```bash
python "<skill>/scripts/generate_model_diagram.py" \
  --input ./events.json \
  --output ./events \
  --format md
```

The paths in the example are fictitious.

- `type` is `events`. `type`, `title` and `elements` are required; `notes` is a list of sentences written under the legend of the `.md` file, such as what the code does not show about ordering or retries.
- Each element has `id`, `kind` (`service`, `store` or `topic`) and `name`, and may have `detail`, a second line for its role.
- Each relationship has `from`, `to`, `label`, `status` (`verified`, `inferred` or `unverified`, which is the default) and `evidence`, required by `verified`. Any other status is written in the text and drawn dashed. Mermaid wraps a long label; the script takes no line breaks.
- The script rejects, with exit code 2 and no output, a relationship without a label, an unknown or repeated key and a `verified` relationship without evidence.
- More than 500 arrows or 50000 characters is exit code 1: split the model.
- **The script does not check whether the evidence is true**, or whether a guarantee written in a text exists. Review the model and look at the rendered diagram.
- `--format` chooses `mmd` or `md`. `--output` is relative to the current directory and defaults to `model-diagram`. `--lang` chooses the language of the fixed texts; the texts of the model are drawn as written.

## Common mistakes

- Drawing the events of a saga as synchronous calls with replies.
- Showing only the successful path, with no failure and no compensation.
- Drawing the compensations in the order of the transactions instead of the reverse order.
- Drawing a broker in the middle instead of each topic, so that nobody can tell who consumes what.
- Writing "exactly once", "ordered" or "idempotent" on a diagram when the code does not show it.
- Presenting an event storming board derived from the code as if a workshop had produced it.
- Telling the types of the notes apart only by their color.

## Review checklist

- Does the title name the saga or the flow, its kind and whether it is current or proposed?
- Can the reader tell who publishes and who consumes each event, and through which topic?
- Does the saga show a failure, and a compensation for every completed transaction that needs one, in reverse order?
- Is every statement about order, idempotency, retries or dead letters backed by the code?
- Does every note of an event storming board state its type in its text?
- Does each message have evidence or is it marked "(inferred)", and are the consumers outside the repository declared as unknown?
- Was the diagram rendered and checked for dashed lines, cut texts and missing notes?

## Sources

Checked against the original text on 2026-12-27.

- [GAR-1] Hector Garcia-Molina and Kenneth Salem, "Sagas", ACM SIGMOD 1987. Scanned copy with recognition errors: https://www.cs.cornell.edu/andru/cs711/2002fa/reading/sagas.pdf
- [RIC-1] Chris Richardson, "Pattern: Saga", undated: https://microservices.io/patterns/data/saga.html
- [RIC-2] Chris Richardson, "Pattern: Transactional outbox", undated: https://microservices.io/patterns/data/transactional-outbox.html
- [RIC-3] Chris Richardson, "Pattern: Idempotent Consumer", undated: https://microservices.io/patterns/communication-style/idempotent-consumer.html
- [FOW-1] Martin Fowler, "What do you mean by 'Event-Driven'?", 2017-02-07: https://martinfowler.com/articles/201701-event-driven.html
- [BRA-1] Alberto Brandolini, "Introducing Event Storming", 2013-11-18. Its author warns that the format has evolved since: http://ziobrando.blogspot.com/2013/11/introducing-event-storming.html
- [DDD-1] Secondary source. ddd-crew, "EventStorming Glossary & Cheat sheet": https://github.com/ddd-crew/eventstorming-glossary-cheat-sheet. Brandolini's book, which it lists among its sources, was not read.
- [EM-1] Adam Dymitruk, "Event Modeling: What is it?", 2019-06-23: https://eventmodeling.org/posts/what-is-event-modeling/
- [MER-1] Mermaid, sequence diagrams: https://mermaid.js.org/syntax/sequenceDiagram.html
- [MER-2] Mermaid, flowcharts: https://mermaid.js.org/syntax/flowchart.html
- [MER-3] Mermaid, event modeling: https://mermaid.js.org/syntax/eventmodeling.html

The three examples, the queue participant, the message to itself, the `label` read as Markdown and the `eventmodeling` failures were rendered with Mermaid 12.4.1. The table of what to look for in the code is a skill guideline and was not checked against the documentation of each framework or broker.
