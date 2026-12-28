# Wireframes

Use this reference to choose, build and review wireframes (user interface diagrams). Sourced rules carry a marker such as [WAI-1]; the URLs are at the end. Those marked **Skill guideline** are the skill's own decisions. No standard defines wireframes.

## Definition and purpose

A wireframe is a visual guide to the skeleton of a page: the arrangement of its content, interface elements and navigation [WIKI-1]. It usually has no typographic style, color or graphics, because it focuses on what a screen does, not on what it looks like [WIKI-1].

It answers these questions:

- Which elements does the screen contain and how are they arranged?
- What can the user do on it?
- What does it show when there is no data, while it loads or after a failure?

It does not show the visual design or how the user moves between screens.

## Choosing the diagram

| Need | Diagram |
|---|---|
| Content and arrangement of one screen | Wireframe |
| Which screens exist and how the user moves between them | Site map or navigation diagram. See `navigation-diagrams.md` |
| Who uses the system and for what | Use cases. See `use-case-diagrams.md` |
| What the final design will look like | Mockup [BAL-1]. Outside this skill |
| A candidate design to test by watching users work with it | Prototype [NNG-1]. Outside this skill |

A prototype is not defined by its detail: it can be clickable or static, and its fidelity varies separately in interactivity, visuals and content [NNG-1]. A low-fidelity wireframe is quick to produce and uses rectangles and labels to represent content; a high-fidelity one is closer to the real page and takes longer [WIKI-1].

## Elements

This table is a **skill guideline**. Mermaid has no wireframe diagram or form controls. A block diagram is used because the author decides where each block goes [MER-1]; the kind of control is written in the text.

| Element | Mermaid block [MER-1] |
|---|---|
| Screen, state and viewport | First block, full width: `Title["Orders list, current: empty (desktop)"]:4` |
| Heading, text, field, link, image | Rectangle that names its kind: `["Heading: Orders"]`, `["Search orders (text field)"]`, `["#35;1042 (link)"]`, `["Image: product photo"]` |
| Button or other action | Rounded ends: `New(["New order"])` |
| Width | `:n`, the number of columns the block spans |
| Gap | `space` or `space:n` |
| Region, such as a form | `block:Id:n` … `end`, with its own `columns` |
| Annotation | A number in the text, `(1)`, and a row in the table below the diagram |
| Inferred element | Dashed border and "(inferred)" in the text |

## Construction rules

**Sourced**

- Add annotations: notes next to the wireframe that explain behavior [WIKI-1].
- Give every field a descriptive label next to it: usually to the left or above, and to the right for checkboxes and radio buttons [WAI-1].
- Do not mark anything with color alone. For example, mark required fields with an asterisk [WAI-1].
- Show the feedback for interactions: the confirmation of a submission and the alert when something goes wrong. Feedback that needs a user action is prominent [WAI-1].
- The position of main elements, such as the header and the navigation, can change with the viewport size [WAI-1].
- A container can be empty because its content does not exist yet or cannot be displayed. If it shows nothing, the user cannot tell whether the content is loading or an error occurred. An empty state says what happened and offers a direct way to the key task [NNG-2].

**Skill guideline**

- Draw low visual fidelity with real texts: take the labels from the code, not from filler text.
- One screen, one state and one viewport per diagram. The first block names them and says whether the screen is the current or the proposed one. Add a viewport only when the arrangement changes.
- Draw the main state in full. For the empty, loading and error states that exist in the code, draw only the rows that change.
- Write the blocks in reading order: left to right, top to bottom.
- Do not draw arrows to other screens. See `navigation-diagrams.md`.
- With more than about 25 blocks, move a region to its own wireframe.

## Deriving the wireframe from the code

This whole section is a **skill guideline**.

1. Choose one route and find the template or component it renders.
2. Follow the component tree, starting at the shared layout that wraps the route.
3. List the elements in template order. Take the texts from the template or the translation files.
4. Take the fields, their types and the required marks from the form definition and its validation.
5. Look for conditional rendering: each branch is a state or an element that only some users see.
6. Read the layout code to place the elements.
7. Note the file and symbol of each element.

| What to look for | What it represents |
|---|---|
| Route table, page files, router configuration | Screen |
| Base templates and layout components (`{% extends %}`, `<Outlet>`, `<slot>`) | Shared regions: header, navigation, footer |
| `<form>`, form classes, validation schemas | Fields, labels, required marks and error messages |
| Conditions on loading, error or an empty list (`v-if`, `{#if}`, `{% empty %}`, ternaries) | States |
| Role or feature flag checks around an element | Element that only some users see; say which |
| Grid and flex rules, media queries, breakpoints | Arrangement and viewport variants |

Template order is not screen position: styles can move or hide elements. Unless you saw the screen running or a screenshot, say that the arrangement is inferred from the code.

## Evidence and uncertainty

