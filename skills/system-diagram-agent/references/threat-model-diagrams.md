# Threat model diagrams

Use this reference to choose, build and review the diagrams of a threat model: a data flow diagram (DFD) with trust boundaries, analyzed with STRIDE, and attack trees. Sourced rules carry a marker such as [MS-2]; the URLs are at the end. Those marked **Skill guideline** are the skill's own decisions, not part of a standard. It serves the defensive analysis of the user's own system: every threat is recorded with its response and its status, and nothing describes how to carry out an attack.

## Definition and purpose

Threat modeling is the methodical review of a system design to discover and correct design-level security problems [MS-2]. It answers four questions: what are we working on, what can go wrong, what are we going to do about it, and did we do a good enough job [SEC-1]. The DFD is arguably the most common model for the first question [SEC-1]; for threat modeling it gains a fifth element, the trust boundary [MS-2].

The diagrams answer these questions:

- Where does the level of trust change, and which data crosses that line?
- What can go wrong at each element, category by category?
- What is the response to each threat, and is it in place?
- Which conditions let an attacker reach one goal, and which of them are closed?

It does not prove that the system is secure: even with every element analyzed, that cannot be proved [MS-2]. It does not prove a vulnerability either.

## Choosing the diagram

| Need | Diagram |
|---|---|
| Threats to each element, and to the data that crosses a trust boundary | DFD with trust boundaries, plus a threat table |
| The ways to reach one attacker goal, and which are closed | Attack tree |
| Data movement, without a security analysis | DFD. See `data-flow-diagrams.md` |
| What is inside and outside the system, before the analysis | Context diagram. See "Security and trust boundaries" in `context-diagrams.md` |
| Zones, subnets and allowed traffic | Network diagram. See `network-diagrams.md` |

## Elements

Processes, data flows, data stores and external entities are those of `data-flow-diagrams.md`; the threat modeling sources draw them with the same shapes and call the external entity an "interactor" [MS-2].

| Element | Meaning | Notation in the sources | Mermaid `flowchart` [MER-1] |
|---|---|---|---|
| Trust boundary | The border between trusted and untrusted elements [MS-2]; any location where the level of trust changes [SEC-2] | Dotted line [MS-2]; dotted line or box [MS-3] | `subgraph` with a dashed border and "Trust boundary:" in its title |
| Attack tree: root | The goal of the attacker [SCH-1] | Top node | `id["Goal: ..."]` |
| Attack tree: OR node | Its children are alternatives [SCH-1] | Unmarked: everything that is not an AND node is an OR node [SCH-1] | Links from the parent to each child |
| Attack tree: AND node | Its children are all needed to reach it [SCH-1] | Marked "AND" | A node `id(["AND"])` between the parent and its children |
| Attack tree: leaf | One way of achieving the goal, to which a value is assigned [SCH-1] | Bottom node | `id["Condition<br/>T2: status"]` |

## STRIDE

| Category | Meaning [MS-1] | Property it violates [MS-2] | Elements it affects [MS-2] |
|---|---|---|---|
| Spoofing | Using another user's authentication information | Authentication | Processes, external entities |
| Tampering | Malicious modification of data, stored or in transit | Integrity | Data flows, data stores, processes |
| Repudiation | Denying an action without other parties being able to prove otherwise | Non-repudiation | Processes, external entities |
| Information disclosure | Exposure of information to those who are not supposed to have access to it | Confidentiality | Data flows, data stores, processes |
| Denial of service | Denying service to valid users | Availability | Data flows, data stores, processes |
| Elevation of privilege | An unprivileged user gains privileged access | Authorization | Processes |

## Construction rules

**Sourced**

