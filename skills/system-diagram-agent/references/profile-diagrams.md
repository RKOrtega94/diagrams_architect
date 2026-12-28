# Profile diagrams

Use this reference to decide whether a UML profile diagram is needed, and to build and review it. Sourced rules carry a marker such as [UML-1 §12.3.4]; the URLs are at the end. Those marked **Skill guideline** are the skill's own decisions, not part of a standard.

## Definition and purpose

A profile adapts UML to a platform or a domain. Its primary construct is the stereotype [UML-1 §12.3.1, §12.3.3.1]. A stereotype defines an extension for one or more metaclasses, the kinds of element of UML such as Class or Property, and allows a specific terminology or notation in place of, or in addition to, theirs [UML-1 §12.3.3.4]. A profile can add constraints, but it cannot remove those of UML or create a new metamodel [UML-1 §12.3.1.1]. The profile diagram draws that definition: the profile, its stereotypes and the metaclasses they extend.

It answers these questions:

- Which stereotypes may the diagrams of this project use, and what does each one mean?
- To which kind of element does each one apply, and which values does it carry?

## When it is not needed

This section is a **skill guideline**. A profile diagram is rare: most projects never need one.

| Situation | What to do |
|---|---|
| A few markers such as «Entity» or «Service» on a class diagram | Write them in guillemets and explain them in the legend. If they are the annotations of a framework, name it |
| «interface», «enumeration», «use» | Nothing: they are keywords of UML, not stereotypes [UML-1 Annex C] |
| A table of stereotype, element it applies to and meaning is enough | Deliver the table |
| Many diagrams share a vocabulary of stereotypes, with values and rules about where each one applies, or a tool generates code from them | Profile diagram |

In UML the stereotypes that a package may use are those of the profiles applied to it [UML-1 §12.3.3.4]. In documentation of code, a marker with a legend is enough.

## Elements

| Element | UML notation [UML-1 §12.3.4] | Mermaid |
|---|---|---|
| Profile | Package symbol with the keyword «profile» before or above the name | `namespace Persistence["«profile» Persistence"] { }` |
| Metaclass | Class, which may carry «Metaclass» above or before its name [UML-1 §11.4.4] | `<<Metaclass>>` |
| Stereotype | Class notation with the keyword «stereotype». Its attributes are traditionally called tag definitions [UML-1 §12.3.3.4] | `<<stereotype>>`, with attributes such as `table : String` |
| Extension | Arrow from the stereotype to the metaclass, with a filled triangle as arrowhead. `{required}` near the stereotype when every element of that kind must carry it | `Entity --> Class : extension`. Mermaid has no filled triangle |
| Profile application | Dashed arrow with an open arrowhead from the package to the profile, with the keyword «apply» | Not drawable: state it in the text |
| Applied stereotype | Its name in guillemets above or before the name of the element. Its values, traditionally called tagged values, as `name = value`, one per line, in a comment attached to the element or in a compartment headed by the stereotype name | `<<Entity>>` in the class and `note for Order "«Entity»<br/>table = orders"` |

## Construction rules

**Sourced**

- A stereotype cannot be used by itself: it always goes with a metaclass that it extends. It extends through an extension, which is a kind of association, not through generalization [UML-1 §12.3.3.4]. A stereotype may specialize another stereotype [UML-1 §12.3.5].
- A stereotype name normally starts with an upper-case letter. Matching is case-insensitive, so «entity» applies `Entity`, but that form is "stylistically obsolete" [UML-1 §12.3.4].
- Applying a profile does not change the model, and removing it leaves the elements intact [UML-1 §12.3.3.1.1, §12.3.3.3].

**Skill guideline**

- Draw only the stereotypes that the diagrams of the project use, about ten or fewer, and one element with a stereotype applied, so that the reader sees the result.
- Accompany the diagram with a table: stereotype, element it applies to, meaning and evidence. The meaning does not fit in the diagram.

## Deriving the profile from the code

This whole section is a **skill guideline**. In code, the nearest thing to a profile is the set of annotations, decorators or attributes with which the project classifies its own types.

