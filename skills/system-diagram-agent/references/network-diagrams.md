# Network diagrams

Use this reference to choose, build and review network diagrams: the logical or physical topology of the networks a system runs on. Sourced rules carry a marker such as [NIST-1]; the URLs are at the end. Those marked **Skill guideline** are the skill's own decisions, not part of a standard. No standard notation for network diagrams was found among the sources: the shapes used here are a skill guideline.

## Definition and purpose

A network topology models the communicating devices as nodes and the connections between them as links, and it can be depicted physically or logically [WIKI-1]. The physical topology is the placement of the components, such as the location of the devices and the cabling. The logical topology is the way data passes from one device to the next, without regard to how the devices are physically connected; the two are not necessarily the same [WIKI-1].

It answers these questions:

- Which networks, zones and subnets exist, and which address range does each one have?
- Where does traffic enter and leave, and through which gateway, router or firewall?
- Which traffic is allowed between two zones: who starts it, with which protocol and to which port?
- Which hosts can be reached from the internet?

It does not show which software runs on each host, the data inside the traffic or the order of the messages.

## Choosing the diagram

This whole section is a **skill guideline**.

| Need | Diagram |
|---|---|
| Zones, subnets, routes and allowed traffic | Logical network diagram |
| Devices, interfaces, cables, racks and sites | Physical network diagram |
| Which artifact runs on which node, in one environment | Deployment. See `deployment-diagrams.md` |
| Data that crosses a trust boundary, to analyze threats | DFD with trust boundaries. See `threat-model-diagrams.md` |
| Container instances on deployment nodes, in C4 | C4 deployment diagram. See `deployment-diagrams.md` |
| Kubernetes objects, infrastructure-as-code resources or a large estate of microservices | Infrastructure diagram. See `infrastructure-diagrams.md` |

Draw the logical diagram by default. A repository rarely holds evidence of devices and cabling; for a physical diagram, ask for the inventory.

## Elements

This whole table is a **skill guideline**; the terms it uses are defined below it.

| Element | Meaning | Mermaid `flowchart` [MER-1] |
|---|---|---|
| Network or zone | Virtual network, VLAN, DMZ, site: hosts under one routing and filtering policy | `subgraph id["Name 10.0.0.0/16"]` |
| Subnet | A range of IP addresses inside a network | Nested `subgraph`, with the range and the default route in the title |
| Host | One machine, or a group of equal machines | `id["API hosts"]` |
| Gateway, router, NAT device, load balancer, firewall | A device that forwards, translates or filters traffic | `id["NAT gateway"]`: the kind goes in the text |
| External network | The internet, a partner network, an office | `id(("Internet"))` |
| Allowed traffic (logical) | A connection that the rules permit | `-->` from the host, or from the subnet box when the rule covers the whole subnet, labeled with protocol and port |
| Link (physical) | A cable or a circuit | `---`, labeled with the medium or the speed |

- **Private addresses.** The blocks 10.0.0.0/8, 172.16.0.0/12 and 192.168.0.0/16 are reserved for private networks. Anyone may use them without coordination, so they are unique only inside the enterprise [RFC-1918 §3]. The same range can therefore name two different networks: always write the network next to the range.
- **Public and private subnet.** In a cloud network, a subnet is public when it has a direct route to an internet gateway. A private subnet has none, and its resources need a NAT device to reach the internet [AWS-1]. Each subnet is associated with a route table, which specifies the routes for the traffic that leaves it [AWS-1].
- **DMZ.** There is no single technical definition. It is usually an interface of a routing firewall; traffic between the DMZ and the protected side still goes through the firewall. Public-facing servers, such as web and mail servers, are commonly placed there [NIST-1 §3.1].
- **Filtering at two levels.** In a cloud network, a security group allows traffic for the resources it is associated with, and a network ACL allows or denies traffic for a whole subnet [AWS-1].

## Construction rules

**Sourced**

