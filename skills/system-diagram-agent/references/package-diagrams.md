# Package diagrams

Use this reference to choose, build and review UML package diagrams. Sourced rules carry a marker such as [UML-1]; the URLs are at the end. Those marked **Skill guideline** are the skill's own decisions, not part of a standard.

## Definition and purpose

A package is a namespace for its members [UML-1 §12.2.3.1]. A package diagram shows packages and the dependencies between them [FAK-1]. It is one of the UML structure diagrams, which show what does not depend on time [UML-1 Annex A].

It answers these questions:

- Into which namespaces is the code divided?
- Which package depends on which?
- Are there cycles, or dependencies that skip a layer?

It does not show the detail of the classes, the processes that run or the units that are deployed.

## Choosing the diagram

This whole section is a **skill guideline**.

| Need | Diagram |
|---|---|
| Namespaces and the dependencies between them | Package diagram |
| Dependencies between the build modules of a compiled Java or Kotlin project | Module map, drawn by a script. See `code-graph.md` |
| Replaceable units and the interfaces they provide and require | Component diagram. See `component-diagrams.md` |
| What one class or component is made of | Composite structure diagram. See `composite-structure-diagrams.md` |
| Folders and files | Project structure diagram. See "Worktree exploration" in `SKILL.md` |

**A package is not a folder.** Draw the namespaces that the language declares. Where the language has none, use the directory of each importable module and say so.

## Elements

| Element | UML notation [UML-1] | Mermaid `flowchart` [MER-1] |
|---|---|---|
| Package | Rectangle with a small tab on its top left. The name goes inside the rectangle (§12.2.4) | `id["name"]`. The tab is lost |
| Package with its members shown | The members go inside the rectangle and the name goes in the tab (§12.2.4) | `subgraph id["name"]` … `end` |
| Dependency | Dashed arrow from the client to the supplier: a change in the supplier may affect the client (§7.7.1, §7.7.4) | `client -.-> supplier` |
| Package import | Dashed arrow with an open arrowhead and «import» if it is public or «access» if it is private (§7.4.4.3) | `a -.->\|"«import»"\| b` |

**Skill guideline:** for code, draw a plain dependency, without a keyword. In UML, a package import adds the names of the members of a package to the importing namespace [UML-1 §7.4.3.3]; an `import` line in a source file only proves that one package needs the other. Keep «import» and «access» for requests that model UML namespaces.

## Construction rules

**Sourced**

- Give each package a short, descriptive name. If you cannot, it probably holds unrelated things [AMB-1].
- A dependency between two packages reflects a relationship between their contents [AMB-2].
- Avoid cyclic dependencies between packages [AMB-2].
- Place the layers vertically and the subpackages below their parent [AMB-2].
- Mark architectural layers with a stereotype on the package [AMB-2], for example `«domain»`.
- About seven elements, give or take two, keep a diagram readable [AMB-1].

**Skill guideline**

- The arrow goes from the package that needs to the package that is needed. Never reverse it to show who calls back or where data goes.
- When the diagram describes existing code, draw every cycle you find, with both arrows. Hiding it defeats the diagram.
- Draw only the external libraries that matter to the question, one node each, outside the system's package. Omit the standard library.
- Omit test packages unless they are the question, and say that you omitted them.

## Deriving the packages from the code

This whole section is a **skill guideline**.

1. Choose the scope and the depth: `com.example.shop.*`, one level.
2. List the packages from the declarations in the source files, not from the folder names.
3. Read the imports of each file and assign each one to its package. Keep those that cross a package.
4. Draw one arrow per pair of packages. Note how many files import and one of them as evidence.
5. Look for what the imports do not show, and mark it as inferred.