- Collapse similar elements inside one trust boundary into a single element [MS-2].
- Do not model the detail on both sides of a boundary at once. What lies on the other side is an external entity: that is what the boundary means [MS-2].
- A flow that crosses a boundary is more exposed than one inside it, but the one inside is not free of risk. Spend the effort accordingly [MS-2].
- Give each threat a response: mitigate, eliminate, transfer or accept. Record how each mitigation is implemented and why any remaining risk is accepted [SEC-1].
- Classify each threat as not mitigated, partially mitigated or fully mitigated [SEC-2]. The skill adds a fourth status, unverified: see "Deriving the threats from the code".
- Draw one attack tree for each attacker goal [SCH-1].
- Store the threat model so that those with a need to know can access it [SEC-1].

**Skill guideline**

- One system and one DFD level per diagram. The title says "Threat model", the level and whether the system is the current or the proposed one.
- Give every element an identifier: processes keep their number, external entities take E1, stores D1, flows F1. Threats take T1, T2 and so on in the table and refer to those identifiers. Do not write the threat identifiers on the DFD: the threat list changes more often than the diagram.
- A client that uploads or downloads with a signed URL talks to the storage directly. Draw the storage service as a process in its own trust boundary, with the bucket as its data store, so that no flow joins an external entity and a store.
- Name each boundary after what is trusted inside it. Nest boundaries when trust changes again inside one.
- Write each threat as a condition and its effect, such as "A buyer reads an order of another buyer". Do not write payloads, commands, tool names or step-by-step procedures, in the table or in a tree.
- A leaf of an attack tree is a condition that the system controls: stop there, and give it the identifier and the status of its threat. A condition outside the system is also a leaf: write "not analyzed" and do not expand it.
- Accompany the DFD with a threat table: identifier, element, STRIDE category, threat, response, mitigation, status and evidence (`file:symbol`). If the user asked only for the diagram, deliver it with its boundaries and say that the threats were not analyzed.

## Deriving the threats from the code

This whole section is a **skill guideline**.

1. Build the DFD with "Deriving the DFD from the code" in `data-flow-diagrams.md`.
2. Place a boundary wherever the code shows that trust changes, using the table below.
3. For each element, go through the STRIDE categories that affect it and look for the control in the code.
4. Record each threat with the control you found, or with the files you read and found none in.

| What to look for | What it represents |
|---|---|
| Authentication middleware, token verification, login routes | Boundary between anonymous and authenticated callers; control against spoofing |
| Role, permission and ownership checks | Boundary between roles; control against elevation of privilege |
| Schemas, parsers, parameterized queries | Control against tampering where data enters |
| TLS settings, encryption of stored data, password hashing | Control against disclosure and tampering of a flow or a store |
| Records of who did what in security-relevant actions | Control against repudiation |
| Rate limits, timeouts, size limits, quotas | Control against denial of service |
| Calls to third-party services, network zones | Boundary. For the zones, see `network-diagrams.md` |

Choose the status by what was checked. **Fully mitigated:** the control covers every path you followed. **Partially mitigated:** you found a path that the control does not cover. **Not mitigated:** you followed the whole path and it has no control. **Unverified:** you found no control in the files you read; name them, because the control may be in a gateway, in the infrastructure or in another repository.

Never write that the system "is vulnerable" or "can be exploited": reading the code shows whether a control is present, not whether an attack succeeds.

**Never copy** secrets, keys, tokens, real host names or personal data. Ask who will read the document. In one that leaves the team, leave out the threats that are not fully mitigated, the file and line of a missing control and the versions of the components.

## Writing it in Mermaid

- Mermaid has no threat model or attack tree type: neither is in the list of diagram types of its documentation or in version 12.4.1. Use `flowchart`. The rules of "Writing it in Mermaid" in `data-flow-diagrams.md` also apply here.
- Draw a trust boundary as a `subgraph` and make its border dashed with a `style` line, as in the example. Write "Trust boundary:" in the title, so that the meaning does not depend on the line or the color.
- Add `look: classic` in the front matter of the DFD. With the default look of 12.4.1, a dashed arrow that another arrow crosses can be drawn solid, and **it raises no error**.
- A node listed in two subgraphs is drawn only in the first one, and **it raises no error**. An element cannot sit in two boundaries that overlap: nest them or split the element.
- Draw the attack tree with `flowchart TB` and links without arrowheads (`---`). `treeView-beta` was discarded: it draws the tree as a folder listing in which every entry looks the same, so an AND node is only one more line of text.

