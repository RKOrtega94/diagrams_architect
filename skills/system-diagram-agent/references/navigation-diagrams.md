# Navigation diagrams

Use this reference to choose, build and review site maps and navigation diagrams. Sourced rules carry a marker such as [GAR-1]; the URLs are at the end. Those marked **Skill guideline** are the skill's own decisions, not part of a standard.

## Definition and purpose

This reference covers two diagrams:

- A **site map** shows the pages or screens of a product and how they are organized. It describes the content pieces and the relationships between them [NNG-1].
- A **navigation diagram** shows how the user moves between pages or screens to complete a task. NN/g calls it a user flow: the typical or ideal set of steps needed to accomplish a common task with a product [NNG-2].

They answer these questions:

- Which pages or screens exist and how are they grouped? (site map)
- From each screen, where can the user go, and with which action? (navigation)
- Which screens require a condition, such as being signed in?
- Where does a task start and where can it end?

Both show the macrostructure: just enough detail to give the big picture. If you find yourself drawing buttons and fields, the diagram has too much detail [GAR-1].

The organization of the content is not the navigation. Navigation is the set of interface components, such as menus, breadcrumbs and related links, that help users find content [NNG-1], and the conceptual structure is not the same as the navigational structure [GAR-1]. Therefore a site map does not state which links exist, and neither diagram shows every link [GAR-1].

## Choosing the diagram

| Need | Diagram |
|---|---|
| Which pages or screens exist and how they are organized | Site map |
| How the user moves between screens to complete a task | Navigation diagram |
| Content and arrangement of one screen | Wireframe. See `wireframes.md` |
| Steps, decisions and errors of a process, with or without screens | Flowchart. See `flow-diagrams.md` |
| Who uses the system and for what | Use cases. See `use-case-diagrams.md` |
| What a user does, thinks and feels across channels and over time | User journey map [NNG-2]. Not covered by this skill |
| States of one screen or component and what changes them | State machine. See `state-diagrams.md` |

**Difference from a flowchart. Skill guideline:** in a navigation diagram, each node is a page or screen that the user sees, and each arrow is a move from one to another. In a flowchart, each node is a step, and many steps have no screen. If most nodes would be validations or calls, draw a flowchart (`flow-diagrams.md`).

## Elements

The shapes come from Garrett's visual vocabulary [GAR-1].

| Element | Meaning [GAR-1] | Shape [GAR-1] | Mermaid [MER-1] |
|---|---|---|---|
| Page | Unit of presentation, not necessarily of implementation | Rectangle | `id["Name"]` |
| Pagestack | Group of functionally identical pages | Stack of rectangles | `id["Name"]` and `id@{ shape: st-rect }` |
| File | Data delivered for use outside the browser, such as a PDF | Document with a folded corner | `id["Name"]` and `id@{ shape: doc }` |
| Connector | Conceptual relationship between two elements | Line | `---` |
| Arrow | Direction in which the user moves toward completing the task | Arrow | `-->` |
| Decision point | One user action can produce one of several results, and the system decides which | Rhombus | `id{"Question?"}` |
| Area | Group of pages that share an attribute | Rectangle with rounded corners | `subgraph id["Name"]` |
| Conditional area | Pages that require a condition, such as a valid login | The same with a dashed border | `subgraph`, plus `style id stroke-dasharray: 5 5` |

An arrow is not a one-way street: the user may go back, and the arrow only shows where they will probably want to go [GAR-1]. Do not draw the way back. Garrett also defines a dashed conditional connector, a crossbar for a move that cannot be undone, continuation points, flow references, conditional branches, selectors and clusters [GAR-1]. **Skill guideline:** do not use them. In this skill a dashed line means "inferred"; write the condition in the label of the arrow or use a conditional area. Mermaid cannot draw the crossbar; write "(no way back)" in the label.

## Construction rules

**Sourced**

- Give each page a label that is unique in the diagram. It does not need to match a title or a file name [GAR-1].
- Use a pagestack for pages that work the same, such as the page of each product [GAR-1]. Do not draw one node per record.
- In a site map, the pages are commonly organized as a tree, but a tree is not required [GAR-1].
- Label an arrow only when the user's action needs to be clarified [GAR-1].
- Connectors and arrows point to pages, not to areas; an area only encloses pages [GAR-1].
- A navigation diagram covers one specific objective within one product [NNG-2].

**Skill guideline**

- Site map: lines without arrowheads, no decisions, from the entry page downward.
- Navigation diagram: one task per diagram. The title names the task and says whether it is the current or the proposed design.
- Name each page as the user sees it, with its title or its menu entry, not with the route or the component. Keep the route in the evidence table.
- Draw a dialog, a tab or a step of a form only if it has its own route or the task cannot be understood without it.
- Do not draw the links of the header or the footer from every page. State them in a note, for example: "Home, Cart and Account are reachable from every page".
- Draw the redirects for unmet conditions and the result of a failed form that the code contains, not only the ideal path.

## Deriving the diagram from the code

