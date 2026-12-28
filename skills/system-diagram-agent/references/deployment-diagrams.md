# Deployment diagrams

Use this reference to choose, build and review deployment diagrams: UML deployment and its common use for cloud systems. Sourced rules carry a marker such as [UML-1]; the URLs are at the end. Those marked **Skill guideline** are the skill's own decisions, not part of a standard.

## Definition and purpose

The UML Deployments package defines the execution architecture of a system and the assignment of software artifacts to system elements [UML-1 §19.1]. A deployment diagram shows artifacts deployed on nodes. Nodes typically represent hardware devices or software execution environments; they can be nested and connected by communication paths [UML-1 §19.4.1]. C4 bases its deployment diagram on the UML one and draws it for a single deployment environment [C4-1].

It answers these questions:

- What is deployed, and on which node does each artifact run?
- Which execution environment does each artifact need?
- Which nodes communicate, and over which protocol?
- What does one environment, such as production, look like?

It does not show the internal structure of the software, the order of the messages (see `sequence-diagrams.md`), or the subnets, routes and firewall rules.

## Choosing the diagram

This whole section is a **skill guideline**.

| Need | Diagram |
|---|---|
| Which artifact runs on which node, in one environment | Deployment diagram |
| Zones, subnets, routes and allowed traffic, or devices and cables | Network diagram. See `network-diagrams.md` |
| Replaceable units of the software and their interfaces | UML component. See `component-diagrams.md` |
| Applications and data stores, without the infrastructure | C4 containers. See `c4-diagrams.md` |
| Container instances on deployment nodes, in C4 | This reference: the C4 rules are marked [C4-1] |
| Kubernetes objects, infrastructure-as-code resources or a large estate of microservices | Infrastructure diagram. See `infrastructure-diagrams.md` |

## Elements

| Element | Meaning | UML notation | Mermaid `flowchart` [MER-1] |
|---|---|---|---|
| Node | Computational resource on which artifacts may be deployed for execution [UML-1 §19.4.3] | Perspective view of a cube with its name [UML-1 §19.2.4, §19.4.4] | `subgraph id["Name"]` |
| Device | Physical computational resource with processing capability [UML-1 §19.4.3] | Node with the keyword «device» [UML-1 §19.4.4] | `subgraph id["«device» Name"]` |
| Execution environment | Standard software system that application components require at execution time [UML-1 §19.4.3] | Node with the keyword «executionEnvironment» [UML-1 §19.4.4] | `subgraph id["«executionEnvironment» Name"]` |
| Artifact | Concrete element in the physical world [UML-1 §19.3.3], such as model files, source files, scripts, executable files or database tables [UML-1 §19.3.1] | Class rectangle with the keyword «artifact» [UML-1 §19.3.4] | `id["«artifact»<br/>name"]` |
| Deployment | Allocation of an artifact to a deployment target [UML-1 §19.5.4.1] | The artifact drawn inside the node, where no label is required; or a dashed arrow with «deploy» from the artifact to the node [UML-1 §19.2.4] | The artifact inside the `subgraph` |
| Communication path | Association between two deployment targets, through which they exchange signals and messages [UML-1 §19.5.2.1] | The same line as an association [UML-1 §19.4.4] | `-->` between two subgraphs, with a label |

- **Nesting.** The internal structure of a node can only consist of other nodes. An execution environment is typically assigned to a device or to a higher-level node, and execution environments can be nested: a database inside an operating system [UML-1 §19.4.3].
- **Keywords.** «device», «executionEnvironment», «artifact», «deploy» and «manifest» are UML notation [UML-1 §19.2.4, §19.3.4, §19.4.4]. Others, such as «OS», «database system» or «J2EE container», are examples that a profile might define [UML-1 §19.4.3]: explain them in the legend.
- **Type and instance level.** At the type level, a deployment connects kinds of targets and kinds of artifacts, such as "application server". At the instance level it connects particular ones, such as "app-server1" [UML-1 §19.2.3]. The instance level can show how development, staging and production differ [FAK-1].

## Construction rules

**Sourced**

- Both ends of a communication path are deployment targets [UML-1 §19.5.2.4]: connect nodes, not artifacts.
- Between devices, a communication path typically represents a physical connection; between execution environments, a protocol [FAK-2].
- A diagram covers one deployment environment, such as production, staging or development [C4-1].
- Infrastructure nodes such as DNS services, load balancers and firewalls may be included, and icons of a cloud provider only if the legend explains them [C4-1].
- A deployment diagram can show a network architecture with few artifacts or none [FAK-1]. When the question is about subnets and rules, use `network-diagrams.md`.