## Example

This system is fictitious: in a real project, each flow, control and status needs evidence.

```mermaid
---
title: "Threat model: Store, level 0 DFD (current)"
config:
  look: classic
---
flowchart LR
    buyer["E1 Buyer"]
    payments["E2 Payment gateway"]
    subgraph backend["Trust boundary: Store backend"]
        p1(("1<br/>Take order"))
        p2(("2<br/>Charge order"))
        orders["D1 Orders"]
        orders@{ shape: datastore }
    end
    buyer -->|"F1 Order details"| p1
    p1 -->|"F2 Pending order"| orders
    orders -->|"F3 Amount due"| p2
    p2 -->|"F4 Charge request"| payments
    payments -->|"F5 Charge result"| p2
    p2 -.->|"F6 Payment status (inferred)"| orders
    style backend fill:none,stroke:#b00020,stroke-width:2px,stroke-dasharray:6 4
```

Legend: dashed box, trust boundary; circle, process; parallel lines, data store; rectangle, external entity; arrow, data flow; dashed arrow, inferred flow.

| ID | Element | Category | Threat | Response | Mitigation | Status | Evidence |
|---|---|---|---|---|---|---|---|
| T1 | F1 | Tampering | An order is accepted with a price that the buyer changed | Mitigate | The server computes the price again from the catalog | Fully mitigated | `orders/service.py:price_order` and its test |
| T2 | 1 | Spoofing | A session token taken from a buyer is accepted | Mitigate | Tokens expire after 30 minutes | Partially mitigated: a token is not bound to a device | `auth/session.py:verify` |
| T3 | D1 | Information disclosure | A buyer reads an order of another buyer | Mitigate | Owner check in the order routes, proposed | Unverified: no owner check in the files read | Read: `orders/routes.py`, `auth/session.py` |
| T4 | D1 | Information disclosure | The store is reached from outside the boundary | Mitigate | The store accepts connections from the backend only | Fully mitigated | `infra/network.tf:orders_db_ingress` |

```mermaid
---
title: "Attack tree: read an order of another buyer (current)"
---
flowchart TB
    goal["Goal: read an order<br/>of another buyer"]
    route["An order route returns it<br/>without an owner check<br/>T3: unverified"]
    session["The session of the<br/>other buyer is used"]
    and1(["AND"])
    leak["A session token leaks<br/>outside the system: not analyzed"]
    accept["The token is accepted<br/>T2: partially mitigated"]
    direct["The store is reached<br/>from outside the boundary<br/>T4: fully mitigated"]
    goal --- route
    goal --- session
    goal --- direct
    session --- and1
    and1 --- leak
    and1 --- accept
```

Legend: top node, goal; children of a node, alternatives; children of "AND", all needed; bottom node, condition with its threat and status.

## Generating the diagram with the script

`scripts/generate_model_diagram.py` draws the DFD with trust boundaries from a JSON model that you write, as Mermaid (`.mmd`) and Markdown with a legend and a table of flows with their status and evidence. It needs no Graphviz. It checks the model and draws it; it does not read the code.

