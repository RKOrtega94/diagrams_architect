# Context diagrams

Use this reference to choose, build and review context diagrams. Sourced rules carry a marker such as [C4-1]; the URLs are at the end. Those marked **Skill guideline** are the skill's own decisions, not part of a standard.

## Definition and purpose

A context diagram shows the system as a black box in the center, surrounded by the people who use it and the systems it interacts with [C4-1][ARC-2]. It delimits what belongs to the system and what stays outside [ARC-1].

It answers these questions:

- Which system is described and what value does it deliver?
- Who uses it?
- Which external systems does it communicate with?
- What is exchanged and in which direction?
- Which responsibilities are its own and which belong to third parties?

Its audience is everybody: technical and non-technical people, inside and outside the team [C4-1]. It is useful at the start of a project to agree on the scope [WIKI-1] and as a starting point for documenting a system [C4-1].

It is not meant to explain internal structure, temporal order, deployment or algorithms.

## Choosing the variant

| Need | Variant | What it shows |
|---|---|---|
| Present a system and its environment | C4 system context | One system, people and directly connected systems |
| See many systems of an organization | C4 system landscape | People and systems of the organization, without one system as the focus [C4-2] |
| Specify which information is exchanged | arc42 business context | Communication partners with their domain inputs and outputs |
| Specify channels, protocols or hardware | arc42 technical context | Channels and how they map to the inputs and outputs |
| Analyze the data that goes in and out | DFD context diagram. See `data-flow-diagrams.md` | A single process, external entities and data flows |
| Analyze threats | DFD with trust boundaries. See `threat-model-diagrams.md` | Entities, flows, processes, data stores and changes of trust |
| Relate domain models and teams | DDD context map | Bounded contexts and their relationships |

Use the C4 system context by default. **Skill guideline.**

### Not to be confused with the DDD context map

They share the word "context", but answer different questions. The DDD map describes the contact between bounded contexts and teams through relationship patterns [DDD-1]. The context diagram places a system in its environment. C4 clarifies that a domain, a bounded context, a business capability or a team are usually not a software system [C4-5].

If the request is ambiguous and the code does not resolve it, ask which of the two is needed.

## C4 system context

**Scope:** a single software system [C4-1].

**Allowed elements:**

- The described system.
- People: users, actors, roles or personas.
- Directly connected external systems. They normally fall outside your responsibility and ownership.

**Detail:** low. People and systems matter, not technologies or protocols [C4-1].

**What a software system is:** something that delivers value to its users, human or not. It is usually built and owned by a single team, which can see its internals. It often matches a repository and what is deployed together [C4-5]. These are hints, not mandatory conditions.

## Business and technical context in arc42

**Business context.** It includes all the communication partners and explains their domain inputs and outputs. It is expressed with a black box diagram, a table of communication partner, inputs and outputs, or both [ARC-1].

**Technical context.** It includes the channels and transmission media, and relates each input or output to its channel [ARC-1]. Protocols such as HTTPS or SSH are shown here and deliberately left out of the business context [ARC-10]. The template allows optionally adding domain-specific formats or protocols to the business context [ARC-1].

Recommendations:

- Accompany the diagram with a table. Keep short labels in the diagram and the explanations in the table [ARC-3].
- In information systems, the infrastructure detail can usually be omitted. If the hardware or the technology is central, include both contexts [ARC-10].
- The technical detail can be deferred to the deployment view [ARC-19]. See `deployment-diagrams.md`.
- In the business context, draw data flows instead of dependencies. The tip is aimed primarily at information systems, and arc42 notes that it is controversial in some teams [ARC-11].
- Point out the risks of the external interfaces: availability, cost, security, volatility or complexity [ARC-4].
- Point out special quality requirements, such as safety, throughput or availability [ARC-14].
- Show indirect dependencies only if they are needed to understand the situation [ARC-13].

arc42 allows combining business and technical information to save documentation [ARC-17]. C4 asks to leave protocols out of the context [C4-1]. Follow C4 by default and add protocols only if the audience needs them. **Skill guideline.**

## DFD context diagram

- A single process represents the whole system [WIKI-2].
- The external entities are all those that communicate with it [WIKI-2].
- Each flow should have a name, unless the transferred information is obvious. At least one of its ends is a process [WIKI-2]. Therefore, no flows are drawn between two external entities.
- Internal data stores are not shown [DFD-1][DFD-2]. They are introduced when the process is decomposed [DFD-1].
- When the process is decomposed, its inputs and outputs are preserved. This is called balancing [DFD-1][DFD-2].

