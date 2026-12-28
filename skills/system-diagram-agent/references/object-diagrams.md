# Object diagrams

Use this reference to choose, build and review UML object diagrams. Sourced rules carry a marker such as [UML-1 §9.8.4]; the URLs are at the end. Those marked **Skill guideline** are the skill's own decisions, not part of a standard.

## Definition and purpose

UML 2.5.1 lists the object diagram among its diagrams but does not define it: it sends its constructs to the clause on classification, which defines instance specifications [UML-1 Annex A]. An instance specification represents an instance of one or more classifiers, completely or partially, and is often used to model example configurations of instances [UML-1 §9.8.1]. An object diagram can be seen as a class diagram at the instance level: it shows instance specifications (objects), slots with their values, and links [FAK-1].

It answers these questions:

- In one concrete case, which objects exist, how are they linked and which values do they hold?
- Does this example fit the class diagram, or does it reveal a case that the classes do not cover?

It is an example, not a rule: it says nothing about the other cases. It is useful to explore real examples and to explain complex relationships between classes [AMB-1].

## Choosing the diagram

| Need | Diagram |
|---|---|
| One example of objects, values and links at one moment | Object diagram |
| The types and the rules that hold in every case | Class diagram. See `class-diagrams.md` |
| The messages that the objects exchange | Sequence. See `sequence-diagrams.md` |
| The parts inside one class or component, with ports and connectors | Composite structure diagram. See `composite-structure-diagrams.md` |

This table is a **skill guideline**. The object diagram pays off for what a class diagram hides: a tree or a graph of objects of one class, a many-to-many relationship, the state that reproduces a defect, or the state before and after an operation.

## Elements

| Element | UML notation [UML-1 §9.8.4] | Mermaid |
|---|---|---|
| Object (instance specification) | The shape of its classifier. In place of the class name, the underlined text `name : Class`. The name is optional: `: Class` is an anonymous object | `class order["order1042 : Order"]`, not underlined |
| Slot | `name = value` in a compartment. A value that is another object is written as the name of that object, or drawn as a line toward it with the name of the attribute at that end | A line in the body: `status = PAID` |
| Link | A solid line between two objects, like an association. End names may be shown; a navigation arrow, if shown, must agree with the association | `order -- line1`; the end name goes in double quotes |

## Construction rules

**Sourced**

- A slot belongs to an attribute of the class of the object, and its value conforms to the type and the multiplicity of that attribute [UML-1 §9.8.3].
- The description may be partial: a missing slot does not mean that the object lacks the property, only that it is not of interest [UML-1 §9.8.3]. Give each object enough to recognize it: a name, or the values that identify it [AMB-1].
- An instance specification may represent an instance at one point in time, a snapshot; a change is modeled with several, one for each snapshot. It may also model a situation that is not supposed to occur [UML-1 §9.8.3].

**Skill guideline**

- One moment per diagram. The title states the scenario, the moment and where the values come from: a test fixture, a debugging session or an invented example. If the situation should not occur, the title says so. Keep between 3 and 10 objects. Do not write multiplicities or operations: a link joins exactly the two objects it touches.
- Every slot and every link must exist as an attribute or an association in the code. If one does not, the example or the class is wrong: report it.
- Replace personal data, secrets and production values with invented ones. Fixtures and debugging output often hold real data.

## Deriving the diagram from the code

This whole section is a **skill guideline**. Choose one scenario and one moment, and take the objects from a single source of this table. For each object, note its class, the slots that the scenario needs, a link for each field that holds another object of the diagram, and the file and symbol that create it.

| Where to look | What it gives |
|---|---|
| Test fixtures, factories and builders | The objects and the values that a test builds for a scenario |
| Seed data, and serialized examples such as JSON in tests or documented API responses | Rows or nested objects; the nesting and the foreign keys give the links |
| Output of a debugger, a log or a dump | The real state at one moment. Cite who captured it and when |
| The constructor calls along one execution path | The objects that the path creates. Inferred unless the path was run |

A fixture is not production. Identifiers, dates and other values computed at run time are not in the code: leave those slots out, unless a test asserts the value. An ORM may load a linked object later or not at all: a link read only from the mapping is inferred.