| What to look for | What it represents |
|---|---|
| `package` and `import` (Java, Kotlin), `namespace` and `using` (C#), `package` and import paths (Go) | Packages and dependencies |
| `import` and `from … import` with the directories of modules (Python), `import` and `require` with directories or workspace packages (JavaScript, TypeScript) | Packages and dependencies. Say that the package is a directory |
| `pom.xml`, `build.gradle`, `package.json`, `go.mod`, `pyproject.toml` | External packages |
| Reflection, dynamic imports, class names in strings or configuration | Dependencies that no import shows |

In a compiled Java or Kotlin project, draw the packages from the code graph. Build it with `scripts/build_graph.py` (see `code-graph.md`) and then run:

```bash
python "<skill>/scripts/generate_package_diagram.py" \
  --graph /path/outside/the/project/graph \
  --package com.example.shop \
  --depth 1 \
  --format md
```

- `--package`: draws this package and those below it. By default, the longest package that all scanned types share. Without a shared one, the top packages are drawn with no outer box, the title names `*` and the classes of the default package are in a box named `.`.
- `--depth`: levels below that package. Default 1.
- `--exclude`: omits drawn packages by their full name, such as `'*.util'`. Repeatable.
- `--output`, `--format all|mmd|md` and `--lang`, as in the other scripts.

Each arrow shows how many pairs of classes depend across the two packages; the Markdown gives one pair as evidence. Its limits:

- The graph reflects the last build. It does not see reflection or class names in configuration, and it counts generated classes.
- Nested, anonymous and local classes (`Outer$1`), which include Kotlin lambdas, count as their outer class.
- Without dependencies between the drawn packages, the boxes go from left to right and the Markdown says so.
- External libraries are not drawn. Types outside `--package` are only counted.
- Above 500 arrows or 50000 characters, the default limits of Mermaid 12.4.1, the script stops and writes nothing.

The module map of `build_graph.py` groups the classes by build path, not by package, so the two diagrams can differ.

## Evidence and uncertainty

This whole section is a **skill guideline**.

- Accompany the diagram with a table: dependency, evidence (`file:line` of one import and the number of files) and status: verified, inferred or unverified.
- Write "(inferred)" in the label of the unconfirmed dependency. Do not use a dashed line for that: here every dependency is dashed.
- Distinguish the current packages from the proposed ones in the title.

If the user asked only for the diagram, omit the table and mention only what is inferred or unverified.

## Writing it in Mermaid

Mermaid has no package diagram: it is not in the list of diagram types of its documentation [MER-1] or in version 12.4.1. Use a `flowchart`.

- Add `look: classic` in the front matter, as in the example. With the default look of 12.4.1, a dashed arrow that another arrow crosses can be drawn solid, and **it raises no error**.
- With a `subgraph` and the default layout of 12.4.1, an arrow that closes a cycle can be drawn without its arrowhead, and **it raises no error**. Look at the image; `layout: dagre` under `config`, next to `look`, draws it. `generate_package_diagram.py` writes both.
- A package with subpackages is a `subgraph`. A dependency can start or end at the subgraph itself [MER-1].
- The flowchart arrowhead is filled; the UML one is open. The tab of the package is lost too. Say that the diagram is an approximation of the UML notation if the reader expects it.

To show the classes inside each package, use `classDiagram` with `namespace` [MER-2]. Its `..>` is the UML dependency arrow, dashed and open. Keep `look: classic` here too: with the default look a crossed dashed line can be drawn solid.

```mermaid
---
config:
  look: classic
---
classDiagram
    direction LR
    namespace orders {
        class OrderController
        class OrderService
    }
    namespace payments {
        class PaymentGateway {
            <<interface>>
        }
    }
    OrderController ..> OrderService
    OrderService ..> PaymentGateway
```

There, relationships only join classes. `orders ..> payments` creates two new classes with those names, outside the namespaces, and **it raises no error**.

## Example

```mermaid
---
title: "Online store: current package dependencies"
config:
  look: classic
---
flowchart TB
    subgraph shop["com.example.shop"]
        web["web"]
        orders["orders"]
        payments["payments"]
        catalog["catalog"]
        shared["shared"]
    end
    stripe["com.stripe<br/>(external library)"]
    web -.-> orders
    orders -.-> payments
    orders -.-> catalog
    payments -.-> shared
    catalog -.-> shared
    payments -.-> stripe
    catalog -.->|"(inferred)"| orders
```

The last arrow closes a cycle between `orders` and `catalog`; the diagram keeps it visible.

## Common mistakes

- Copying the folder tree and calling it a package diagram.
- Drawing the arrow from the imported package to the one that imports it.
- Hiding a cycle to make the layers look clean.
- Writing «import» on every arrow because the code has `import` lines.
- Presenting the intended layers as if they were the current dependencies.

## Review checklist

- Does the title say which system it is and whether the packages are the current or the proposed ones?
- Does each package exist as a namespace in the code, or is it stated that it is a directory?
- Does each arrow go from the package that needs to the one that is needed?
- Are all the dependencies dashed in the rendered image?
- Are the cycles visible?
- Does each dependency have evidence or is it marked as inferred?
- Was it rendered and checked for missing text and for lines that cross a title?

## Sources

Checked against the original text on 2026-12-27.

- [UML-1] OMG, *Unified Modeling Language*, version 2.5.1, formal/2017-12-05: https://www.omg.org/spec/UML/2.5.1/PDF. The site rejected the automated download; the copy of 2026-10-20 at https://web.archive.org/web/20261020011506/https://www.omg.org/spec/UML/2.5.1/PDF was read.
- [AMB-1] Ambler, package diagrams: https://agilemodeling.com/artifacts/packageDiagram.htm
- [AMB-2] Ambler, style guide: https://agilemodeling.com/style/packageDiagram.htm. It also proposes arranging use case package diagrams horizontally; the skill does not cover those.
- [FAK-1] Secondary source: Kirill Fakhroutdinov, https://www.uml-diagrams.org/package-diagrams.html. Read in the copy of 2026-07-16 at web.archive.org.
- [MER-1] Mermaid, flowcharts: https://mermaid.js.org/syntax/flowchart.html
- [MER-2] Mermaid, class diagrams: https://mermaid.js.org/syntax/classDiagram.html

The solid arrow with the default look, `look: classic`, the dependency that ends at a subgraph and the relationship between two namespaces were checked with Mermaid 12.4.1. The table of languages is a skill guideline and was not checked against the documentation of each language.
