# C4 diagrams

Use this reference to choose, build and review the container, component and code diagrams of the C4 model. Sourced rules carry a marker such as [C4-1]; the URLs are at the end. Those marked **Skill guideline** are the skill's own decisions, not part of a standard. Level 1, the system context diagram, is in `context-diagrams.md` and is not repeated here.

## Definition and purpose

The C4 model describes the static structure of a software system with four abstractions: a software system is made up of one or more containers, each container contains one or more components, and each component is implemented by one or more code elements [C4-1]. Each abstraction has its diagram, and the four diagrams work as levels of zoom [C4-10].

| Level | Diagram | Scope | Main elements | Recommended by C4 |
|---|---|---|---|---|
| 1 | System context | See `context-diagrams.md` | | |
| 2 | Container | A single software system | Its containers, plus the people and software systems directly connected to them [C4-4] | Yes, for all teams [C4-4] |
| 3 | Component | A single container | Its components, plus the containers, people and software systems directly connected to them [C4-5] | Only if it adds value [C4-5] |
| 4 | Code | A single component | Classes, interfaces, functions, database tables [C4-6] | No: most IDEs generate it on demand [C4-6] |

Not all four levels are needed: the context and container diagrams are sufficient for most teams [C4-10]. The audience of level 2 is technical people inside and outside the team; that of levels 3 and 4 is architects and developers [C4-4][C4-5][C4-6].

The C4 model covers static structure only. It leaves out business processes, workflows, state machines and data models [C4-11], and the container diagram says very little about clustering, load balancers or replication, which belong to a deployment diagram [C4-4].

## The abstractions

- **Container:** an application or a data store; something that needs to be running for the system to work. It is not a Docker container. Examples: a server-side web application, a single-page application, a mobile app, a console application, a serverless function, a database schema, a bucket, a file system [C4-2].
- **Component:** a grouping of related functionality behind a well-defined interface. It is not separately deployable: all the components of a container run in the same process space [C4-3].

| Case | Treatment |
|---|---|
| Server-side web application that mostly generates HTML | One container [C4-2] |
| Server plus a significant JavaScript application in the browser | Two containers: they are separate process spaces [C4-2] |
| JAR, assembly, DLL, module, package, namespace, folder | Typically neither a container [C4-2] nor a component [C4-3]: they organize the code |
| Managed storage that the team controls, such as S3 or RDS | Container [C4-2] |
| Message bus or broker | Not a container. Each queue or topic is one, as a data store; or omit it and write "via" and its name on the relationship [C4-8] |
| Microservices that one team owns | Each one is a group of containers, such as an API and its database schema, inside the system boundary [C4-9] |
| Microservices that separate teams own | Each one is a software system [C4-9] |
| Library, framework or SDK | The C4 model is designed for software systems; UML may fit a library better [C4-11]. Name them in the technology of the element (skill guideline) |

## Choosing the diagram

This whole section is a **skill guideline**.

| Need | Diagram |
|---|---|
| The system and its neighbors | System context. See `context-diagrams.md` |
| Applications and data stores of one system, their technology and how they communicate | C4 container diagram |
| Parts of one application and their responsibilities | C4 component diagram |
| Classes of one component | Class diagram: it is the C4 code level. See `class-diagrams.md` |
| Replaceable units with provided and required interfaces | UML component diagram. See `component-diagrams.md` |
| How the elements collaborate at run time for one feature | Sequence diagram. See `sequence-diagrams.md`. C4 calls it a dynamic diagram and accepts the sequence style [C4-12] |
| Events between services, sagas | See `event-driven-diagrams.md` |
| Where each container runs | Deployment diagram. See `deployment-diagrams.md` |

Draw level 2 by default. Draw level 3 only for the container that the question is about, and level 4 only for a component that is important or complex.

## Construction rules

**Sourced**

- C4 prescribes no notation [C4-7]. The rules for the title, the legend, the element types, the labels and the arrow direction are in "Notation" in `context-diagrams.md`.
- Every container and every component states its technology, and every relationship between containers states its technology or protocol [C4-7].
- A container diagram shows one software system: its containers, and the people and external systems directly connected to them [C4-4].
- A component diagram shows one container: its components, and the other containers, people and external systems directly connected to them [C4-5].
- Leave out deployment detail; it varies from one environment to another [C4-4].
- A queue or topic can receive the arrows of both its producers and its consumers, or carry the messages from left to right; both tell the same story. A line style or a color may tell messages from API calls [C4-8]. Explain both in the legend.
- When each microservice is a software system, decide who owns each queue or topic before drawing it [C4-8].
- If one diagram becomes cluttered, split it into several at the same level of abstraction, for example one per service with its inbound and outbound dependencies [C4-11].