**Skill guideline**

- The title states the system and the environment.
- Draw each path as an arrow from the node that opens the connection, labeled with protocol and port. UML draws a plain line; say in the legend what the arrow means.
- A managed cloud service whose machine you cannot see is an execution environment with no device around it.
- UML has no element for a region, an account, a cluster or a namespace. Draw it as a node without a keyword and name its kind in the title of the box.
- Write the number of copies in the name of the node, such as "(x2)" or "(2 to 6)". Draw two copies only when they differ.
- Name an artifact after what is delivered: an image, an archive, a bundle, a schema. A source folder is not an artifact. Write the version only at the instance level.
- Leave out deployment specifications and manifestations. If the user asks which component an artifact implements, UML draws a dashed arrow with «manifest» [UML-1 §19.3.4].

## Deriving the deployment from the code

This whole section is a **skill guideline**.

1. Choose the environment and find its files: a Compose file or an overlay for it, a variables file, the pipeline job that deploys to it. If the repository does not separate environments, say which files you read.
2. List the artifacts: what the build produces and the pipeline publishes.
3. Find the node of each artifact, from the inside out: runtime, machine or managed service, region.
4. Find the paths in the configuration of that environment: which address each artifact is given for the others. Note the file and the key of each node, artifact and path.

For a Compose project, `scripts/generate_compose_diagram.py` draws the services, their images, published ports, replicas and networks, and lists `depends_on` and profiles:

```bash
docker compose -f compose.yaml config --format json --no-interpolate --no-env-resolution > compose.json
python "<skill>/scripts/generate_compose_diagram.py" \
  --input ./compose.json \
  --output ./compose \
  --format md
```

It does not draw the machine or region, which Compose does not declare. Its arrows are inferred from a service name used as a host in the environment of another service, also as the default of a variable, as in `${DB_HOST:-db}`. They are incomplete, and each one needs confirmation:

- An arrow does not check that the two services share a network.
- A service called by a network alias, its `container_name` or its `hostname` is not detected.
- Variables whose name has a word such as `PASSWORD`, `SECRET`, `TOKEN`, `KEY` or `USER` are ignored, and no value is written.

A published port is written with the address of the host it is bound to, such as `127.0.0.1`; a public address is replaced by "a public address". A variable in a port is written as `${NAME}`, without its default.

The flags keep the values of `.env` and `env_file` out of `compose.json`, but not the secrets written in the Compose files: delete the file after use.

| What to look for | What it represents |
|---|---|
| `Dockerfile`: `FROM`, `ENTRYPOINT`, `CMD` | Execution environment inside the image, and the process of the artifact |
| `Dockerfile`: `EXPOSE` | Port the image intends to use. It does not publish the port [DOC-1]: it is not proof of a path |
| Compose `image`, `build` | Artifacts, on a container engine |
| Compose `ports` | Port published on the host. Services talk to each other on the container port [CMP-1] |
| Compose `depends_on` | Start order. Look for the connection in the configuration |
| `replicas` in Compose or in a Kubernetes manifest | Number of copies |
| Kubernetes workloads, Helm values | Artifact (image) and node (cluster, namespace) |
| Infrastructure as code: instances, managed databases, queues, regions | Devices, execution environments and their grouping |
| Pipeline jobs that build, publish and deploy | Which artifact goes to which environment |
| Environment configuration, such as a `DATABASE_URL` variable | Communication path: cite the name of the variable, never its value |

The files declare a deployment; they do not prove what is running. Values may come from variables, from another repository or from changes made by hand. Write "declared in" and the file, and ask for the running state when the diagram must describe it.

**Never copy** credentials, tokens, connection strings, real public addresses, real host names, registry hosts, account identifiers or names that reveal a customer. Name each element by its role. For addresses, follow "Construction rules" in `network-diagrams.md`.

## Evidence and uncertainty

- Accompany the diagram with a table: element or path, evidence (`file:key`) and status: verified, inferred or unverified. If the user asked only for the diagram, omit it and mention only what is inferred or unverified.
- Draw inferred paths with a dashed line (`-.->`) and write "(inferred)" in the label.
- A configured path that is optional or conditional, or that leads to a node this installation does not set up, is not inferred: keep the solid line and state the condition in the text of the label or the node.
- Do not invent a node to give an artifact a place. State outside the diagram that its target is unknown.

## Writing it in Mermaid

