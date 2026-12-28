# Class diagrams

Use this reference to choose, build and review UML class diagrams. Sourced rules carry a marker such as [UML-1 §9.5.4]; the URLs are at the end. Those marked **Skill guideline** are the skill's own decisions, not part of a standard.

## Definition and purpose

A class diagram is a structure diagram: it shows the static structure of the objects in a system, the elements that do not depend on time [UML-1 Annex A]. A class has attributes and operations [UML-1 §11.4.3.1]; the diagram draws the classes and interfaces of one part of the system and the relationships between them.

It answers these questions:

- Which types exist in this part of the code, and what does each one know and do?
- Which type inherits from which, and which one implements which interface?
- Which type holds references to which, to how many, and which one only uses another?

It does not show the order of the calls, the values of a particular object or what is stored in the database.

## Choosing the diagram

| Need | Diagram |
|---|---|
| Types of the code, with their attributes, operations, inheritance and associations | Class diagram |
| Stored tables, their keys and the cardinality of their relationships | ERD. See `entity-relationship-diagrams.md` |
| One concrete example: these objects, with these values | Object diagram. See `object-diagrams.md` |
| Namespaces and which one depends on which | Package diagram. See `package-diagrams.md` |
| Who calls whom and in what order | Sequence. See `sequence-diagrams.md` |
| The stereotypes that the team defines and where they apply | Profile diagram. See `profile-diagrams.md` |

This table and this boundary are a **skill guideline**. Classes and entities overlap when the code has ORM models. The class diagram draws what the code declares: fields, operations, inheritance. Keys, nullability and join tables belong in the ERD (`entity-relationship-diagrams.md`). Do not mix them in one diagram.

## Elements and relationships

| Element | UML notation [UML-1] | Mermaid [MER-1] |
|---|---|---|
| Class | Rectangle with the name centered in bold, and compartments for attributes and operations. Any compartment may be suppressed [§9.2.4.1] | `class Order { }` |
| Attribute | `visibility name : Type [multiplicity] = default`; every part but the name is optional [§9.5.4] | Written as it is: `-status : OrderStatus` |
| Operation | `visibility name(parameter : Type) : ReturnType` [§9.6.4] | `+total() Money`, drawn as `+total() : Money` |
| Visibility | `+` public, `-` private, `#` protected, `~` package [§9.5.4] | The same characters |
| Static feature | Underlined [§9.4.4] | `$` at the end of the member |
| Abstract class | Name in italics, or `{abstract}` after or below the name [§9.2.4.1] | `<<abstract>>`: Mermaid has no italics for the name. `*` at the end of an operation sets it in italics |
| Interface, enumeration | Class rectangle with the keyword «interface» [§10.4.4] or «enumeration», the latter with one literal per line [§10.2.4] | `<<interface>>`, `<<enumeration>>` |
| Keyword or stereotype | In guillemets above the name; several may share one pair, separated by commas [§9.2.4.1] | `<<Entity>>`, drawn as «Entity» |

| Relationship | Meaning [UML-1] | UML notation [UML-1] | Mermaid |
|---|---|---|---|
| Association | There can be links between instances of the two types [§11.5.3.1] | Solid line. An open arrowhead marks a navigable end [§11.5.4] | `A --> B` or `A -- B` |
| Composite aggregation (composition) | A part belongs to at most one composite at a time, and is deleted with it [§9.5.3] | Filled diamond at the end of the whole [§11.5.4] | `Whole *-- Part` |
| Shared aggregation | The whole groups the parts; its precise semantics "varies by application area and modeler" [§9.5.3] | Hollow diamond at the end of the whole [§11.5.4] | `Whole o-- Part` |
| Generalization | Every instance of the specific type is also an instance of the general one, and inherits its members that are not private [§9.2.3.2] | Line with a hollow triangle that points to the general type [§9.2.4.2] | `General <\|-- Specific` |
| Realization | The class fulfills the contract of the interface [§10.4.3.1] | Dashed line with a triangular arrowhead at the realized element [§7.7.4] | `Class ..\|> Interface` |
| Dependency | The client is not complete without the supplier; it says nothing about run time [§7.7.3.1] | Dashed arrow from the client to the supplier, with an optional keyword such as «use» [§7.7.4] | `Client ..> Supplier` |

The multiplicity is written `lower..upper` near the end of the association; `*` means no upper limit, `1` equals `1..1` and `*` equals `0..*` [UML-1 §7.5.4.1]. It counts the instances at that end for one instance at the other end. If no multiplicity is shown, nothing can be concluded about it [UML-1 §11.5.4]. The name of an end, also called role, goes near that end [UML-1 §11.5.4].

## Construction rules

**Sourced**

- A suppressed compartment says nothing about what it holds [UML-1 §9.2.4.1]. An ellipsis (`...`) at the end of a list says that there are more features [UML-1 §9.4.4].
- Show visibility and types only on design models. Do not draw scaffolding: the attributes and operations that only implement basic functionality, such as a relationship with another class [AMB-1].
- Always indicate the multiplicity at each navigable end. Give role names when two associations join the same two classes, and on an association of a class with itself. Draw a dependency when the relationship is transitory, and do not draw every dependency [AMB-1].
- An attribute may also be shown as an association [UML-1 §9.5.4]. **Skill guideline:** draw a field as an association when its type is another class of the diagram, and as an attribute otherwise; never as both.