**Skill guideline**

- Write each element as name, `[Container: technology]` or `[Component: technology]`, and responsibility, on three lines. Write each relationship as intent and, on a second line, `[protocol]`.
- One level per diagram. No components in a container diagram, and no classes in a component diagram.
- Draw the boundary of the system, or of the container at level 3, and write its name and type on it.
- Say how the code was grouped into components: by controller, by feature, by interface and its implementations. C4 says the strategy varies from codebase to codebase [C4-3].
- With more than about ten elements inside the boundary, split the diagram.
- For one module of a modular monolith, the outer boundary is still the container. Draw the module as an inner frame with its components, and the components of other modules that they use inside the container but outside that frame:

```mermaid
---
title: "Component diagram: Store, orders module (current)"
config:
  look: classic
---
flowchart LR
    subgraph app["Store application #91;Container: Java#93;"]
        subgraph orders["orders #91;Module#93;"]
            svc["Order service<br/>#91;Component: Java#93;<br/>Applies the order rules"]
            repo["Order repository<br/>#91;Component: JDBC#93;<br/>Reads and writes orders"]
        end
        pay["Payment service<br/>#91;Component: Java#93;<br/>Charges orders<br/>Module payments"]
    end
    db[("Orders database<br/>#91;Container: PostgreSQL schema#93;")]
    svc -->|"Saves orders with"| repo
    svc -->|"Requests charges from"| pay
    repo -->|"Reads from and writes to<br/>#91;JDBC#93;"| db
```

## Deriving the diagram from the code

This whole section is a **skill guideline**. A folder name is not evidence.

Set the system boundary with "Deriving the context from the code" in `context-diagrams.md`. Confirm each relationship with a call, a query or a message in the code. For level 3, choose one container, group its code and follow the calls between the groups.

| What to look for | What it represents |
|---|---|
| `main` functions, server start-up, `ENTRYPOINT` or `CMD` of a `Dockerfile`, services of a Compose file, `Procfile`, function and job definitions | Application containers |
| A front end with its own build and entry page | Client-side container, separate from its server |
| Connection settings, migrations, ORM configuration, bucket and cache clients | Data store containers and their technology |
| Queue and topic names in producers, consumers and broker configuration | One container per queue or topic |
| HTTP or gRPC clients, base URLs, drivers, producers and consumers | Relationships and their protocol |
| Controllers or route modules, services, repositories, clients of external systems, interfaces with their implementations, dependency injection configuration | Candidate components and their relationships |

In a compiled Java or Kotlin project, the module map shows which build module uses which. A module is not a container, but it is evidence for the components. See `code-graph.md`.

The repository does not show the containers that live in other repositories, who else uses a shared database or topic, or what was created by hand in the cloud. A manifest shows what can be deployed, not what is running. Ask, or declare it as a limitation.

## Evidence and uncertainty

This whole section is a **skill guideline**.

- Accompany the diagram with a table: element or relationship, evidence (`file:symbol`) and status: verified, inferred or unverified.
- Draw an inferred relationship with a dashed line and write "(inferred)" in its label. Write "(inferred)" in the name of an unconfirmed element.
- A configured connection that is optional or conditional is not inferred: keep the solid line and state the condition in the text, such as "(only if `METRICS_URL` is set)".
- Say in the title whether the structure is the current or the proposed one. Do not copy hosts, accounts or credentials.

If the user asked only for the diagram, omit the table and mention only what is inferred or unverified.

## Writing it in Mermaid

Use a `flowchart`, as for the context diagram (`context-diagrams.md`). Mermaid also has `C4Container` and `C4Component` [MER-1]; use them only when the user asks for that syntax, because of the failures listed below.

- Write brackets as `#91;` and `#93;`, and put every text in double quotes.
- The boundary is a `subgraph` with the name and the type in its title. A database is `id[("…")]`. A queue or topic is `id["…"]` and, on another line, `id@{ shape: das }`, available since Mermaid 11.3.0 [MER-2]. A `label` inside `@{ }` is read as Markdown: `**x**` becomes bold and loses the asterisks, **with no error**.
- Add `look: classic` in the front matter: with the default look, a dashed arrow that another arrow crosses can be drawn solid. See "Writing it in Mermaid" in `flow-diagrams.md`.
- `flowchart LR` kept the arrows off the boundary title in the examples; with `TB`, an arrow that enters the boundary from above crosses its title.