This whole section is a **skill guideline**, except where indicated.

1. Find where the routes or screens are declared.
2. List each one as a page. Turn a route with parameters, such as `/products/:id`, into one page or one pagestack.
3. For a site map, nest the pages as the menus and breadcrumbs present them. The nesting of the routes is evidence of the URLs, not of what the user sees; if both differ, say so.
4. For a navigation diagram, choose the task and its entry page. Follow the links, the navigation calls and the redirects to each result.
5. Turn each guard into a conditional area or a decision point, with the page the user is sent to when the condition fails.
6. Note the file and symbol of each page and each arrow, and check the paths against the end-to-end tests, if there are any. Report a page that no link reaches; do not connect it.

| What to look for | What it represents |
|---|---|
| Route tables, route folders, navigation graphs, URL configuration | Pages and their nesting |
| Menu, tab bar, breadcrumb and footer components | Organization that the user sees; global navigation |
| Links and navigation calls, such as `href`, `<Link>`, `navigate()` or `router.push()` | Arrows |
| Route guards, middleware, role checks | Conditional areas and decision points |
| Form handlers that navigate on success and on error | One labeled arrow per result. Add a decision point only when the result needs a question of its own |
| Links in emails, deep links, callbacks from other systems | Entry pages of a task |

The code shows which moves are possible, not which ones users make. NN/g recommends usability testing to obtain user flows [NNG-2]: do not call a path "typical" without that evidence. Routes that come from a CMS or from the server, and links built at run time, may not be visible in the repository; declare it.

## Evidence and uncertainty

- Accompany the diagram with a table: page or arrow, route, evidence (`file:symbol`) and status: verified, inferred or unverified.
- Draw inferred arrows with a dashed line (`-.->`) and write "(inferred)" in the label.
- If the user asked only for the diagram, omit the table and mention only what is inferred or unverified.

## Writing it in Mermaid

- Mermaid has no site map or navigation diagram type; use `flowchart` [MER-1]: `TD` for a site map and `LR` for a navigation diagram.
- Put all texts in double quotes. The rules of "Writing it in Mermaid" in `flow-diagrams.md` also apply here.
- Shapes set by name, such as `st-rect` and `doc`, exist since Mermaid 11.3.0 [MER-1]. For an older viewer, use a rectangle and say "(several pages)" or "(file)" in the text.
- Write each shape statement on its own line, after the text. A `label` inside `@{ }` is read as Markdown: `**x**` becomes bold and loses the asterisks, **with no error**.
- `style id stroke-dasharray: 5 5` draws the dashed border of a conditional area. Give the subgraph a title that states the condition.
- `A x--> B` draws a plain arrow, without a cross and without an error. `A x--x B` draws a cross on both ends [MER-1].
- In `flowchart`, a crossed dashed arrow can be drawn solid with no error: see "Writing it in Mermaid" in `flow-diagrams.md`.

## Examples

This product is fictitious: in a real project, each page and each solid arrow needs evidence.

```mermaid
---
title: "Site map: Store (current)"
---
flowchart TD
    home["Home"]
    catalog["Catalog"]
    products["Product pages"]
    products@{ shape: st-rect }
    cart["Cart"]
    home --- catalog --- products
    home --- cart
```

```mermaid
---
title: "Navigation: checkout (current)"
---
flowchart LR
    cart["Cart"]
    gate{"Signed in?"}
    signin["Sign in"]
    subgraph members["Requires sign-in"]
        shipping["Shipping"]
        payment["Payment"]
        done["Order confirmed"]
    end
    cart -->|"Check out"| gate
    gate -->|"No"| signin
    gate -->|"Yes"| shipping
    signin -->|"Valid credentials"| shipping
    signin -->|"Invalid credentials"| signin
    shipping -->|"Continue"| payment
    payment -->|"Pay"| done
    payment -.->|"Payment declined (inferred)"| payment
    style members stroke-dasharray: 5 5
```

Legend: rectangle, page; stack, group of pages that work the same; rhombus, result that the system decides; dashed border, pages that require the condition in its title; line, organization; arrow, move of the user; dashed arrow, inferred move.

## Generating the diagram with the script

`scripts/generate_model_diagram.py` draws the navigation diagram of one task, not a site map, from a JSON model that you write, as Mermaid (`.mmd`) and Markdown with a legend, a table of elements and a table of arrows, each with its status and evidence. It needs no Graphviz. It checks the model and draws it; it does not read the code.

