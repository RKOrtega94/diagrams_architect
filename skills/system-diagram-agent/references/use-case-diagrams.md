# Use case diagrams

Use this reference to choose, build and review use case diagrams. Sourced rules carry a marker such as [UML-1 §18.1.4]; the URLs are at the end. Those marked as **Skill guideline** are the skill's own decisions, not part of a standard.

## Definition and purpose

A use case diagram represents the possible interactions of a user with a system and gives a high-level view [WIKI-1].

It answers these questions:

- Who uses the system, and what for?
- Which functions are within the scope and which are outside it?
- Which behavior is shared or optional?

The diagram is an index. Steps, conditions and errors go in the description of each case or in a flowchart. **Skill guideline.**

## Choosing the diagram

This whole section is a **skill guideline**.

| Need | Diagram |
|---|---|
| Actors, goals and functional scope | Use cases |
| Steps, conditions and errors of one case | Flowchart. See `flow-diagrams.md` |
| What one screen contains and how it is arranged | Wireframe. See `wireframes.md` |
| Screens and how the user moves between them | Navigation diagram. See `navigation-diagrams.md` |
| Messages between participants | Sequence. See `sequence-diagrams.md` |
| Neighboring systems and what they exchange | Context. See `context-diagrams.md` |
| Overview of topics and open questions | Mind map. See `mind-maps.md` |

Do not use it for non-functional requirements, such as performance or availability.

## Elements

| Element | Meaning | Mermaid [MER-1] |
|---|---|---|
| Actor | Role played by an entity that interacts with the system: a human user, external hardware or another system [UML-1 §18.1.3.1] | `actor id("Text")` |
| Use case | Behavior of the system that yields an observable result of value for an actor or another stakeholder [UML-1 §18.2.5.1] | `id("Text")` |
| System boundary | The subject: the system the cases apply to. Its cases are drawn inside the rectangle [UML-1 §18.1.4]; what is outside is out of scope [AMB-1] | `systemBoundary id["Text"]` … `end` |
| Association | The actor takes part in the case [UML-1 §18.1.3.1] | `actor -- case` |
| Include | The behavior of the included case is inserted into the base case [UML-1 §18.1.3.3] | `base ..> : include included` |
| Extend | The extension adds behavior to the base case, possibly under a condition [UML-1 §18.1.3.2] | `extension ..> : extend base` |
| Generalization | Goes from the specialized actor or case to the general one [UML-1 §9.2.4.2] | `specialized --\|> general` |

### Include and extend

Their arrows point in opposite directions:

- **`include`**: from the base case to the included one [UML-1 §18.1.4]. "Place order" includes "Charge order".
- **`extend`**: from the extension to the base case [UML-1 §18.1.4]. "Apply coupon" extends "Place order".

To choose: if the base case is incomplete without the other one, use `include`. If it works without it, use `extend`. **Skill guideline.**

Avoid more than two levels of relationships between cases [AMB-2]. Use `include` and `extend` sparingly, and not for splitting a case into steps. **Skill guideline.**

## Construction rules

**Sourced**

- Name each case with a concrete verb and the vocabulary of the domain [AMB-2]: "View orders", not "Management" or `OrderService`.
- Name actors with a singular business noun [AMB-2].
- Draw actors on the outside of the diagram, outside the boundary [AMB-2].
- Do not join two actors with an association: an actor only has associations to use cases, components and classes [UML-1 §18.2.1.4]. One actor can generalize another [UML-1 §9.2.3.2].
- Draw associations without an arrowhead: it gets confused with data movement [AMB-1].
- For what runs on a schedule, use a "Time" actor [AMB-2].
- Choose cases at the user-goal level, the preferred one according to Cockburn [WIKI-2].

**Skill guideline**

- A single system per diagram. The boundary carries its name.
- Every case has an associated actor or is reached through `include`, `extend` or generalization.
- "Log in" is not included in all cases. Treat it as a precondition, in the text.
- Position does not indicate order. If order matters, use a flowchart (`flow-diagrams.md`).
- With more than about ten cases, split by actor or by domain.

## Deriving the cases from the code

This whole section is a **skill guideline**.

1. List the entry points: routes, commands, screens, consumers and scheduled tasks.
2. Group those that serve the same goal. Several routes can be a single case.
3. Derive the actors from the roles and permissions that the code checks.
4. Add as actors the external systems that call or are called.
5. Use `include` only if the behavior is mandatory for the base case and makes sense on its own to the reader.
6. Check the cases against the tests and note the evidence.

| What to look for | What it represents |
|---|---|
| Routes, commands, screens | Candidate cases |
| Roles, permissions, *guards*, policies | Actors |
| API clients, *webhooks* | Actors that are systems |
| Scheduled tasks | Cases of the "Time" actor |
| `*UseCase`, `*Interactor` classes | A hint, not proof: they may be internal steps |

A CRUD is not necessarily four cases. Separate them only if the actor, the permission or the goal changes.

## Evidence and uncertainty