- Accompany the diagram with a table: number, element, behavior, evidence (`file:symbol`) and status: verified, inferred or unverified.
- If the code has no empty, loading or error state, do not draw one. State it outside the diagram, for example: "No error state was found".

If the user asked only for the diagram, omit the table and mention only what is inferred or unverified.

## Writing it in Mermaid

- Start with `block-beta`. Mermaid 12.4.1 also accepts `block`, but older versions accept only `block-beta` [MER-2].
- Put all texts in double quotes. An unquoted text with parentheses raises a lexical error.
- Do not use a frontmatter `title`: it is not drawn and raises no error.
- Make the widths of each row add up to `columns`. Otherwise the widths come out wrong and no error is raised.
- Do not give a label to a `block:Id` region: it is drawn over the blocks inside. Put a full-width block above it.
- Keep each text short and on one line. Every column is as wide as the widest block, and every row as tall as the tallest, so one nested region makes all the other rows as tall as it: prefer a flat grid with `space`.
- Write `#35;` for `#`, and `#lt;` and `#gt;` for `<` and `>`. `&#35;` leaves the `&` visible, and a text between `<` and `>` is lost without warning.
- Do not use `end` as an identifier: it raises a parse error.
- Keep the `init` line of the example: the default theme fills the blocks with color.

## Example

```mermaid
%%{init: {"theme": "neutral"}}%%
block-beta
    columns 4
    Title["Orders list, current: with results (desktop)"]:4
    Logo["Store logo"] Search["Search orders (text field)"]:2 Account(["Account"])
    Heading["Heading: Orders"]:2 Filter["Status (dropdown): All"] New(["New order (1)"])
    H1["Order"] H2["Date"] H3["Status"] H4["Total"]
    R1["#35;1042 (link)"] R2["2026-12-20"] R3["Shipped"] R4["48.00 EUR"]
    Export(["Export CSV (2, inferred)"]) space Pager["Previous | Page 1 of 3 | Next"]:2
    classDef inferred stroke-dasharray:5 5
    class Export inferred
```

Legend: rectangle, content or field, with its kind in the text; rounded ends, action; number in parentheses, row of the table; dashed border, inferred element.

Empty state, only the rows that change:

```mermaid
%%{init: {"theme": "neutral"}}%%
block-beta
    columns 4
    Title["Orders list, current: empty (desktop)"]:4
    Message["Text: You have no orders yet."]:3 First(["Place your first order (3)"])
```

| No. | Element | Behavior | Evidence | Status |
|---|---|---|---|---|
| 1 | New order | Opens the order form | `web/src/pages/Orders.tsx:OrdersPage` | Verified |
| 2 | Export CSV | Shown only to administrators | `web/src/pages/Orders.tsx:canExport` | Inferred: the role check was not traced |
| 3 | Place your first order | Replaces the table when there are no orders | `web/src/components/EmptyOrders.tsx:EmptyOrders` | Verified |

No loading or error state was found in the code. The file paths in the table are illustrative.

## Common mistakes

- Drawing the visual design: colors, fonts or icons.
- Drawing only the state with data.
- Leaving a field without a visible label.
- Putting several screens, or arrows between them, in one wireframe.
- Presenting an arrangement read from the template as if it had been seen on screen.

## Review checklist

- Does the first block name the screen, the state and the viewport, and say whether it is the current or the proposed one?
- Does every field have a label and every action a name?
- Do the empty, loading and error states that exist in the code appear?
- Is anything marked only with color?
- Does each numbered element have a row in the table, with evidence or marked as inferred?
- Is the arrangement observed or marked as inferred?
- Was it rendered and compared block by block with the source, with no text missing?

## Sources

Checked against the original text on 2026-12-27.

- [WIKI-1] Secondary source: https://en.wikipedia.org/wiki/Website_wireframe
- [NNG-1] Nielsen Norman Group, "UX Prototypes: Low Fidelity vs. High Fidelity", 2016: https://www.nngroup.com/articles/ux-prototype-hi-lo-fidelity/
- [NNG-2] Nielsen Norman Group, "Designing Empty States in Complex Applications: 3 Guidelines", 2021: https://www.nngroup.com/articles/empty-state-interface-design/
- [WAI-1] W3C WAI, "Designing for Web Accessibility": https://www.w3.org/WAI/tips/designing/
- [BAL-1] Vendor source: https://balsamiq.com/blog/what-are-wireframes/
- [MER-1] Mermaid, block diagrams. The page describes version 13.0.0 and writes `block`: https://mermaid.js.org/syntax/block.html
- [MER-2] Mermaid 10.9.0, block diagram detector: https://github.com/mermaid-js/mermaid/blob/v10.9.0/packages/mermaid/src/diagrams/block/blockDetector.ts

The two examples and the behavior of the keyword, the quotes, the `title`, the row widths, the region label, the column and row sizes, `#35;`, `&#35;`, `<` and `>`, `end` and the theme were checked with Mermaid 12.4.1.