```json
{
  "type": "threat-dfd",
  "title": "Threat model: Store, level 0 DFD (current)",
  "elements": [
    {"id": "buyer", "kind": "external", "name": "Buyer"},
    {"id": "payments", "kind": "external", "name": "Payment gateway"},
    {"id": "backend", "kind": "boundary", "name": "Store backend"},
    {"id": "p1", "kind": "process", "name": "Take order", "number": "1", "parent": "backend"},
    {"id": "p2", "kind": "process", "name": "Charge order", "number": "2", "parent": "backend"},
    {"id": "orders", "kind": "store", "name": "Orders", "parent": "backend"}
  ],
  "relationships": [
    {"from": "buyer", "to": "p1", "label": "Order details", "status": "verified", "evidence": "orders/routes.py:create_order"},
    {"from": "p1", "to": "orders", "label": "Pending order", "status": "verified", "evidence": "orders/service.py:save_order"},
    {"from": "orders", "to": "p2", "label": "Amount due", "status": "verified", "evidence": "billing/charge.py:load_order"},
    {"from": "p2", "to": "payments", "label": "Charge request", "status": "verified", "evidence": "billing/client.py:charge"},
    {"from": "payments", "to": "p2", "label": "Charge result", "status": "verified", "evidence": "billing/client.py:charge"},
    {"from": "p2", "to": "orders", "label": "Payment status", "status": "inferred"}
  ]
}
```

```bash
python "<skill>/scripts/generate_model_diagram.py" \
  --input ./threat-model.json \
  --output ./threat-model \
  --format md
```

The paths in the example are fictitious. The format and the rules are those of "Generating the diagram with the script" in `data-flow-diagrams.md`, with these differences:

- `type` is `threat-dfd` and at least one element has `kind` `boundary`. Put an element in a boundary with `parent`; a boundary can be inside another. `name` is what is trusted inside: the script adds "Trust boundary:".
- The script also rejects a boundary with nothing inside and a flow that starts or ends at a boundary.
- It writes the identifiers itself: external entities take E1, stores D1 and flows F1, in the order of the model; processes keep their number. **Add new elements and flows at the end of their list.** One inserted in the middle renumbers those after it, and the threat table no longer matches.
- The script writes neither the threat table nor attack trees: write them by hand with the identifiers of the diagram.

## Common mistakes

- Presenting a DFD without trust boundaries as a threat model.
- Writing "vulnerable" where the code only shows that no control was found.
- Turning a threat or a leaf into instructions for an attack.
- Publishing the open threats and their location in a document that anyone can read.

## Review checklist

- Does the title say "Threat model", the level and whether the system is the current or the proposed one?
- Is every trust boundary named, dashed in the rendered image and crossed only by named flows?
- Does every threat refer to the identifier of an element, and have a response, a status and evidence, or is it marked as unverified with the files read?
- Does every leaf of an attack tree carry a threat identifier and a status, or say that it was not analyzed?
- Are there no secrets, no attack procedures and, in a document that leaves the team, no open threats?
- Was each diagram rendered and checked for missing text and for dashed lines drawn solid?

## Sources

Checked against the original text on 2026-12-27. The Mermaid page describes version 13.0.0 on that date.

- [MS-1] Microsoft, Threat Modeling Tool, "Threats": https://learn.microsoft.com/en-us/azure/security/develop/threat-modeling-tool-threats
- [MS-2] Hernan, Lambert, Ostwald and Shostack, "Uncover Security Design Flaws Using The STRIDE Approach", *MSDN Magazine*, November 2006: https://learn.microsoft.com/en-us/archive/msdn-magazine/2006/november/uncover-security-design-flaws-using-the-stride-approach
- [MS-3] Microsoft Learn, "Trust boundary - The trust zone change element": https://learn.microsoft.com/en-us/training/modules/tm-create-a-threat-model-using-foundational-data-flow-diagram-elements/6-trust-boundary-the-trust-zone-change-element
- [SEC-1] OWASP, Threat Modeling Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html
- [SEC-2] OWASP, "Threat Modeling Process", marked as historical by OWASP: https://community.owasp.org/Threat_Modeling_Process
- [SCH-1] Bruce Schneier, "Attack Trees", *Dr. Dobb's Journal*, December 1999: https://www.schneier.com/academic/archives/1999/12/attack_trees.html
- [MER-1] Mermaid, flowcharts: https://mermaid.js.org/syntax/flowchart.html

None of these sources is a formal standard. The dashed boundary with both looks, the node in two subgraphs, `treeView-beta` and the two examples were rendered with Mermaid 12.4.1. The table of "Deriving the threats from the code" is a skill guideline.