- A firewall policy states how to handle inbound and outbound traffic for specific addresses, protocols and applications, and everything not expressly permitted should be blocked: deny by default [NIST-1 §4]. Skill guideline: a rule therefore has a direction, a source, a destination, a protocol and a port.
- Do not present a NAT device as a protection: NAT does not provide the benefits of a firewall [NIST-1 §3.4].
- Private addresses should not pass through the network perimeter [NIST-1 §4.1]. Skill guideline: a private range drawn outside its own network needs the tunnel or peering that carries it; otherwise it is an error.
- In documentation, use the address blocks reserved for it: 192.0.2.0/24, 198.51.100.0/24 and 203.0.113.0/24 [RFC-5737 §3]. For IPv6 and for domain names, RFC 5737 points to 2001:DB8::/32 (RFC 3849) and to names such as `example.com` (RFC 2606) [RFC-5737 §1].

**Skill guideline**

- One environment and one kind, logical or physical, per diagram. The title states both. Physical links have no direction; do not mix them with allowed traffic.
- In a logical diagram, each arrow is traffic that a rule allows. Draw it from the host that opens the connection (or from the subnet box when the rule covers the whole subnet) to the one that listens, and label it with protocol and port, such as "TCP 443". Do not draw the replies.
- Following deny by default, an absent arrow means "not allowed". If you could not read all the rules, say in the legend that an absent arrow means "not found". Where nothing filters the traffic, as among the services of one Compose network [CMP-1], an arrow is a configured connection and an absent arrow forbids nothing: say so in the legend.
- Write the default route of each subnet in its title. Put the full route tables and rule lists in a table beside the diagram.
- A security group or a firewall rule set is not a box. Mermaid draws a node inside one subgraph only, so a group that spans subnets cannot be drawn as one; name it in the evidence table.
- Group equal hosts into one node. Draw one firewall or gateway for each place where traffic changes zone.

## Deriving the network from the code

This whole section is a **skill guideline**.

1. Choose the environment and find the files that define its network. If the repository does not separate environments, say which files you read.
2. List the networks and subnets with their ranges, and then the route of each subnet towards the outside.
3. Read every rule that allows traffic, and write each one as source, destination, protocol and port.
4. Place the hosts in their subnet, and note the file and the resource or key of each element. Follow variables and modules to their values; a range that comes from a variable without a value is unverified, and a network whose files give no range, as is usual in Compose, is written "range not declared".

For a Compose project, `scripts/generate_compose_diagram.py` draws one box for each set of networks that services join, marks the internal ones and writes the published ports. Its arrows are inferred: they do not show the traffic that is allowed, and they do not check that the two services share a network. See "Deriving the deployment from the code" in `deployment-diagrams.md`.

| What to look for | What it represents |
|---|---|
| Infrastructure as code: virtual network, subnet and address range resources | Networks, subnets and ranges |
| Route tables, gateways, NAT, peering and VPN resources | Routes, entry and exit points |
| Security groups, network ACLs, firewall rules: `ingress`, `egress`, source ranges | Allowed traffic |
| Compose `networks`, `ports` and `internal: true` | Networks, published ports and networks with no way out |
| Kubernetes `NetworkPolicy`, `Service` and `Ingress` | Allowed traffic and entry points |
| Reverse proxy and load balancer configuration; host firewall scripts such as `iptables` or `nftables` | Entry points, where they forward, and rules on one host |

Without a `networks` key, Compose still creates one default network and joins every service to it, so every service can reach every other [CMP-1]. A published port `HOST:CONTAINER` is reached from outside through the host port; services talk to each other on the container port [CMP-1].

The code declares a network; it does not prove the one that is running. Rules added by hand, defaults that the provider applies and anything defined in another repository are not visible: declare it as a limitation. The repository almost never shows the physical topology.

**Never copy** credentials, VPN keys, real public addresses, real host names, account or resource identifiers, or names that reveal a customer. Replace public addresses and names with the documentation ranges above, and identifiers with the role of the element. Private ranges show the internal layout: ask before including them in a document that leaves the organization.

## Evidence and uncertainty

- Accompany the diagram with a table: source, destination, protocol and port, evidence (`file:resource`) and status: verified, inferred or unverified. If the user asked only for the diagram, omit it and mention only what is inferred or unverified.
- Draw inferred traffic with a dashed line (`-.->`) and write "(inferred)" in the label.
- A rule open to any address, `0.0.0.0/0`, is drawn from "Internet". Report it; do not narrow it to what seems intended.

## Writing it in Mermaid

