# Composite structure diagrams

Use this reference to choose, build and review UML composite structure diagrams. Sourced rules carry a marker such as [UML-1]; the URLs are at the end. Those marked **Skill guideline** are the skill's own decisions, not part of a standard.

## Definition and purpose

A structured classifier contains connected elements, each of which plays a role in its overall behavior [UML-1 §11.2.1]. A composite structure diagram shows that internal structure, the ports through which the classifier interacts with its environment, or a collaboration [FAK-1].

It answers these questions:

- What is one class or component made of at run time?
- Which of its parts are connected to each other?
- Through which port does the outside reach it, and which part handles the request?

It shows one classifier from the inside. It does not show the order of the messages: Ambler prefers a sequence diagram to explore a collaboration, because more developers understand it [AMB-1].

## Choosing the diagram

This whole section is a **skill guideline**.

| Need | Diagram |
|---|---|
| The parts of one class or component and how they are connected | Composite structure diagram |
| The components of the system and the interfaces between them | Component diagram. See `component-diagrams.md` |
| Namespaces and which one depends on which | Package diagram. See `package-diagrams.md` |
| The types, with their attributes, operations and associations | Class diagram. See `class-diagrams.md` |
| The order of the messages between the parts | Sequence diagram. See `sequence-diagrams.md` |

Few readers know this diagram. Use it when the user asks for it or when the wiring inside one unit is the question; otherwise prefer a component or a sequence diagram.

## Elements

| Element | UML notation [UML-1] | Mermaid `flowchart` [MER-1] |
|---|---|---|
| Structured classifier | Rectangle with a compartment for its internal structure (§11.2.4) | `subgraph Name["Name"]` … `end` |
| Part | Box with a solid outline inside it. The classifier owns it by composition (§11.2.3.2, §11.2.4) | `id["name : Type"]` |
| Role that is not a part | Box with a dashed outline (§11.2.4) | The same node, plus `style id stroke-dasharray: 5 5` |
| Name of a part or role | `name : Type [multiplicity]`. Without multiplicity, it is exactly one (§9.5.4) | Text of the node |
| Connector | Line drawn like an association. It links only the instances that play the connected roles (§11.2.3.3, §11.2.4) | `a --- b` |
| Port | Small square on the border of the classifier or inside it, with its name beside it (§11.3.4) | Node inside the subgraph: `id["«port» name"]` |
| Delegation connector | Connector from a port to a role inside. It forwards the requests that arrive at the port (§11.3.3.1) | `port ---\|"delegate"\| role` |
| Collaboration | Dashed ellipse with its name, or rectangle with the keyword «collaboration» (§11.7.4) | `subgraph id["«collaboration» Name"]` |

**Skill guideline:** `«port»` and `delegate` are text conventions of the skill for what Mermaid cannot draw. UML 2.5.1 marks a port with the square and has no keyword for a delegation connector; Ambler recommends naming the relationship to avoid confusing it with an association [AMB-2].

## Construction rules

**Sourced**

- Every attribute the classifier owns is a role and can be connected. Only those owned by composition are parts [UML-1 §11.2.3.2].
- A connector is not an association. An association links any instances of two types; a connector links only the instances that play the roles in this classifier [UML-1 §11.2.3.3].
- A connector means that the instances can communicate because they know each other: a pointer, a parameter, a variable, a network connection [UML-1 §11.2.3.3].
- A port separates the inside from the environment: the classifier can be defined without knowing who uses it [UML-1 §11.3.3.1].

**Skill guideline**

- One classifier per diagram. Its name is the title of the subgraph.
- Use the field name as the role name and the declared type as the type.
- Draw what is outside the classifier outside the subgraph, connected only to ports.
- Draw only the roles that have behavior. Omit values, loggers and configuration.
- Solid outline if the classifier creates the object and does not share it. Dashed outline if it receives the object by injection or shares it. With a dependency injection container, the container creates the objects: every injected role is dashed.
- Draw an injected outbound interface as a port only, not also as a role: the port wins.
- A class whose collaborators are all injected may have no connector between them: take the module that wires them as the classifier.
- With more than about nine roles, the classifier does too much: say so and draw the main ones.

## Deriving the structure from the code

This whole section is a **skill guideline**.

1. Choose one class or component and read its fields and its constructor.
2. Turn each collaborator into a role. Decide whether it is a part or not from who creates it.
3. Find the ports: what the outside calls, and what the classifier calls outside.
4. Draw a connector where one role holds or receives a reference to another.
5. Check the result against the tests that build the object.