```json
{
  "type": "navigation",
  "title": "Navigation: checkout (current)",
  "elements": [
    {"id": "cart", "kind": "page", "name": "Cart", "status": "verified", "evidence": "/cart, web/src/routes.tsx:CartPage"},
    {"id": "gate", "kind": "decision", "name": "Signed in?", "status": "verified", "evidence": "web/src/guards.ts:requireSession"},
    {"id": "signin", "kind": "page", "name": "Sign in", "status": "verified", "evidence": "/signin, web/src/routes.tsx:SignInPage"},
    {"id": "members", "kind": "conditional_area", "name": "Requires sign-in", "status": "verified", "evidence": "web/src/guards.ts:requireSession"},
    {"id": "shipping", "kind": "page", "parent": "members", "name": "Shipping", "status": "verified", "evidence": "/checkout/shipping, web/src/routes.tsx:ShippingPage"},
    {"id": "payment", "kind": "page", "parent": "members", "name": "Payment", "status": "verified", "evidence": "/checkout/payment, web/src/routes.tsx:PaymentPage"},
    {"id": "done", "kind": "page", "parent": "members", "name": "Order confirmed", "status": "verified", "evidence": "/checkout/done, web/src/routes.tsx:DonePage"}
  ],
  "relationships": [
    {"from": "cart", "to": "gate", "label": "Check out", "status": "verified", "evidence": "web/src/Cart.tsx:onCheckout"},
    {"from": "gate", "to": "signin", "label": "No", "status": "verified", "evidence": "web/src/guards.ts:requireSession"},
    {"from": "gate", "to": "shipping", "label": "Yes", "status": "verified", "evidence": "web/src/guards.ts:requireSession"},
    {"from": "signin", "to": "shipping", "label": "Valid credentials", "status": "verified", "evidence": "web/src/SignIn.tsx:onSubmit"},
    {"from": "signin", "to": "signin", "label": "Invalid credentials", "status": "verified", "evidence": "web/src/SignIn.tsx:onSubmit"},
    {"from": "shipping", "to": "payment", "label": "Continue", "status": "verified", "evidence": "web/src/Shipping.tsx:onContinue"},
    {"from": "payment", "to": "done", "label": "Pay", "status": "verified", "evidence": "web/src/Payment.tsx:onPay"},
    {"from": "payment", "to": "payment", "label": "Payment declined", "status": "inferred"}
  ]
}
```

```bash
python "<skill>/scripts/generate_model_diagram.py" \
  --input ./checkout.json \
  --output ./checkout \
  --format md
```

The paths in the example are fictitious.

- `type` is `navigation`. `type`, `title` and `elements` are required; `notes` is a list of sentences written under the legend of the `.md` file, such as the pages reachable from every page.
- Each element has `id`, `kind` (`page`, `pagestack`, `file`, `decision`, `area` or `conditional_area`) and `name`, and may have `parent` (an area), `status` and `evidence`. The table has no column for the route: write it at the start of `evidence`.
- Elements and relationships take `status`: `verified`, `inferred` or `unverified`, which is the default. `verified` requires `evidence`. Any other status is written in the text, and an arrow is also drawn dashed.
- Each relationship has `from` and `to`; `label` is optional. A page can point to itself.
- The script rejects, with exit code 2 and no output, an arrow to an area, two pages, pagestacks or files with the same name, an area with nothing inside, an element inside something that is not an area, an unknown or repeated key and a `verified` item without evidence.
- More than 500 arrows or 50000 characters is exit code 1: split the model.
- **The script does not check whether the evidence is true**, or whether the diagram covers one task. Review the model and look at the rendered diagram.
- `--format` chooses `mmd` or `md`. `--output` is relative to the current directory and defaults to `model-diagram`. `--lang` chooses the language of the fixed texts; the texts of the model are drawn as written.

## Common mistakes

- Presenting the route tree as the site map without checking the menus.
- Drawing every link, including the header and the footer, from every page.
- Drawing buttons, fields or the layout of a page.
- Adding validations and calls without a screen: that is a flowchart (`flow-diagrams.md`).
- Omitting the sign-in redirect or the error result of a form.
- Calling a path typical when it was only read in the code.

## Review checklist

- Does the title say whether it is a site map or the navigation of a task, and whether it is the current or the proposed design?
- Is each node a page or screen that the user sees, with a unique name?
- In a site map: are there no arrowheads or decisions, and does the grouping match the menus?
- In a navigation diagram: is there one task, with an entry page and a result?
- Do the pages behind a guard show the condition and where the user goes when it fails?
- Does each page and arrow have evidence or is it marked as inferred?
- Was the diagram rendered and checked for missing text?

## Sources

Checked against the original text on 2026-12-27.

- [GAR-1] Jesse James Garrett, "A visual vocabulary for describing information architecture and interaction design", version 1.1b, 2002. The site answered over `http` only: http://www.jjg.net/ia/visvocab/
- [NNG-1] Nielsen Norman Group, "The Difference Between Information Architecture (IA) and Navigation": https://www.nngroup.com/articles/ia-vs-navigation/
- [NNG-2] Nielsen Norman Group, "User Journeys vs. User Flows": https://www.nngroup.com/articles/user-journeys-vs-user-flows/
- [MER-1] Mermaid, flowcharts: https://mermaid.js.org/syntax/flowchart.html

The shapes, the dashed border, `x-->`, `x--x`, the `label` read as Markdown and both examples were rendered with Mermaid 12.4.1. The rectangle fallback was not tried in a viewer older than 11.3.0.