- Mermaid 12.4.1 has no UML deployment type. Use `flowchart` with nested `subgraph` blocks, and put all texts in double quotes. The rules of "Writing it in Mermaid" in `flow-diagrams.md` also apply here.
- A node with nothing drawn inside is written as a plain node, `id["«device» Name"]`. An empty `subgraph` is drawn as loose text without a box, and **it raises no error**.
- Add `look: classic` in the front matter, as in the example. With the default look of 12.4.1, a dashed arrow that another arrow crosses is drawn solid, and **it raises no error**.
- An arrow can start and end at a subgraph: write its identifier. An arrow from an artifact to the subgraph that contains it points to empty space, and **it raises no error**: nesting already means «deploy».
- Write `<br/>` after «artifact» and keep the name short: a long text is broken at a space or at a hyphen.
- A node listed in two subgraphs is drawn only in the first one, and **it raises no error**. An artifact deployed on two nodes needs two identifiers.
- Discarded, all tried with 12.4.1. `C4Deployment` [MER-2] has only C4 elements, so an artifact is labeled "Container", and it puts the labels on top of lines and borders. In `architecture-beta`, `-.->` is a syntax error and any icon other than the five built-in ones is drawn as a question mark. In `block-beta`, the titles of nested blocks are not drawn, and **it raises no error**.

## Example

This system is fictitious: in a real project, each node, artifact and solid arrow needs evidence.

```mermaid
---
title: "Deployment: Store (production)"
config:
  look: classic
---
flowchart LR
    subgraph client["«device» Buyer's computer"]
        subgraph browser["«executionEnvironment» Web browser"]
            spa["«artifact»<br/>store-web.js"]
        end
    end
    subgraph region["Cloud region"]
        subgraph host["«device» Application host (x2)"]
            subgraph engine["«executionEnvironment» Docker Engine"]
                api["«artifact»<br/>store-api image"]
            end
        end
        subgraph pg["«executionEnvironment» Managed PostgreSQL 16"]
            schema["«artifact»<br/>orders schema"]
        end
    end
    browser -->|"HTTPS, 443"| host
    engine -->|"PostgreSQL, 5432"| pg
    engine -.->|"HTTPS, 443 (inferred)"| gateway["Payment gateway<br/>(external)"]
```

Legend: box with a title, node; «device», machine; «executionEnvironment», software that runs the artifacts; box without a keyword, grouping; rectangle with «artifact», deployed artifact; rectangle without a keyword, node whose content is not shown; arrow, communication path from the node that opens the connection; dashed arrow, inferred path.

## Generating the diagram with the script

`scripts/generate_model_diagram.py` draws the deployment diagram from a JSON model that you write, as Mermaid (`.mmd`) and Markdown with a legend, a table of elements and a table of paths, each with its status and evidence. It needs no Graphviz. It checks the model and draws it; it does not read the code.

```json
{
  "type": "deployment",
  "title": "Deployment: Store (production)",
  "elements": [
    {"id": "client", "kind": "device", "name": "Buyer's computer", "status": "verified", "evidence": "web/README.md:requirements"},
    {"id": "browser", "kind": "execution_environment", "parent": "client", "name": "Web browser", "status": "verified", "evidence": "web/README.md:requirements"},
    {"id": "spa", "kind": "artifact", "parent": "browser", "name": "store-web.js", "status": "verified", "evidence": "web/package.json:scripts.build"},
    {"id": "region", "kind": "node", "name": "Cloud region", "status": "verified", "evidence": "infra/main.tf:region"},
    {"id": "host", "kind": "device", "parent": "region", "name": "Application host (x2)", "status": "verified", "evidence": "infra/main.tf:app_host"},
    {"id": "engine", "kind": "execution_environment", "parent": "host", "name": "Docker Engine", "status": "verified", "evidence": "infra/cloud-init.yml:packages"},
    {"id": "api", "kind": "artifact", "parent": "engine", "name": "store-api image", "status": "verified", "evidence": "compose.prod.yml:services.api.image"},
    {"id": "pg", "kind": "execution_environment", "parent": "region", "name": "Managed PostgreSQL 16", "status": "verified", "evidence": "infra/main.tf:orders_db"},
    {"id": "schema", "kind": "artifact", "parent": "pg", "name": "orders schema", "status": "verified", "evidence": "db/migrations"},
    {"id": "gateway", "kind": "node", "name": "Payment gateway", "detail": "(external)", "status": "verified", "evidence": "compose.prod.yml:services.api.environment.PAYMENT_URL"}
  ],
  "relationships": [
    {"from": "browser", "to": "host", "label": "HTTPS, 443", "status": "verified", "evidence": "infra/main.tf:https_listener"},
    {"from": "engine", "to": "pg", "label": "PostgreSQL, 5432", "status": "verified", "evidence": "compose.prod.yml:services.api.environment.DATABASE_URL"},
    {"from": "engine", "to": "gateway", "label": "HTTPS, 443", "status": "inferred"}
  ]
}
```