**Skill guideline**

- One question per diagram: one aggregate, one feature or one hierarchy. The title states the scope, whether it is a domain or a design model, and whether it is the current or the proposed code. Keep between 5 and 12 classes; above 15, split the diagram and repeat the shared classes with only their name.
- Show the members that the question needs. Leave out the base classes of frameworks and libraries, unless inheriting from them is the point.
- Use composition only when the code shows the two conditions of [UML-1 §9.5.3]. Avoid shared aggregation, whose meaning the standard leaves open: draw an association.

## Deriving the diagram from the code

This whole section is a **skill guideline**.

1. Set the scope and start from one type. Follow its fields and its signatures, and stop at the boundary of the scope.
2. Read the declarations, not the names, and translate each one with the table below.
3. Take the multiplicity from the type: a nullable or optional field is `0..1`, a collection is `*` and any other field is `1`. Write `1..*` only when a validation in the code requires an element, and cite it.
4. Note the file and the symbol of each relationship.

| What the code says | What to draw |
|---|---|
| `extends`, a base class | Generalization |
| `implements`, a protocol or a trait that the type adopts | Realization |
| Field whose type is another class of the diagram, including one injected through the constructor | Association, navigable toward that class |
| Field that holds a collection of them | Association with `*` at that end |
| Part that only the whole creates, that no other object shares and that is removed with it | Composition |
| Parameter, return type, local variable, creation or static call | Dependency, only when it matters to the question |
| Annotation or decorator such as `@Entity` or `@Injectable` | Stereotype, if the question needs it. See `profile-diagrams.md` |

The class does not tell everything. Without type declarations, the type of a field is a guess. Which implementation of an interface is injected is decided in the configuration, not in the class. Generated code (Lombok, data classes, ORM proxies) adds members that the source does not show, and reflection adds relationships that no declaration shows. In a compiled Java or Kotlin project, the code graph resolves a call to each possible implementation. See `code-graph.md`.

### Drawing from the code graph

In a compiled Java or Kotlin project, a script draws the declarations of the graph that `scripts/build_graph.py` built:

```bash
python "<skill>/scripts/generate_class_diagram.py" \
  --graph /path/outside/the/project/graph \
  --package com.example.shop.orders.domain \
  --format md
```

- `--package`: the types declared in exactly that package, with their members. Repeatable.
- `--class`: that type and its nested types with their members, plus the names of the types that it extends, implements or holds in a field. Repeatable. Give at least one `--package` or `--class`.
- `--methods`: draws the public methods too. By default only attributes are drawn.
- `--output`, `--format all|mmd|md` and `--lang`, as in the other scripts.

What the script draws, and its limits:

- Generalizations, realizations and one association for each field whose type is drawn, with the field name at the end. An interface that extends another is a generalization. It draws no composition and no dependency: decide those from the source.
- The only multiplicity is `*`, for a field declared as an array, `Collection`, `List` or `Set` of a drawn type. No multiplicity means unknown: the bytecode does not say whether a field can be empty. Another generic type, such as `Map`, labels the association. Only the first level of generics is followed.
- It leaves out synthetic members, lambdas, anonymous and generated types, constructors, `equals`, `hashCode` and `toString`, record accessors, Kotlin `componentN` and `copy`, enum `values` and `valueOf`, the Kotlin `Companion` field and its getter, the `Continuation` parameter, and names with `$` or `-`. A `...Kt` class stays: it is real code.
- A static field drawn as an association loses its static mark.
- A neighbor shows its name and stereotype only. A short name that two drawn types share is written in full.
- It shows what was compiled: Kotlin properties appear as a field and a getter, a suspend function returns `Object`, and top-level functions belong to a `...Kt` class. Visibility is that of the bytecode, which can differ from the source: a public Kotlin `val` is a private field. An enum constant that is an alias, such as `DEFAULT = RED`, is drawn as a literal. Generics are erased: `T value` is `Object`, `List<String>` is `List` and `List<? extends X>` gives no association. Enum literals and attributes are sorted by name.
- Above 15 types it warns. Above 500 links or 50000 characters, the default limits of Mermaid 12.4.1, it writes nothing.

## Evidence and uncertainty

- Accompany the diagram with a table: relationship, evidence (`file:symbol`) and status: verified, inferred or unverified.
- Here a dashed line means dependency or realization, not inferred. Mark an inferred relationship with "(inferred)" in its label.
- These are inferred until the code proves them: a composition, a lower bound of 1, the type of an untyped field and the class that is injected at run time.
- If the user asked only for the diagram, omit the table and mention only what is inferred or unverified.

## Writing it in Mermaid