Seen in `C4Container` and `C4Component`. **None of these raises an error:**

- A second `Rel` between the same two elements, in the same direction, replaces the first one. Two relationships in opposite directions print their labels on top of each other.
- There is no dashed relationship: `UpdateRelStyle(a, b, $lineStyle="dashed")` is ignored. Its documented parameters are only the colors and the label offsets [MER-1].
- A second element with the same alias replaces the first one.
- Labels are drawn without a background, over boxes, lines and the boundary title, and lines cross boxes. The layout is not automatic: it follows the order of the statements [MER-1].
- An external system reads "[Software System]", like an internal one; only the color differs.

## Examples

These systems are fictitious: in a real project, each solid arrow needs evidence.

```mermaid
---
title: "Container diagram: Store (current)"
config:
  look: classic
---
flowchart LR
    buyer("Buyer<br/>#91;Person#93;<br/>Buys products")
    subgraph store["Store #91;Software system#93;"]
        web["Web application<br/>#91;Container: TypeScript, React#93;<br/>Shows the catalog and takes orders"]
        api["Orders API<br/>#91;Container: Java, Spring Boot#93;<br/>Validates and saves orders"]
        db[("Orders database<br/>#91;Container: PostgreSQL schema#93;<br/>Stores orders and their lines")]
        events["order-events<br/>#91;Container: Kafka topic#93;<br/>Carries the order events"]
        events@{ shape: das }
        worker["Notification worker<br/>#91;Container: Java#93;<br/>Sends order confirmations"]
    end
    pay["Payment gateway<br/>#91;External system#93;<br/>Authorizes charges"]
    buyer -->|"Places orders in<br/>#91;HTTPS#93;"| web
    web -->|"Sends orders to<br/>#91;JSON/HTTPS#93;"| api
    api -->|"Reads from and writes to<br/>#91;JDBC#93;"| db
    api -->|"Requests charges from<br/>#91;JSON/HTTPS#93;"| pay
    api -->|"Publishes OrderPlaced to<br/>#91;Kafka#93;"| events
    worker -.->|"Consumes OrderPlaced from<br/>#91;Kafka#93; (inferred)"| events
```

```mermaid
---
title: "Component diagram: Store, Orders API (current)"
config:
  look: classic
---
flowchart LR
    web["Web application<br/>#91;Container: TypeScript, React#93;"]
    subgraph api["Orders API #91;Container: Java, Spring Boot#93;"]
        ctl["Order controller<br/>#91;Component: Spring MVC#93;<br/>Receives order requests"]
        svc["Order service<br/>#91;Component: Spring bean#93;<br/>Applies the order rules"]
        repo["Order repository<br/>#91;Component: Spring Data JPA#93;<br/>Reads and writes orders"]
        gw["Payment client<br/>#91;Component: Spring bean#93;<br/>Calls the payment gateway"]
    end
    db[("Orders database<br/>#91;Container: PostgreSQL schema#93;")]
    pay["Payment gateway<br/>#91;External system#93;"]
    web -->|"Sends orders to<br/>#91;JSON/HTTPS#93;"| ctl
    ctl -->|"Places orders with"| svc
    svc -->|"Saves orders with"| repo
    svc -.->|"Requests charges with (inferred)"| gw
    repo -->|"Reads from and writes to<br/>#91;JDBC#93;"| db
    gw -->|"Requests charges from<br/>#91;JSON/HTTPS#93;"| pay
```

Legend for both: rounded box, person; box, the element whose type is in its text; cylinder, data store; horizontal cylinder, queue or topic; frame, boundary of the element named in its title. Arrow: from whoever initiates the interaction, or from whoever publishes or consumes to the topic. Dashed arrow: inferred.

## Generating the diagram with the script

`scripts/generate_model_diagram.py` draws the container or the component diagram from a JSON model that you write, as Mermaid (`.mmd`) and Markdown with a legend, a table of elements and a table of relationships, each with its status and evidence. It needs no Graphviz. It checks the model and draws it; it does not read the code.