## Evidence and uncertainty

- Accompany the diagram with a table: object or link, evidence (`file:symbol`, or the capture) and status: verified, inferred or unverified. If the user asked only for the diagram, mention only what is inferred or unverified.
- Mark an inferred link with "(inferred)" in its label. Leave out a slot whose value is a guess: a partial object is valid.

## Writing it in Mermaid

- Mermaid has no object diagram. Use `classDiagram` and write each object as a class with a label: `class order["order1042 : Order"]`. `class order1042 : Order` is a parse error.
- The name is not underlined. `<u>` inside the label underlines it only where Mermaid draws HTML labels; elsewhere the tags are drawn as text. Say in the legend that the boxes are objects.
- Write each slot as a line of the body. Mermaid still reads it as a class member and changes it with no error. A value with parentheses, such as `createdAt = now()`, moves to the lower compartment. A final `$` disappears and underlines the line: `price = 10$` is drawn as `price = 10`. A final `*` disappears and sets the line in italics: `mask = 12**` is drawn as `mask = 12*`. A pair of tildes becomes angle brackets: `List~int~` is drawn as `List<int>`. Braces are a parse error: write `#123;` and `#125;`.
- An empty compartment stays below the slots; `hideEmptyMembersBox: true` [MER-1] removes the compartments only from an object without slots.
- A link is `order -- coupon : label`, or `order -- "lines" line1` with the name of the end. The rules for relationships and labels of "Writing it in Mermaid" in `class-diagrams.md` also apply.

## Example

```mermaid
---
title: "Order 1042 after the charge is approved (test fixture)"
---
classDiagram
    class order["order1042 : Order"] {
        status = PAID
        total = 59.90 EUR
    }
    class line1["line1 : OrderLine"] {
        quantity = 2
    }
    class line2["line2 : OrderLine"]
    class coupon[": Coupon"]
    order -- "lines" line1
    order -- "lines" line2
    order -- coupon : applied (inferred)
```

These objects are fictitious: in a real project, each object and each link needs evidence. Legend: each box is an object, written as name, colon and class; `: Coupon` is an object without a name. The lines inside a box are slots with their values, and a line between boxes is a link. The colors are those of the Mermaid theme and mean nothing.

## Common mistakes

- Drawing classes, multiplicities or operations: that is a class diagram (`class-diagrams.md`). Mixing two moments or two scenarios in one diagram, or presenting the example as the rule.
- Inventing values, or copying real names, emails or tokens from a fixture or a dump.
- Writing a slot or a link that the classes do not declare, or showing every attribute of every object.

## Review checklist

- Does the title state the scenario, the moment and the origin of the values?
- Is every box an object, written as `name : Class` or `: Class`, with slots and links that its class declares, and without multiplicities or operations?
- Does each object and each link have evidence, or is it marked "(inferred)", and are there no real personal data or secrets?
- Was the diagram rendered and checked for slots in the lower compartment, underlined or in italics, and for a lost `$` or `*`?

## Sources

Checked against the original text on 2026-12-27.

- [UML-1] OMG, *Unified Modeling Language*, version 2.5.1, formal/2017-12-05: https://www.omg.org/spec/UML/2.5.1/PDF. The site rejected the automated download; the copy of 2026-10-20 at https://web.archive.org/web/20261020011506/https://www.omg.org/spec/UML/2.5.1/PDF was read.
- [AMB-1] Ambler, object diagrams: https://agilemodeling.com/artifacts/objectdiagram.htm
- [FAK-1] Secondary source: Kirill Fakhroutdinov, https://www.uml-diagrams.org/class-diagrams-overview.html. Read in the copy of 2025-02-27 at http://web.archive.org/web/20250227162759/https://www.uml-diagrams.org/class-diagrams-overview.html.
- [MER-1] Mermaid, class diagrams, documentation of version 12: https://mermaid.js.org/v12/syntax/classDiagram.html

The label with a colon, the anonymous object, `<u>` with and without HTML labels, every change described in "Writing it in Mermaid", `hideEmptyMembersBox`, the end names and the example were rendered with Mermaid 12.4.1. The table of where to look is a skill guideline.