**Ambiguous numbering:** the first decomposition is called "level 0" [DFD-1][DFD-2] or "DFD 0" [WIKI-2]. Wikipedia's sentence "The so-called zero level is followed by DFD 0" can also be read as calling the context diagram the zero level [WIKI-2]. Write "context diagram" in the title to avoid the doubt.

The levels below the context diagram are in `data-flow-diagrams.md`.

## Security and trust boundaries

A trust boundary marks where the level of trust changes as data travels through the application [SEC-2]. It is not necessarily the same as the system boundary, because trust can also change inside it (skill guideline). A network zone or a firewall is often where it changes; `network-diagrams.md` shows them (skill guideline).

OWASP asks for a clear view of trust boundaries, flows, data stores, processes and external entities [SEC-1]. A context diagram covers only a part. Use it to set the scope and continue with a more detailed DFD (`data-flow-diagrams.md`) and its threat analysis (`threat-model-diagrams.md`). Do not present it as a complete threat model.

## Deciding what stays inside or outside

| Case | Treatment |
|---|---|
| The system's own database, queue or bucket | Inside. They do not appear in the context; they are shown as containers |
| Managed service that the team controls, such as S3 or RDS | Inside, even if a third party hosts it. C4 treats it as a container because of the responsibility held over it [C4-6] |
| Third-party payment, email or identity API | Outside, as an external system |
| System of another team in the organization | Outside, as an external system. State that it is internal to the organization |
| Frontend, API and processes of the same system | Inside. They belong to the container diagram. See `c4-diagrams.md` |
| Library, framework or SDK | Not shown. Show the remote system it accesses, if there is one |
| Queue that communicates with another system | Show the relationship between the systems (skill guideline). In containers, represent each queue or topic, not the bus, or state it in the relationship with "via". Clarify who owns it [C4-7] |
| Database shared with another system | The consulted sources do not resolve it. Attribute it to its owner, show the relationship and record the assumption |

The rows without a marker are a **skill guideline**, derived from the definitions above. The decisive question is who owns and controls the element, not where it runs.

## Deriving the context from the code

This whole section is a **skill guideline**. A folder name is not enough as evidence.

| What to look for | Where to look for it |
|---|---|
| People and roles | Authorization, permissions, routes per role, interfaces, user stories |
| Systems that call ours | Public routes, webhooks, message consumers, OpenAPI contracts, per-client keys |
| Systems we call | HTTP or gRPC clients, SDKs, URLs in the configuration, message producers |
| File or batch exchanges | SFTP, scheduled tasks, imports and exports |
| Identity | OAuth, OIDC, SAML or LDAP providers |
| Observability and operations | Exporters of metrics, errors and traces |

Procedure:

1. Write the name and the responsibility of the system in one sentence.
2. Set the boundary: what the team builds, owns and operates.
3. Gather external candidates with the sources in the table.
4. Confirm each candidate with a call, a contract or a configuration in use. An installed dependency or an unused variable does not prove an integration.
5. Determine who initiates each interaction and what information is exchanged.
6. Discard what is internal and group what is similar.
7. Classify each relationship as verified, inferred or unverified.
8. Draw, accompany with the interface table and apply the review checklist.

The code rarely reveals all the users or the consumers of an API. Ask about them or declare it as a limitation.

Name external systems by their function when the real name is sensitive. Do not copy hosts, accounts or credentials from the configuration.

## Notation

- **Title:** diagram type and scope, for example "System context diagram of the order system" [C4-3].
- **Legend:** explains shapes, colors, borders, lines and arrowheads [C4-3].
- **Elements:** name, explicit type and brief description [C4-3][C4-8].
- **Acronyms:** understandable by the whole audience or explained in the legend [C4-3].
- **Color:** consistent, and readable in black and white and with color blindness [C4-3].
- **Relationships:** a single direction and a label that describes the intent. Avoid single words such as "Uses" [C4-3].

### Arrow direction

The arrow can represent a dependency or a data flow. Both are valid if the label agrees with the direction [C4-9]. Choose a single semantics per diagram and declare it in the legend.