```json
{
  "type": "c4-container",
  "title": "Container diagram: Store (current)",
  "elements": [
    {"id": "buyer", "kind": "person", "name": "Buyer", "description": "Buys products", "status": "verified", "evidence": "web/README.md:users"},
    {"id": "store", "kind": "system", "name": "Store", "status": "verified", "evidence": "compose.yml"},
    {"id": "web", "kind": "container", "parent": "store", "name": "Web application", "technology": "TypeScript, React", "description": "Shows the catalog and takes orders", "status": "verified", "evidence": "web/package.json"},
    {"id": "api", "kind": "container", "parent": "store", "name": "Orders API", "technology": "Java, Spring Boot", "description": "Validates and saves orders", "status": "verified", "evidence": "api/build.gradle"},
    {"id": "db", "kind": "database", "parent": "store", "name": "Orders database", "technology": "PostgreSQL schema", "description": "Stores orders and their lines", "status": "verified", "evidence": "api/db/migration"},
    {"id": "events", "kind": "queue", "parent": "store", "name": "order-events", "technology": "Kafka topic", "description": "Carries the order events", "status": "verified", "evidence": "api/application.yml:topics.orders"},
    {"id": "worker", "kind": "container", "parent": "store", "name": "Notification worker", "technology": "Java", "description": "Sends order confirmations", "status": "verified", "evidence": "worker/build.gradle"},
    {"id": "pay", "kind": "external", "name": "Payment gateway", "description": "Authorizes charges", "status": "verified", "evidence": "api/application.yml:payment.url"}
  ],
  "relationships": [
    {"from": "buyer", "to": "web", "label": "Places orders in", "technology": "HTTPS", "status": "verified", "evidence": "web/src/checkout.tsx:Checkout"},
    {"from": "web", "to": "api", "label": "Sends orders to", "technology": "JSON/HTTPS", "status": "verified", "evidence": "web/src/api.ts:createOrder"},
    {"from": "api", "to": "db", "label": "Reads from and writes to", "technology": "JDBC", "status": "verified", "evidence": "api/OrderRepository.java"},
    {"from": "api", "to": "pay", "label": "Requests charges from", "technology": "JSON/HTTPS", "status": "verified", "evidence": "api/PaymentClient.java:charge"},
    {"from": "api", "to": "events", "label": "Publishes OrderPlaced to", "technology": "Kafka", "status": "verified", "evidence": "api/OrderPublisher.java:publish"},
    {"from": "worker", "to": "events", "label": "Consumes OrderPlaced from", "technology": "Kafka", "status": "inferred"}
  ]
}
```

```json
{
  "type": "c4-component",
  "title": "Component diagram: Store, Orders API (current)",
  "elements": [
    {"id": "web", "kind": "container", "name": "Web application", "technology": "TypeScript, React", "status": "verified", "evidence": "web/package.json"},
    {"id": "api", "kind": "container", "name": "Orders API", "technology": "Java, Spring Boot", "status": "verified", "evidence": "api/build.gradle"},
    {"id": "ctl", "kind": "component", "parent": "api", "name": "Order controller", "technology": "Spring MVC", "description": "Receives order requests", "status": "verified", "evidence": "api/OrderController.java"},
    {"id": "svc", "kind": "component", "parent": "api", "name": "Order service", "technology": "Spring bean", "description": "Applies the order rules", "status": "verified", "evidence": "api/OrderService.java"},
    {"id": "repo", "kind": "component", "parent": "api", "name": "Order repository", "technology": "Spring Data JPA", "description": "Reads and writes orders", "status": "verified", "evidence": "api/OrderRepository.java"},
    {"id": "gw", "kind": "component", "parent": "api", "name": "Payment client", "technology": "Spring bean", "description": "Calls the payment gateway", "status": "verified", "evidence": "api/PaymentClient.java"},
    {"id": "db", "kind": "database", "name": "Orders database", "technology": "PostgreSQL schema", "status": "verified", "evidence": "api/db/migration"},
    {"id": "pay", "kind": "external", "name": "Payment gateway", "status": "verified", "evidence": "api/application.yml:payment.url"}
  ],
  "relationships": [
    {"from": "web", "to": "ctl", "label": "Sends orders to", "technology": "JSON/HTTPS", "status": "verified", "evidence": "web/src/api.ts:createOrder"},
    {"from": "ctl", "to": "svc", "label": "Places orders with", "status": "verified", "evidence": "api/OrderController.java:create"},
    {"from": "svc", "to": "repo", "label": "Saves orders with", "status": "verified", "evidence": "api/OrderService.java:place"},
    {"from": "svc", "to": "gw", "label": "Requests charges with", "status": "inferred"},
    {"from": "repo", "to": "db", "label": "Reads from and writes to", "technology": "JDBC", "status": "verified", "evidence": "api/OrderRepository.java"},
    {"from": "gw", "to": "pay", "label": "Requests charges from", "technology": "JSON/HTTPS", "status": "verified", "evidence": "api/PaymentClient.java:charge"}
  ]
}
```