- Mermaid 12.4.1 has no network diagram type. Use `flowchart` with nested `subgraph` blocks, and put all texts in double quotes. The rules of "Writing it in Mermaid" in `flow-diagrams.md` also apply here.
- Add `look: classic` in the front matter, as in the example. With the default look of 12.4.1, a dashed arrow that another arrow crosses is drawn solid, and **it raises no error**.
- A node listed in two subgraphs is drawn only in the first one, and **it raises no error**.
- Do not use icons. Without a registered icon pack, `id@{ icon: "..." }` draws a question mark, and **it raises no error**; the icon pack must be registered first [MER-1]. Write the kind of device in the text.
- `architecture-beta` [MER-2] was discarded. It has five built-in icons, and edge labels work, but in 12.4.1 `-.->` is a syntax error, any other icon is drawn as a question mark, and one of the two layouts tried with nested groups came out as an almost empty canvas.

## Example

This network is fictitious: in a real project, each solid arrow needs evidence.

```mermaid
---
title: "Logical network: Store (production)"
config:
  look: classic
---
flowchart LR
    internet(("Internet"))
    office["Office network<br/>198.51.100.0/24"]
    subgraph vnet["Virtual network 10.0.0.0/16"]
        subgraph public["Public subnet 10.0.1.0/24<br/>default route: internet gateway"]
            lb["Load balancer"]
            nat["NAT gateway"]
        end
        subgraph app["Private subnet 10.0.2.0/24<br/>default route: NAT gateway"]
            api["API hosts"]
        end
        subgraph data["Private subnet 10.0.3.0/24<br/>no default route"]
            db["Database hosts"]
        end
    end
    internet -->|"TCP 443"| lb
    office -.->|"TCP 8443 (inferred)"| lb
    lb -->|"TCP 8080"| api
    api -->|"TCP 5432"| db
    app -->|"TCP 443"| nat
```

Legend: box with a title, network or subnet with its range; rectangle, host or device; circle, external network; arrow, allowed traffic from the host that opens the connection; arrow that starts at a subnet box, traffic from any host of that subnet; dashed arrow, inferred; no arrow, not allowed.

## Generating the diagram with the script

`scripts/generate_model_diagram.py` draws a logical network diagram from a JSON model that you write, as Mermaid (`.mmd`) and Markdown with a legend and a table of allowed traffic with its status and evidence. It needs no Graphviz. It checks the model and draws it; it does not read the code. It does not draw physical diagrams.

```json
{
  "type": "network",
  "title": "Logical network: Store (production)",
  "notes": ["No arrow: not allowed."],
  "elements": [
    {"id": "internet", "kind": "external", "name": "Internet"},
    {"id": "office", "kind": "host", "name": "Office network", "detail": "198.51.100.0/24"},
    {"id": "vnet", "kind": "zone", "name": "Virtual network 10.0.0.0/16"},
    {"id": "public", "kind": "zone", "parent": "vnet", "name": "Public subnet 10.0.1.0/24", "detail": "default route: internet gateway"},
    {"id": "lb", "kind": "host", "parent": "public", "name": "Load balancer"},
    {"id": "nat", "kind": "host", "parent": "public", "name": "NAT gateway"},
    {"id": "app", "kind": "zone", "parent": "vnet", "name": "Private subnet 10.0.2.0/24", "detail": "default route: NAT gateway"},
    {"id": "api", "kind": "host", "parent": "app", "name": "API hosts"},
    {"id": "data", "kind": "zone", "parent": "vnet", "name": "Private subnet 10.0.3.0/24", "detail": "no default route"},
    {"id": "db", "kind": "host", "parent": "data", "name": "Database hosts"}
  ],
  "relationships": [
    {"from": "internet", "to": "lb", "label": "TCP 443", "status": "verified", "evidence": "infra/security.tf:lb_https"},
    {"from": "office", "to": "lb", "label": "TCP 8443", "status": "inferred"},
    {"from": "lb", "to": "api", "label": "TCP 8080", "status": "verified", "evidence": "infra/security.tf:api_from_lb"},
    {"from": "api", "to": "db", "label": "TCP 5432", "status": "verified", "evidence": "infra/security.tf:db_from_api"},
    {"from": "app", "to": "nat", "label": "TCP 443", "status": "verified", "evidence": "infra/security.tf:app_egress"}
  ]
}
```