| What the code has | What it suggests |
|---|---|
| The definition of an annotation, decorator or attribute | A stereotype. Its declared target gives the metaclass: a type is Class, a field is Property, a method is Operation, a parameter is Parameter [UML-1 §9.9.13]. With several targets, draw one extension to each metaclass [UML-1 §12.3.3.4] |
| The parameters of that annotation and their defaults | Properties of the stereotype |
| A marker interface or a base class such as `AggregateRoot` | A candidate stereotype. It is also real inheritance: say which reading you chose |
| A test or lint rule such as "classes marked X do not depend on Y" | A constraint of the profile. Write it in the table |

A naming convention such as `*Repository` is only a hint. The annotations of a framework belong to the framework: do not present them as the profile of the project. The code seldom states what a marker means: take the meaning from its documentation or ask, and otherwise mark it as inferred.

## Evidence and uncertainty

- In the table, cite for each stereotype the symbol that defines it and one place that uses it (`file:symbol`), with the status: verified, inferred or unverified. Write "(inferred)" beside a meaning or a target that you deduced from the uses.

## Writing it in Mermaid

- Mermaid has no profile diagram. Use `classDiagram`, with the rules of "Writing it in Mermaid" in `class-diagrams.md`.
- Draw the extension as `Entity --> Class : extension` and explain it in the legend. For a required one, write `extension {required}`. Do not use `<|--`: it draws a generalization, which is a different relationship, with no error.
- Add `look: classic` in the front matter, as in the example: with the default look, a dashed line, such as the link of a note, that another line crosses can be drawn solid.
- A namespace with a label draws the frame of the profile. [MER-1] dates namespace labels from 11.15.0. Write the relationships after the namespace: inside it they are a parse error.
- An arrow to a namespace, such as `Shop ..> Persistence`, does not reach the frame: it draws two new classes with those names, with no error. State in the text which package applies the profile. Only one annotation is drawn per class. A class has no separate compartment for the values of a stereotype: use a note, with `<br/>` between the lines.

## Example

```mermaid
---
title: "Persistence profile: one stereotype and its application"
config:
  look: classic
---
classDiagram
    namespace Persistence["«profile» Persistence"] {
        class Class {
            <<Metaclass>>
        }
        class Entity {
            <<stereotype>>
            table : String
        }
    }
    class Order {
        <<Entity>>
    }
    Entity --> Class : extension
    note for Order "«Entity»<br/>table = orders"
```

This profile is fictitious. Legend: frame, profile; arrow labeled "extension", the stereotype extends that metaclass (UML draws it with a filled triangle); `Order`, a class of the package `shop`, which applies the profile; note, values of the applied stereotype. The colors are those of the Mermaid theme and mean nothing.

## Common mistakes

- Drawing a profile diagram where a legend or a table was enough.
- Drawing the stereotype as a subclass of the metaclass, or listing keywords of UML or annotations of a framework as stereotypes of the project.
- Defining a stereotype without saying which kind of element it applies to, or what it means.

## Review checklist

- Is the diagram needed, or would a legend or a table do?
- Does every stereotype extend at least one metaclass, with an arrow labeled "extension" and no generalization?
- Does the table give the meaning and the evidence of each stereotype, and does the text say which package applies the profile?
- Was the diagram rendered and checked for the frame, the annotations and extra classes created by an arrow to a namespace?

## Sources

Checked against the original text on 2026-12-27.

- [UML-1] OMG, *Unified Modeling Language*, version 2.5.1, formal/2017-12-05: https://www.omg.org/spec/UML/2.5.1/PDF. The site rejected the automated download; the copy of 2026-10-20 at https://web.archive.org/web/20261020011506/https://www.omg.org/spec/UML/2.5.1/PDF was read.
- [MER-1] Mermaid, class diagrams, documentation of version 12: https://mermaid.js.org/v12/syntax/classDiagram.html

The annotations, the namespace with a label, `-->` and `<|--` between a stereotype and a metaclass, the arrow to a namespace, the label with braces, the note, `look: classic` and the example were rendered with Mermaid 12.4.1. The table of what the code has is a skill guideline and was not checked against the documentation of each language.