```bash
python "<skill>/scripts/generate_model_diagram.py" \
  --input ./deployment.json \
  --output ./deployment \
  --format md
```

The paths in the example are fictitious.

- `type` is `deployment`. `type`, `title` and `elements` are required; `notes` is a list of sentences written under the legend of the `.md` file.
- Each element has `id`, `kind` (`node`, `device`, `execution_environment` or `artifact`) and `name`, and may have `parent`, `detail` (a second line), `status` and `evidence`. The script writes the keywords. A node with nothing inside is drawn as a plain node.
- A `node`, a `device` and an `execution_environment` can each contain `node`, `device`, `execution_environment` and `artifact` elements. An `artifact` contains nothing.
- Elements and relationships take `status`: `verified`, `inferred` or `unverified`, which is the default. `verified` requires `evidence`. Any other status is written in the text, and a relationship is also drawn dashed.
- Each relationship has `from`, `to` and `label`, and can start or end at a box.
- The script rejects, with exit code 2 and no output, an artifact outside a node, a path that starts or ends at an artifact, an element where its `kind` is not allowed, an arrow between an element and a box that contains it, a path without a label, an unknown or repeated key and a `verified` item without evidence.
- More than 500 paths or 50000 characters is exit code 1: split the model.
- **The script does not check whether the evidence is true**, or whether the names, protocols and ports are right. Review the model and look at the rendered diagram.
- For a Compose project, `generate_compose_diagram.py` reads the Compose file and draws its services: see "Deriving the deployment from the code". Use `generate_model_diagram.py` for the machines, regions and artifacts that Compose does not declare.
- `--format` chooses `mmd` or `md`. `--output` is relative to the current directory and defaults to `model-diagram`. `--lang` chooses the language of the fixed texts; the texts of the model are drawn as written.

## Common mistakes

- Mixing two environments, or not naming the environment.
- Connecting artifacts with each other instead of their nodes.
- Drawing components, classes or source folders as artifacts, or an artifact outside any node.
- Drawing subnets, routes and firewall rules: that is a network diagram (`network-diagrams.md`).
- Copying host names, addresses or connection strings from the configuration.
- Presenting what the files declare as what is running.

## Review checklist

- Does the title state the system and the environment?
- Is every artifact inside a node, and every keyword either UML or explained in the legend?
- Does every path join two nodes and carry protocol and port?
- Are the copies written in the name of the node?
- Is every element backed by a file and a key, or marked as inferred?
- Are there no secrets, real addresses or real host names?
- Was the diagram rendered and checked for missing text and for dashed lines drawn solid?

## Sources

Checked against the original text on 2026-12-27. The uml-diagrams.org site failed the certificate check, so its archived copies were read.

- [UML-1] OMG, *Unified Modeling Language*, version 2.5.1, formal/2017-12-05: https://www.omg.org/spec/UML/2.5.1/PDF. The site rejected the automated download; the copy of 2026-10-20 at https://web.archive.org/web/20261020011506/https://www.omg.org/spec/UML/2.5.1/PDF was read.
- [FAK-1] Secondary source: Kirill Fakhroutdinov, https://www.uml-diagrams.org/deployment-diagrams-overview.html. Read in the copy of 2025-01-20 at web.archive.org. It describes UML up to 2.5.
- [FAK-2] Secondary source, same author: https://www.uml-diagrams.org/deployment-diagrams.html. Read in the copy of 2025-01-20 at web.archive.org.
- [C4-1] C4 model, deployment diagram: https://c4model.com/diagrams/deployment
- [DOC-1] Dockerfile reference, `EXPOSE`: https://docs.docker.com/reference/dockerfile/
- [CMP-1] Docker Compose, networking: https://docs.docker.com/compose/how-tos/networking/
- [MER-1] Mermaid, flowcharts: https://mermaid.js.org/syntax/flowchart.html
- [MER-2] Mermaid, C4 diagrams: https://mermaid.js.org/syntax/c4.html

The dashed arrow drawn solid, `look: classic`, the arrows to subgraphs, the node in two subgraphs, the empty subgraph, the three discarded types and the example were rendered with Mermaid 12.4.1. The table of "Deriving the deployment from the code" is a skill guideline and was not checked against the documentation of each tool, except `EXPOSE` and the Compose ports.
