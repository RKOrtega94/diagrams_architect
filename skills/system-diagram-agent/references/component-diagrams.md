# Component diagrams

Use this reference to choose, build and review UML component diagrams. Sourced rules carry a marker such as [UML-1]; the URLs are at the end. Those marked **Skill guideline** are the skill's own decisions, not part of a standard.

## Definition and purpose

A component is a modular part of a system that encapsulates its contents and can be replaced within its environment. Its contract is the interfaces it provides and the interfaces it requires [UML-1 §11.6.3.1]. A component diagram shows the components, those interfaces and how they are wired together [AMB-1].

It answers these questions:

- Which replaceable units make up the system?
- What does each one offer, and what does it need from the others?
- Through which interface does one unit use another?

**It is not the C4 component diagram.** In C4, a component is a grouping of related functionality behind an interface, inside one container, and it is not deployed separately [C4-1]. C4 has its own notation, described in `c4-diagrams.md`; this reference covers only the UML one. **Skill guideline:** if the request says only "component diagram", draw the C4 one, unless the user asks for UML or for provided and required interfaces. Say which of the two you drew.

## Choosing the diagram

This whole section is a **skill guideline**.

| Need | Diagram |
|---|---|
| Replaceable units and the interfaces between them | Component diagram |
| Namespaces and which one depends on which | Package diagram. See `package-diagrams.md` |
| What one component is made of and how its parts are connected | Composite structure diagram. See `composite-structure-diagrams.md` |
| Where each unit runs | Deployment diagram. See `deployment-diagrams.md` |
| The system and its neighbors | Context diagram. See `context-diagrams.md` |

## Elements

UML admits two notations for the interfaces: ball and socket, or interfaces drawn as rectangles and joined to the component with dependency arrows, which also shows their operations [UML-1 §11.6.4]. Use the second one in Mermaid: its lollipop cannot be shared and it has no socket.

| Element | UML notation [UML-1] | Mermaid `classDiagram` [MER-1] |
|---|---|---|
| Component | Rectangle with the keyword «component», or with the component icon in its top right corner (§11.6.4) | `class Name { <<component>> }` |
| Interface | Rectangle with the keyword «interface» (§10.4.4) | `class Name { <<interface>> }` |
| Provided interface | Ball joined to the component by a solid line. Or a dashed line with a hollow triangle at the interface (§10.4.4, §7.7.4) | `Interface <\|.. Component` |
| Required interface | Socket joined to the component by a solid line. Or a dashed arrow with «use» towards the interface (§10.4.4, §7.7.4) | `Component ..> Interface : «use»` |
| Dependency between components | Dashed arrow: some dependency, not specified further (§11.6.5) | `Client ..> Supplier` |
| Port | Small square on the border, with its name beside it (§11.3.4) | Not available. See `composite-structure-diagrams.md` |

## Construction rules

**Sourced**

- Choose one view. The external view shows only the provided and required interfaces; the internal view shows how the component is realized inside [UML-1 §11.6.3.1]. For the internal view, see `composite-structure-diagrams.md`.
- Make each component cohesive: one related set of functions [AMB-1].
- Make components depend on interfaces, not on other components [AMB-2].
- Show only the interfaces that matter to the question [AMB-2].
- Give architectural components descriptive names, and apply the stereotypes consistently [AMB-2].
- Draw the dependencies from left to right [AMB-2].

**Skill guideline**

- A component is something that can be replaced as a whole: a build module, a deployable service, a plugin, a library with a public interface. A class is not a component because its name ends in `Service`.
- When the diagram describes existing code and one component uses the classes of another directly, draw a plain dependency between both. Do not invent an interface to make the design look better.
- Draw an external system as a component only if a drawn interface connects to it, and write "(external)" in its name.
- With more than about nine components, split by subsystem.

## Deriving the components from the code

This whole section is a **skill guideline**.

1. List the candidate units: build modules, deployable services, plugins, libraries.
2. For each one, find what it exposes to the others: exported types, routes, message contracts.
3. Find who implements each exposed interface. That component provides it.
4. Find who receives it by injection or calls it. That component requires it.
5. Read the composition root or the dependency injection configuration to see which implementation is actually wired.

| What to look for | What it represents |
|---|---|
| Modules in `settings.gradle` or `pom.xml`, workspace packages, services in a deployment manifest | Candidate components |
| Exported or public interfaces, `exports` in `module-info.java`, index files, OpenAPI or Protobuf files | Candidate interfaces |
| `implements`, a class registered or bound to an interface | Provided interface |
| Constructor parameters and injected fields typed by an interface of another unit, or by an outbound port that the unit declares for another to implement; generated API clients | Required interface |
| Bindings such as `bind(X).to(Y)`, `@Bean` methods, service registration | Which provider is wired to which consumer |
| Direct imports of the internal classes of another unit | Plain dependency, without an interface |