For C4, use by default the direction of whoever initiates the interaction. **Skill guideline.** For example, if the system requests a charge, the arrow goes from the system to the gateway with the label "Requests charges from". The response does not need another arrow. A later webhook does, because the gateway initiates it.

| Weak label | Useful label |
|---|---|
| Uses | Looks up and creates orders in |
| API | Requests payment authorizations from |
| Data | Sends the issued invoices to |
| Webhook | Reports the payment result to |

## Too many elements

arc42 recommends including all the external systems, grouped if necessary [ARC-9]. To reduce noise without hiding dependencies:

- Group very similar systems or roles and state that they are a category [ARC-6].
- Declare the grouping criterion: same organization, task, technology or shared data [ARC-7].
- List the members of each group in the interface table.
- Split the view into several that tell parts of the same story, at the same level of abstraction [C4-4].

The consulted C4 and arc42 pages do not set a maximum number of elements. With more than about ten external elements, check whether grouping is advisable. **Skill guideline.**

## Interface table

Accompany the diagram with a table with these columns:

- **Communication partner:** person or external system.
- **Responsibility:** what it does.
- **Inputs:** what our system receives.
- **Outputs:** what our system delivers.
- **Initiator:** who starts the interaction.
- **Channel:** only if the technical context is needed.
- **Risks or requirements:** availability, security, cost.
- **Evidence:** file, symbol or document.
- **Status:** verified, inferred or unverified.

If the user asked only for the diagram, omit the table and mention only the inferred or unverified relationships.

## Common mistakes

- Showing containers, the system's own databases, classes or tables.
- Mixing several levels of abstraction.
- Omitting the people or reducing them to "User" when there are roles with different goals.
- Drawing one of the system's own resources as external because it is in the cloud.
- Using arrows that are unlabeled, bidirectional or with mixed semantics.
- Adding relationships between external systems that do not help to understand the described system.
- Turning each installed dependency into an external system.
- Presenting future or inferred integrations as existing ones.
- Hiding external dependencies so that the diagram looks clean.

## Rendering with Mermaid

- `flowchart` is the skill's default option. It provides no C4 semantics, so the type of each element must be written in its text.
- `C4Context` offers people, systems, external variants, boundaries and relationships [MER-1].
- In `C4Context`, the position depends on the order of the statements and the layout is not fully automatic. The `Lay_*` directives are not supported [MER-1] and raise a syntax error.
- The documentation marks the legend, sprites, links and tags as unfinished [MER-1]. `SHOW_LEGEND()` and `AddElementTag()` raise a syntax error; a `$tags` argument is ignored without warning. Write the legend outside the diagram.
- In `flowchart`, write brackets as `#91;` and `#93;`. In `C4Context`, write them raw: `#91;` is drawn literally as `&#91;`.
- In `flowchart`, a crossed dashed arrow can be drawn solid with no error: see "Writing it in Mermaid" in `flow-diagrams.md`.
- `C4Context` labels every system, external or not, as `[Software System]`; only the color tells them apart, and relationship labels can overlap the boxes.
- Use `C4Context` when explicit C4 notation is requested, and check first that the target viewer supports it.

The `C4Context` elements, the behavior of `Lay_*`, `SHOW_LEGEND()`, `AddElementTag()` and `$tags`, and the bracket encoding were checked with Mermaid 12.4.1.

## Example

This system is fictitious: in a real project, each solid arrow needs evidence.

```mermaid
---
title: "System context diagram: Store"
---
flowchart LR
  store["Store<br/>#91;System#93;<br/>Manages orders"]:::system
  buyer("Buyer<br/>#91;Person#93;<br/>Buys products"):::person
  payments["Payment gateway<br/>#91;External system#93;<br/>Authorizes charges"]:::external
  email["Email service<br/>#91;External system#93;<br/>Delivers messages"]:::external
  erp["ERP<br/>#91;External system#93;<br/>Keeps the accounting records"]:::external
  buyer -->|"Creates orders in"| store
  store -->|"Requests charges from"| payments
  store -.->|"Sends order confirmations through (inferred)"| email
  erp -->|"Reads the issued invoices from"| store
  classDef system fill:#0b4884,color:#fff,stroke:#000,stroke-width:3px
  classDef person fill:#dbe9f6,color:#000,stroke:#000
  classDef external fill:#e6e6e6,color:#000,stroke:#000
```

Legend:

- Dark box with a thick border: the described system.
- Rounded box: person.
- Gray box: external system.
- Arrow: from whoever initiates the interaction to the other party.
- Solid line: verified relationship. Dotted line: inferred or unverified relationship, named in the label.

## Generating the diagram with the script

`scripts/generate_context_diagram.py` turns a JSON model into SVG, PNG, PDF, Mermaid (`.mmd`) and Markdown with a legend and an interface table. SVG, PNG and PDF require Graphviz. A relative `--output` path starts from the current directory.

```json
{
  "system": {"name": "Store", "description": "Manages orders"},
  "people": [
    {"id": "buyer", "name": "Buyer", "description": "Buys products"}
  ],
  "external_systems": [
    {"id": "payments", "name": "Payment gateway", "description": "Authorizes charges"}
  ],
  "relationships": [
    {
      "from": "buyer",
      "to": "system",
      "label": "Creates orders in",
      "status": "verified",
      "evidence": "src/orders/routes.py"
    },
    {"from": "system", "to": "payments", "label": "Requests charges from"}
  ]
}
```

- `system` is the reserved identifier of the described system.
- `from` is whoever initiates the interaction.
- `status` accepts `verified`, `inferred` and `unverified`. If it is missing, `unverified` is used.
- A `verified` relationship requires `evidence`.
- Each relationship joins the system with a person or an external system. The script rejects indirect dependencies, isolated elements and unknown or repeated keys.
- A single-word label produces a warning.
- `--lang` chooses the language of the fixed texts. The model texts are drawn as they are written.
- The generated table includes initiator, interaction, target, status and evidence. Add the other columns of the interface table by hand if they are needed.

## Review checklist

**Scope**

- Does the title state the type and the scope?
- Is there a single system as the focus?
- Is it clear what stays inside and outside?
- Are containers, components and internal data stores omitted?

**Elements**

- Does each element have a name, type and description?
- Are all the relevant people and external systems there, even if grouped?
- Are all of them connected to the system?
- Are the acronyms, colors, shapes and borders understood?

**Relationships**

- Does each arrow have a specific label?
- Does the label agree with the direction?
- Do all arrows use the same semantics?

**Evidence**

- Does each relationship have evidence or is it marked as inferred?
- Was what could not be verified declared?
- Were hosts, accounts and secrets removed?
- Would a non-technical person understand it without additional explanation?

C4 publishes a longer checklist for any diagram [C4-8].

## Maintenance

Update the diagram when an external system appears or disappears, a user group changes or a responsibility moves across the boundary. Internal changes do not affect it. **Skill guideline.**

## Sources

Checked against the original text on 2026-12-27.

- [C4-1] System context: https://c4model.com/diagrams/system-context
- [C4-2] System landscape: https://c4model.com/diagrams/system-landscape
- [C4-3] Notation: https://c4model.com/diagrams/notation
- [C4-4] Frequently asked questions: https://c4model.com/faq
- [C4-5] Software system: https://c4model.com/abstractions/software-system
- [C4-6] Container: https://c4model.com/abstractions/container
- [C4-7] Queues and topics: https://c4model.com/abstractions/queues-and-topics
- [C4-8] Review checklist: https://c4model.com/diagrams/checklist
- [C4-9] Diagrams FAQ: https://c4model.com/diagrams/faq
- [ARC-1] arc42, section 3: https://docs.arc42.org/section-3/
- [ARC-n] The other numbers correspond to tip 3-n: https://docs.arc42.org/tips/3-2/, and so on
- [WIKI-1] Secondary source: https://en.wikipedia.org/wiki/System_context_diagram
- [WIKI-2] Secondary source: https://en.wikipedia.org/wiki/Data-flow_diagram
- [DFD-1] Teaching material from King Saud University: https://faculty.ksu.edu.sa/sites/default/files/3_-_struct_analys_fnctnal_design-of-iis_-_p2_-_dfd_ams_feb20_19_-_ii.pdf
- [DFD-2] Article on formal consistency rules between DFDs: https://arxiv.org/pdf/1011.0278
- [DDD-1] Context Mapping, ddd-crew: https://github.com/ddd-crew/context-mapping
- [SEC-1] OWASP: https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html
- [SEC-2] OWASP, historical page: https://community.owasp.org/Threat_Modeling_Process
- [MER-1] Mermaid C4: https://mermaid.js.org/syntax/c4.html