```bash
python "<skill>/scripts/generate_model_diagram.py" \
  --input ./network.json \
  --output ./network \
  --format md
```

The paths in the example are fictitious.

- `type` is `network`. `type`, `title` and `elements` are required; `notes` is a list of sentences written under the legend of the `.md` file. Say there what an absent arrow means: the script does not write it.
- Each element has `id`, `kind` and `name`, and may have `parent` and `detail`, a second line such as a range or a default route. `zone` is a box and holds zones and hosts; `host` is a rectangle, also for a gateway or a firewall; `external` is a circle. Elements have no status or evidence: the evidence belongs to the traffic.
- Each relationship has `from`, `to` and `label`. `status` accepts `verified`, `inferred` and `unverified`, which is the default. `verified` requires `evidence`. Any other status is drawn dashed and written in the label.
- An arrow can start or end at a zone.
- The script rejects, with exit code 2 and no output, an empty zone, an arrow between an element and a box that contains it, an arrow without a label, an unknown or repeated key and a `verified` arrow without evidence.
- More than 500 arrows or 50000 characters is exit code 1: split the model.
- **The script does not check whether the evidence is true**, or the ranges, protocols and ports. Review the model and look at the rendered diagram.
- For a Compose project, `generate_compose_diagram.py` reads the Compose file and draws its services, networks and published ports: see "Deriving the network from the code". Use `generate_model_diagram.py` when the network comes from other files, or when you must state the allowed traffic yourself.
- `--format` chooses `mmd` or `md`. `--output` is relative to the current directory and defaults to `model-diagram`. `--lang` chooses the language of the fixed texts; the texts of the model are drawn as written.

## Common mistakes

- Mixing cables and allowed traffic, or two environments, in one diagram.
- Drawing arrows without protocol and port, or in the direction of the reply.
- Writing a private range without its network, or copying real public addresses, host names or resource identifiers.
- Drawing software versions and artifacts: that is a deployment diagram (`deployment-diagrams.md`).

## Review checklist

- Does the title state the environment and whether the diagram is logical or physical?
- Does every network and subnet show its range, or "range not declared" when the files give none, and every subnet its way out?
- Does every arrow start at the host that opens the connection (or at the subnet box when the rule covers the whole subnet) and carry protocol and port?
- Does the legend say what an absent arrow means?
- Are all public addresses and names taken from the documentation ranges?
- Is every element backed by a file and a resource, or marked as inferred, and are the limits stated?
- Was the diagram rendered and checked for missing text and for dashed lines drawn solid?

## Sources

Checked against the original text on 2026-12-27.

- [RFC-1918] *Address Allocation for Private Internets*, BCP 5, February 1996: https://www.rfc-editor.org/rfc/rfc1918.txt
- [RFC-5737] *IPv4 Address Blocks Reserved for Documentation*, January 2010: https://www.rfc-editor.org/rfc/rfc5737.txt. RFC 3849 and RFC 2606, which it cites, were also read.
- [NIST-1] NIST Special Publication 800-41 Revision 1, *Guidelines on Firewalls and Firewall Policy*, September 2009: https://nvlpubs.nist.gov/nistpubs/Legacy/SP/nistspecialpublication800-41r1.pdf
- [AWS-1] Vendor guide, valid for one provider: Amazon VPC User Guide, "Subnets for your VPC": https://docs.aws.amazon.com/vpc/latest/userguide/configure-subnets.html
- [CMP-1] Docker Compose, networking: https://docs.docker.com/compose/how-tos/networking/
- [WIKI-1] Secondary source: https://en.wikipedia.org/wiki/Network_topology
- [MER-1] Mermaid, flowcharts: https://mermaid.js.org/syntax/flowchart.html
- [MER-2] Mermaid, architecture diagrams: https://mermaid.js.org/syntax/architecture.html

The dashed arrow drawn solid, `look: classic`, the node in two subgraphs, the icons, `architecture-beta` and the example were rendered with Mermaid 12.4.1. The table of "Deriving the network from the code" is a skill guideline and was not checked against the documentation of each tool, except Compose.
