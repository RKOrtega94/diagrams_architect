# Mind maps

Use this reference to decide whether a mind map is appropriate, and to build and review it. Sourced rules carry a marker such as [WIKI-1]; the URLs are at the end. Those marked **Skill guideline** are the skill's own decisions, not part of a standard.

## Definition and purpose

A mind map organizes information in a hierarchy around a central concept. The main ideas connect to the center and the others branch out from them [WIKI-1].

It answers these questions:

- Which topics or parts are there?
- How are they grouped?
- What remains to be investigated?

There is no strict notation, unlike UML: a mind map relies on arbitrary mnemonic associations [WIKI-1]. That is why it serves to explore and summarize, but not to specify or prove an architecture.

## When to use it

This whole section is a **skill guideline**.

**Use it to:**

- Give a first view of an unfamiliar project.
- Organize findings and open questions during an analysis.
- Summarize an architectural assessment, with one branch per criterion.
- Agree on the scope before choosing more precise diagrams.

**Do not use it for:**

| Need | Use instead |
|---|---|
| Dependencies or communication between parts | Context, containers, components or packages. See `c4-diagrams.md`, `component-diagrams.md` and `package-diagrams.md` |
| Order, conditions or errors | Flowchart. See `flow-diagrams.md` |
| A plain sequence of steps | Basic flow map. See `flow-diagrams.md` |
| Folders and files | `scripts/generate_project_structure.py` |
| Pages of a product and how they are organized | Site map. See `navigation-diagrams.md` |
| Entities and cardinality | Entity-relationship. See `entity-relationship-diagrams.md` |
| Concepts with named cross-relationships | Concept map |

If the user asks for a mind map, deliver it. If they also ask about relationships, accompany it with the diagram that shows them.

### Not to be confused with the concept map

In a concept map, the lines carry words that explain the relationship, and there are cross-links between branches [CMAP-1]. A mind map is a tree around a central concept [WIKI-1]. Mermaid `mindmap` defines the hierarchy only through indentation [MER-1]; its documentation does not describe cross-links or labels on the lines. For a concept map use `flowchart`.

## Construction rules

This whole section is a **skill guideline**.

- A single center: the name of the system or the question being explored.
- Between three and seven main branches.
- A single grouping criterion at the first level. Do not mix domains with layers or teams without a reason.
- Up to three levels below the center. If a branch needs more, give it its own map.
- Between one and four words per node. Explanations go in the accompanying text.
- Each element appears only once. If it fits in two branches, choose the main one.
- The order and position of the branches mean nothing. Say so if it can cause confusion.
- Color does not convey information by itself.

## Building it from a project

This whole section is a **skill guideline**.

Useful branches for a software system. Omit those that have no content:

| Branch | What it includes | Evidence |
|---|---|---|
| Domains | Business capabilities | Use cases, entities, routes |
| Entry points | API, events, tasks, interfaces | Route registration, consumers, scheduled tasks |
| Data | Data stores and what they keep | Connections, migrations, models |
| Integrations | External systems | Clients in use, contracts |
| Operations | Deployment, observability | Manifests, configuration in use |
| Risks | Findings with impact | Code or tests that demonstrate it |
| To verify | What is inferred or unknown | The open question |

1. Gather the findings with their evidence.
2. Choose the grouping criterion.
3. Place under "To verify" everything that has no evidence. A folder name or an installed dependency is not enough.
4. Reduce each node to a few words.
5. List the evidence outside the map.

A node cannot show its status clearly. That is why the "To verify" branch is mandatory when there is something unconfirmed.

When delivering the map, state that the groupings are an interpretation.

## Writing it in Mermaid

```mermaid
%%{init: {"theme": "default", "themeVariables": {"cScaleLabel3": "#000000"}}}%%
mindmap
  root(("Store"))
    domains["Domains"]
      orders["Orders"]
      catalog["Catalog"]
    integrations["Integrations"]
      payments["Payment gateway"]
    data["Data"]
      postgres["PostgreSQL"]
    toVerify["To verify"]
      retries["Charge retries"]
```

- Keep the `init` line. Without it, the default theme writes the third branch in white on lilac, with little contrast. The line also pins the theme: rendered with the CLI dark theme (`-t dark`), the colors do not change. Checked with Mermaid 12.4.1. Skill guideline.
- Indentation defines the levels. Always indent with the same number of spaces: if the indentation is irregular, Mermaid does not fail, but chooses the parent on its own [MER-1].
- Write each node as `id["Text"]`. Without quotes, parentheses are interpreted as a shape: `Text (with detail)` is drawn as "with detail" and **loses the rest without warning**. That happens when the parenthesis closes the line; with text after it, as in `Other (note) tail` or `id[Text (x)]`, Mermaid raises `Parse error`. Checked with Mermaid 12.4.1.
- Inside the quotes, `{}`, `[]`, `()`, `#` encoded as `#35;` and `&` work. Checked with the same version.
- Avoid `::icon()` and `:::class`. They depend on fonts and styles that must be installed by whoever administers the site [MER-1].
- The documentation states that the icon syntax is experimental and may change [MER-1].
- Render the result and compare the number of nodes and their texts with the source. If the target viewer does not support `mindmap`, deliver a nested list.

## Common mistakes

- Using it as an architecture diagram.
- Repeating the folder tree.
- Presenting a grouping of your own as a real boundary of the system.
- Mixing facts and assumptions in the same branch.
- Writing full sentences in the nodes.
- Adding empty or generic branches, such as "Other".

## Review checklist

- Does a mind map answer the question, or is it necessary to show relationships or order?
- Is there a single center and a clear grouping criterion?
- Does it have at most three levels below the center?
- Are the nodes brief and not repeated?
- Is what is unconfirmed under "To verify"?
- Was the evidence delivered outside the map?
- Was it rendered, and do all the texts appear in full?

## Sources

Checked against the original text on 2026-12-26.

- [WIKI-1] Secondary source: https://en.wikipedia.org/wiki/Mind_map
- [CMAP-1] Novak and Cañas, *The Theory Underlying Concept Maps*: https://cmap.ihmc.us/docs/theory-of-concept-maps
- [MER-1] Mermaid, mind maps: https://mermaid.js.org/syntax/mindmap.html

The claims about improvements in memory or learning were left out: they come from studies with students and do not demonstrate usefulness for documenting software.