If several implementations can be injected and the configuration does not say which one, mark the wiring as inferred. In a compiled Java or Kotlin project, the code graph resolves a call to each possible implementation. See `code-graph.md`.

## Evidence and uncertainty

This whole section is a **skill guideline**.

- Accompany the diagram with a table: component or relationship, evidence (`file:symbol`) and status: verified, inferred or unverified.
- Write "(inferred)" in the name of the unconfirmed component or interface, or in the label of the relationship. Do not use a dashed line for that: here every relationship is dashed.
- Distinguish the current components from the proposed ones in the title.

If the user asked only for the diagram, omit the table and mention only what is inferred or unverified.

## Writing it in Mermaid

Mermaid has no component diagram: it is not in the list of diagram types of its documentation [MER-1] or in version 12.4.1. Use a `classDiagram`, whose arrows are the UML ones.

- Write `<<component>>` or `<<interface>>` inside the braces of the class. It is drawn as «component» above the name [MER-1].
- Add `hideEmptyMembersBox: true` in the front matter, as in the example. Without it, each component shows two empty compartments.
- Do not use the lollipop syntax, `Interface ()-- Component` [MER-1]. A lollipop cannot be shared: `Orders ..> PaymentGateway` creates a separate class called `PaymentGateway`, and **it raises no error**. There is no socket.
- Use `direction LR` and write the label after a colon: `Orders ..> PaymentGateway : «use»`.
- Write a provided interface as `PaymentGateway <|.. Payments`, which puts the provider to the right of the interface. `Payments ..|> PaymentGateway` can make the drawing about twice as tall, with more crossings.
- Add `look: classic` in the front matter, as in the example. With the default look, a dashed relationship that another line crosses can be drawn solid, **with no error**.
- Ball and socket, ports, the component icon and components nested in another one are lost. PlantUML draws interfaces as circles [PUML-1]; use it only if the user asks for it.

## Example

```mermaid
---
title: "Online store: current components"
config:
  look: classic
  class:
    hideEmptyMembersBox: true
---
classDiagram
    direction LR
    class Orders {
        <<component>>
    }
    class Payments {
        <<component>>
    }
    class Catalog {
        <<component>>
    }
    class Notifications["Notifications (inferred)"] {
        <<component>>
    }
    class PaymentGateway {
        <<interface>>
        authorize(order)
        refund(payment)
    }
    class ProductSearch {
        <<interface>>
    }
    class OrderEvents {
        <<interface>>
    }
    PaymentGateway <|.. Payments
    ProductSearch <|.. Catalog
    OrderEvents <|.. Orders
    Orders ..> PaymentGateway : «use»
    Orders ..> ProductSearch : «use»
    Notifications ..> OrderEvents : «use»
```

## Common mistakes

- Drawing one component per class.
- Reversing the arrows: the hollow triangle points to the interface from its provider, and «use» points to the interface from its consumer.
- Inventing interfaces that the code does not have.
- Mixing the UML notation with the C4 one in the same diagram.
- Presenting the intended design as if it were the current one.

## Review checklist

- Does the title say which system it is and whether the components are the current or the proposed ones?
- Can each component be replaced as a whole?
- Does each interface exist in the code, with a provider?
- Do the triangle and the «use» arrows point to the interface?
- Does each component and relationship have evidence or is it marked as inferred?
- Is it stated that the notation is UML and not C4?
- Was it rendered, with «component» and «interface» drawn, every relationship dashed and all texts complete?

## Sources

Checked against the original text on 2026-12-27.

- [UML-1] OMG, *Unified Modeling Language*, version 2.5.1, formal/2017-12-05: https://www.omg.org/spec/UML/2.5.1/PDF. The site rejected the automated download; the copy of 2026-10-20 at https://web.archive.org/web/20261020011506/https://www.omg.org/spec/UML/2.5.1/PDF was read.
- [AMB-1] Ambler, component diagrams: https://agilemodeling.com/artifacts/componentDiagram.htm
- [AMB-2] Ambler, style guide: https://agilemodeling.com/style/componentDiagram.htm. It also prefers the lollipop notation and advises against data and user interface components; the skill does not adopt either.
- [C4-1] C4 model, component: https://c4model.com/abstractions/component
- [MER-1] Mermaid, class diagrams: https://mermaid.js.org/syntax/classDiagram.html
- [PUML-1] PlantUML, component diagrams: https://plantuml.com/component-diagram

The annotations, `hideEmptyMembersBox`, the lollipop that cannot be shared, the labels, the dashed relationship drawn solid with the default look, `look: classic`, the layout of `<|..` and the title were checked with Mermaid 12.4.1. The table of what to look for is a skill guideline and was not checked against the documentation of each framework.