This whole section is a **skill guideline**.

- Accompany the diagram with a table: case, actor, evidence (`file:symbol`) and status: verified, inferred or unverified.
- Write "(inferred)" in the name of the unconfirmed case or actor. Do not use a dashed line: it already means `include` or `extend`.
- If the code does not distinguish roles, or checks only permissions, use a "User" actor and say so; put the permission of each case in the table. Do not invent profiles.
- Distinguish the current system from the proposed one in the title.

If the user asked only for the diagram, omit the table and mention only what is inferred or unverified.

## Writing it in Mermaid

Mermaid supports this diagram since version 12.0.0 [MER-1].

- Add `look: classic` in the front matter, as in the example: with the default look, a dashed line that another line crosses can be drawn solid, and `include` or `extend` would read as an association.
- Start with `usecase-beta`. The word `usecase` only exists since version 13, which keeps `usecase-beta` as an alias [MER-1]. With version 12.4.1, `usecase` fails.
- Declare each actor with `actor`. If you forget it, it is drawn as a use case [MER-1] and **it raises no error**.
- Only declarations of actors and cases fit inside `systemBoundary`. Relationships go outside, and boundaries are not nested [MER-1]. Declare actors outside it: an actor declared inside is drawn inside the boundary.
- `include` and `extend` only join use cases [MER-1].
- Put the texts in quotes. That way `()`, `[]`, `{}` and `#35;` work. With 12.4.1, do not use `&amp;`: it stays visible.
- With 12.4.1 the `include` and `extend` arrowheads are filled and the boundary name is centered; UML draws an open arrowhead and the name in the top-left corner [UML-1 §18.1.4].
- Write the title outside the diagram, as a heading of the document. With 12.4.1, the one in the `---` header is lost **without warning** and a `title` line raises an error.

### If the viewer does not support it

Use `flowchart LR` and warn that it is an approximation, because it does not have the UML notation. In `flowchart`, a crossed dashed arrow can be drawn solid with no error: see "Writing it in Mermaid" in `flow-diagrams.md`.

```mermaid
flowchart LR
    Buyer["Buyer<br/>#91;Actor#93;"]
    subgraph Shop["Online store"]
        Order(["Place order"])
        Coupon(["Apply coupon"])
    end
    Buyer --- Order
    Coupon -.->|"«extend»"| Order
```

PlantUML also supports use cases [PUML-1]. Use it only if the user asks for it.

## Example

**Online store: current use cases**

```mermaid
---
config:
  look: classic
---
usecase-beta
    direction LR
    actor Buyer("Buyer")
    actor Payments("Payment gateway")
    actor Member("Registered buyer")
    systemBoundary Shop["Online store"]
        History("View orders")
        Charge("Charge order")
        Coupon("Apply coupon")
        Order("Place order")
    end
    Buyer -- Order
    Charge -- Payments
    Member -- History
    Member --|> Buyer
    Coupon ..> : extend Order
    Order ..> : include Charge
```

## Common mistakes

- Reversing the `extend` arrow.
- Chaining cases with `include` to show steps.
- Using buttons, screens or methods as cases.
- Drawing an internal component, such as the system's own database, as an actor.
- Using names of people instead of roles.
- Presenting planned functions as if they existed.

## Review checklist

- Does the title indicate the system and whether it is the current or the proposed one?
- Are the actors external and outside the boundary?
- Does each case start with a verb and give a valuable result?
- Do the `include` and `extend` arrows point in the correct direction?
- Is no case isolated?
- Does each actor and case have evidence or is it marked as inferred?
- Was it rendered, with each actor drawn as an actor and all texts complete?

## Sources

Checked against the original text on 2026-12-27. The UML rules were checked against the OMG specification [UML-1]. The other sources stay only for advice that the standard does not give.

- [UML-1] OMG, *Unified Modeling Language*, version 2.5.1, formal/2017-12-05: https://www.omg.org/spec/UML/2.5.1/PDF. The site rejected the automated download; the copy of 2026-10-20 at https://web.archive.org/web/20261020011506/https://www.omg.org/spec/UML/2.5.1/PDF was read.
- [AMB-1] Ambler, use case diagrams: https://agilemodeling.com/artifacts/usecasediagram.htm
- [AMB-2] Ambler, style guide: https://agilemodeling.com/style/usecasediagram.htm. It also proposes stacking the cases in their usual order; the skill does not adopt that.
- [WIKI-1] https://en.wikipedia.org/wiki/Use_case_diagram
- [WIKI-2] https://en.wikipedia.org/wiki/Use_case
- [MER-1] Mermaid, use cases: https://mermaid.js.org/syntax/usecase.html
- [PUML-1] PlantUML, use cases: https://plantuml.com/use-case-diagram

The errors, the quotes, `&amp;`, the title, the `--` association, the crossed dashed line drawn solid with the default look and `look: classic` were checked with Mermaid 12.4.1. With 13.0.0 the header title is drawn and `&amp;` shows as `&`.