| What to look for | What it represents |
|---|---|
| Fields and constructor parameters | Roles |
| `new` in the constructor or in a field initializer, never handed out | Part, solid outline |
| Constructor injection, `@Autowired`, `@Inject`, shared singletons | Role with a dashed outline |
| Collections, arrays, optional or nullable fields | Multiplicity: `[0..*]`, `[0..1]` |
| Implemented interfaces, handlers of routes or messages | Ports that the outside uses |
| Injected clients of other systems, outbound interfaces | Ports that the classifier uses |
| A public method that only forwards to a field | Delegation connector |
| One collaborator passed to the constructor of another, or called by it | Connector between both |

## Evidence and uncertainty

This whole section is a **skill guideline**.

- Accompany the diagram with a table: role, port or connector, evidence (`file:symbol`) and status: verified, inferred or unverified.
- Write "(inferred)" in the label of the unconfirmed connector or in the text of the role. Do not use a dashed line for that: a dashed outline already means a role that is not a part.
- If you cannot tell who creates an object, use the dashed outline and say so.
- Distinguish the current structure from the proposed one in the title.

If the user asked only for the diagram, omit the table and mention only what is inferred or unverified.

## Writing it in Mermaid

Mermaid has no composite structure diagram: it is not in the list of diagram types of its documentation [MER-1] or in version 12.4.1. Use a `flowchart LR` with one `subgraph`.

- Put all texts in double quotes. Inside them, `[0..*]` and `:` are drawn as written.
- Use `---` for connectors: they have no arrowhead.
- Declare the ports as nodes inside the subgraph. Mermaid cannot place a node on the border.
- The layout decides where each node goes. If the nodes of the subgraph connect to the outside, Mermaid ignores the subgraph's own direction [MER-1].
- The square of the port, ball and socket, the multiplicity in the corner and the dashed ellipse of the collaboration are lost. Say that the diagram is an approximation of the UML notation.

## Example

```mermaid
---
title: "OrderService: current internal structure"
---
flowchart LR
    client["Checkout page"] --- pIn
    subgraph OrderService["OrderService"]
        pIn["«port» orders"]
        handler["handler : PlaceOrderHandler"]
        pricing["pricing : PriceCalculator"]
        repo["repository : OrderRepository"]
        notifiers["notifiers : Notifier [0..*]"]
        pOut["«port» payments"]
        pIn ---|"delegate"| handler
        handler --- pricing
        handler --- repo
        handler ---|"(inferred)"| notifiers
        handler ---|"delegate"| pOut
    end
    pOut --- gateway["Payment gateway"]
    style repo stroke-dasharray: 5 5
    style notifiers stroke-dasharray: 5 5
```

`OrderService` creates `handler` and `pricing`; it receives `repository` and `notifiers` by injection.

## Common mistakes

- Drawing the types and their associations: that is a class diagram (`class-diagrams.md`).
- Drawing several classifiers in one diagram, as if it were a component diagram.
- Connecting an outside element directly to a part, skipping the port.
- Adding arrowheads to show who calls whom or in which order.
- Drawing every field, including values and loggers.
- Drawing all the roles with a solid outline when the objects are injected.

## Review checklist

- Does the title name the classifier and say whether the structure is the current or the proposed one?
- Is there a single classifier, with the outside elements outside it?
- Does each role have the form `name : Type`, with its multiplicity when it is not one?
- Does the outline of each role match who creates the object?
- Does each connector join roles that know each other in the code?
- Does each role and connector have evidence or is it marked as inferred?
- Was it rendered, with every text complete and the dashed outlines visible?

## Sources

Checked against the original text on 2026-12-27.

- [UML-1] OMG, *Unified Modeling Language*, version 2.5.1, formal/2017-12-05: https://www.omg.org/spec/UML/2.5.1/PDF. The site rejected the automated download; the copy of 2026-10-20 at https://web.archive.org/web/20261020011506/https://www.omg.org/spec/UML/2.5.1/PDF was read.
- [AMB-1] Ambler, composite structure diagrams: https://agilemodeling.com/artifacts/compositeStructureDiagram.htm
- [AMB-2] Ambler, component diagrams: https://agilemodeling.com/artifacts/componentDiagram.htm
- [FAK-1] Secondary source: Kirill Fakhroutdinov, https://www.uml-diagrams.org/composite-structure-diagrams.html. Read in the copy of 2026-08-20 at web.archive.org.
- [MER-1] Mermaid, flowcharts: https://mermaid.js.org/syntax/flowchart.html

The brackets inside quotes, the dashed outline with `style`, the labels on `---` and the title were checked with Mermaid 12.4.1. The table of what to look for is a skill guideline and was not checked against the documentation of each framework.