- Start with `classDiagram`. Write the members inside `class Name { }`, one per line. For a name with spaces use a label: `class line["Order line"]`. `note for Order "Text"` attaches a note; break its lines with `<br/>`, because `\n` is drawn as text, although [MER-1] documents it.
- Mermaid decides by the parentheses: a line with `()` goes to the operations and any other line to the attributes [MER-1]. An attribute whose default value has parentheses, such as `+created : Instant = now()`, is drawn among the operations, with no error.
- An attribute is drawn as it is written. Write the return type of an operation after a space: `+total() Money`. With the UML colon, `+total() : Money` is drawn as `+total() : : Money`, with no error.
- Write generic types with tildes: `class Repository~T~`, `List~OrderLine~`. With angle brackets, `+items : List<String>` is drawn as `+items : List`, with no error. `Map~K, V~` is drawn well, although [MER-1] says that a comma is not supported; `List~Pair~K,V~~` is drawn as `List<Pair>K,V<>`, with no error.
- Write the annotation on the first line of the body. Only one is drawn: a second `<<...>>` line disappears with no error. For several, use one pair: `<<Entity, Auditable>>`. A hyphen is accepted in the body; the separate form `<<Value-Object>> Order` is a parse error. So are braces inside a member: write `{readOnly}` as `#123;readOnly#125;`.
- A relationship is `A "1" --> "0..* items" B : name`. Each end takes one quoted text: write the multiplicity and the end name together, `"1..* lines"`. Without the quotes, a range such as `0..*` is a parse error, and a single `1` joins the name of the class: `A 1 --> B` draws a class `A1`, with no error. The label after the colon is for the name of the relationship, a keyword such as «use» or "(inferred)"; never for an end name. Write it without quotes, which would be drawn, and without a second colon, which is a parse error.
- The symbol belongs to the class beside it: `Part o-- Whole` draws the diamond on `Part`, with no error. `--|>` is a generalization and `..|>` a realization; one for the other changes the meaning with no error.
- `namespace Name { }` groups classes and accepts only class definitions: a relationship inside it is a parse error. A relationship that names a namespace does not reach its frame: it draws a new class with that name, with no error.

- With the default look of 12.4.1, a dashed line that another line crosses can be drawn solid, so a realization reads as a generalization, and **it raises no error**. Add `look: classic` in the front matter, as in the example.

## Example

This system is fictitious: in a real project, each relationship needs evidence.

```mermaid
---
title: "Orders: design classes (current code)"
config:
  look: classic
---
classDiagram
    direction LR
    class PlaceOrder {
        +execute(command : PlaceOrderCommand) OrderId
    }
    class Order {
        -id : OrderId
        -status : OrderStatus
        +addLine(product : ProductId, quantity : int) void
        +total() Money
    }
    class OrderLine {
        -quantity : int
    }
    class OrderRepository {
        <<interface>>
        +save(order : Order) void
    }
    Order "1" *-- "1..* lines" OrderLine
    Order "*" --> "1 buyer" Customer
    PlaceOrder --> "1 orders" OrderRepository
    PlaceOrder ..> Order : creates (inferred)
    OrderRepository ..> Order
    JpaOrderRepository ..|> OrderRepository
```

Legend: solid arrow, association toward the class that is referenced; filled diamond, composition, on the side of the whole; dashed arrow, dependency; dashed line with a hollow triangle, realization of the interface; text at an end, multiplicity and role name. The colors are those of the Mermaid theme and mean nothing.

## Common mistakes

- Drawing every class and every member of a module.
- Drawing a field both as an attribute and as an association.
- Drawing composition for any field, or an association for a type that is only a parameter.
- Confusing generalization (solid line) with realization (dashed line), pointing the triangle at the subclass or writing the multiplicity at the wrong end.
- Drawing tables, keys and join tables: that is an ERD (`entity-relationship-diagrams.md`).
- Reading a dashed line as inferred.

## Review checklist

- Does the title state the scope, the level and whether it is the current or the proposed code?
- Does the diagram answer one question with about a dozen classes or fewer?
- Does every association have a multiplicity at each navigable end, and a role name where two associations join the same classes?
- Does each triangle point to the general type or to the interface, with a solid or a dashed line as it corresponds?
- Does each relationship have evidence, including the life cycle behind each composition, or is it marked "(inferred)"?
- Was the diagram rendered and checked for members in the wrong compartment, lost generic types, a missing annotation and a doubled colon?

## Sources

Checked against the original text on 2026-12-27.

- [UML-1] OMG, *Unified Modeling Language*, version 2.5.1, formal/2017-12-05: https://www.omg.org/spec/UML/2.5.1/PDF. The site rejected the automated download; the copy of 2026-10-20 at https://web.archive.org/web/20261020011506/https://www.omg.org/spec/UML/2.5.1/PDF was read.
- [AMB-1] Ambler, style guide for class diagrams: https://agilemodeling.com/style/classdiagram.htm. The page gives most guidelines only as a title. It also advises against classes with two compartments and against a multiplicity of `*`; the skill does not adopt either.
- [MER-1] Mermaid, class diagrams, documentation of version 12: https://mermaid.js.org/v12/syntax/classDiagram.html

Every Mermaid behavior of the tables and of "Writing it in Mermaid", the unquoted multiplicity and the example were rendered with Mermaid 12.4.1. The table of what the code says is a skill guideline and was not checked against the documentation of each language.