```bash
python "<skill>/scripts/generate_model_diagram.py" \
  --input ./containers.json \
  --output ./containers \
  --format md
```

The paths in the examples are fictitious.

- `type` is `c4-container` or `c4-component`. `type`, `title` and `elements` are required; `notes` is a list of sentences written under the legend of the `.md` file, such as how the code was grouped into components.
- Each element has `id`, `kind` and `name`, and may have `parent`, `description` (`system` and `module` do not accept it), `status` and `evidence`. The kinds of `c4-container` are `system` (the boundary), `container`, `database`, `queue`, `person` and `external`; those of `c4-component` are `container` (the boundary, and the other containers), `component`, `module` (the inner frame of a modular monolith), `database`, `queue`, `person` and `external`. Containers and components require `technology`; a person and an external system take none. The script writes the types in brackets.
- Elements and relationships take `status`: `verified`, `inferred` or `unverified`, which is the default. `verified` requires `evidence`. Any other status is written in the text, and a relationship is also drawn dashed.
- Each relationship has `from`, `to` and `label`, and `technology` for its protocol, required when both ends are a component, a container, a database or a queue, unless both are components: a component stands for its container.
- The script rejects, with exit code 2 and no output, more or less than one boundary with elements inside, a container outside the system, a component or a module outside the container, an element inside the boundary without `description`, an element outside it that nothing inside connects to, a missing technology or protocol, an arrow to a box, a relationship without a label, an unknown or repeated key and a `verified` item without evidence. It warns above ten elements inside the boundary.
- More than 500 relationships or 50000 characters is exit code 1: split the model.
- **The script does not check whether the evidence is true**, or whether something is a container or a component. Review the model and look at the rendered diagram.
- `--format` chooses `mmd` or `md`. `--output` is relative to the current directory and defaults to `model-diagram`. `--lang` chooses the language of the fixed texts; the texts of the model are drawn as written.

## Common mistakes

- Calling a Docker container, a JAR or a build module a C4 container.
- Drawing one component per class, or one per folder.
- Drawing the message bus as a box in the middle, which hides who talks to whom.
- Mixing levels: a class next to a database, or a component outside its container.
- Leaving out the technology of a container or the protocol of a relationship.
- Showing replicas, load balancers or regions: that is a deployment diagram (`deployment-diagrams.md`).

## Review checklist

- Does the title state the diagram type, the scope and whether it is current or proposed?
- Is there one level, with one system (level 2) or one container (level 3) inside the boundary?
- Does each element have a name, a type, a technology and a responsibility?
- Is each container something that runs or stores data, and each component a group of code inside one container?
- Does each arrow have one direction, a label that states the intent and, between containers, a protocol?
- Is each queue or topic drawn or named, instead of a bus?
- Does each element and relationship have evidence or is it marked "(inferred)"?
- Is there a legend, and was the diagram rendered and checked for dashed lines and complete texts?

C4 publishes a longer checklist for any diagram; `context-diagrams.md` cites it.

## Sources

Checked against the original text on 2026-12-27. All the [C4] pages belong to the C4 model site of Simon Brown.

- [C4-1] Abstractions: https://c4model.com/abstractions and https://c4model.com/abstractions/code
- [C4-2] Container: https://c4model.com/abstractions/container
- [C4-3] Component: https://c4model.com/abstractions/component
- [C4-4] Container diagram: https://c4model.com/diagrams/container
- [C4-5] Component diagram: https://c4model.com/diagrams/component
- [C4-6] Code diagram: https://c4model.com/diagrams/code
- [C4-7] Notation: https://c4model.com/diagrams/notation
- [C4-8] Queues and topics: https://c4model.com/abstractions/queues-and-topics
- [C4-9] Microservices: https://c4model.com/abstractions/microservices
- [C4-10] Diagrams: https://c4model.com/diagrams
- [C4-11] Frequently asked questions: https://c4model.com/faq
- [C4-12] Dynamic diagram: https://c4model.com/diagrams/dynamic
- [MER-1] Mermaid, C4 diagrams: https://mermaid.js.org/syntax/c4.html
- [MER-2] Mermaid, flowcharts: https://mermaid.js.org/syntax/flowchart.html

The two examples, `C4Container`, `C4Component` and each failure listed in "Writing it in Mermaid" were rendered with Mermaid 12.4.1. The table of what to look for in the code is a skill guideline and was not checked against the documentation of each tool.
