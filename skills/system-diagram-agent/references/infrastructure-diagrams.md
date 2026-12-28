# Infrastructure diagrams

Use this reference to choose, build and review diagrams of the objects that a platform manages for a system: Kubernetes objects, infrastructure-as-code resources and service maps of large estates of microservices. Sourced rules carry a marker such as [K8S-1]; the URLs are at the end. Those marked **Skill guideline** are the skill's own decisions, not part of a standard. No standard notation for these diagrams was found among the sources: the shapes used here are a skill guideline.

## Definition and purpose

An infrastructure diagram shows the objects that the files of a platform declare and the references that join them (skill guideline). In Kubernetes, a Deployment describes a desired state, and a controller changes the actual state to the desired one [K8S-4]. In Terraform, the configuration declares resource instances, and the state stores the bindings between them and the objects in the remote system [TF-2].

It answers these questions:

- Which objects are declared, and in which namespace or module?
- Through which objects does a request reach a workload?
- Does every reference between two objects resolve?
- In a large estate, which groups of services depend on which?

It does not show the subnets and routes, the software inside each workload or the order of the messages.

## Choosing the diagram

| Need | Diagram |
|---|---|
| Kubernetes objects and the path of a request to a workload | Kubernetes object diagram |
| Infrastructure-as-code resources and their dependencies | Resource dependency diagram |
| Groups of services and the calls between them, in a large estate | Service map |
| Which artifact runs on which node, in one environment | Deployment diagram. See `deployment-diagrams.md` |
| Zones, subnets and allowed traffic, including the rules of a `NetworkPolicy` | Network diagram. See `network-diagrams.md` |
| Applications and data stores, without the infrastructure | C4 containers. See `c4-diagrams.md` |
| Dependencies between Java or Kotlin modules | Module map. See `code-graph.md` |

If the repository has no infrastructure as code and no Kubernetes manifests, do not draw this diagram: draw a deployment diagram (`deployment-diagrams.md`) or C4 containers (`c4-diagrams.md`) (skill guideline).

## Elements

The meanings are sourced; the Mermaid column is a **skill guideline**.

| Element | Meaning | Mermaid `flowchart` [MER-1] |
|---|---|---|
| Namespace | Isolates groups of resources within one cluster. Names are unique inside it. It holds namespaced objects only; nodes and persistent volumes are cluster-wide [K8S-5] | `subgraph id["Namespace: name"]` |
| Deployment | Declares the Pods and ReplicaSets to keep running. Its `.spec.selector` must match the labels of its Pod template [K8S-4] | `id["Deployment<br/>name (x3)"]` |
| Service | Exposes an application that runs as one or more Pods. A selector usually determines which Pods it targets [K8S-1] | `id["Service<br/>name"]`, and an arrow to the workload labeled with the selector |
| Ingress | Exposes HTTP and HTTPS routes from outside the cluster to Services [K8S-2] | `id["Ingress<br/>name"]`, and an arrow to each backend Service |
| Gateway and HTTPRoute | A Gateway is an instance of traffic handling infrastructure. An HTTPRoute maps the traffic of a Gateway listener to backends, often a Service [K8S-3] | One node each: Gateway, then HTTPRoute, then Service |
| Terraform resource or data block | A node of the dependency graph that `terraform graph` prints [TF-1] | `id["type.name"]`; a module is a `subgraph` |

## Construction rules

**Sourced**

- A Service finds its Pods through a label selector [K8S-1], not by name. All the requirements of a selector must be satisfied [K8S-6].
- A Service without a selector gets no EndpointSlice automatically: somebody maps it by hand to an address [K8S-1]. Its target is not in the manifests of the workloads.
- An Ingress has no effect without an Ingress controller [K8S-2]. The Kubernetes project recommends Gateway instead of Ingress, whose API is frozen [K8S-2].
- By default, a Gateway only accepts routes from its own namespace; other namespaces need `allowedRoutes` [K8S-3].
- By default, a Pod is not isolated: all inbound and outbound connections are allowed. A `NetworkPolicy` restricts them only if the network plugin of the cluster enforces it [K8S-7]. In this diagram an absent arrow never means "not allowed".
- Split a diagram that is too large into several, each with one focus and all at the same level of abstraction. One option is a diagram per service with its nearest inbound and outbound dependencies [C4-1].
- A service graph built from traces pairs the client span and the server span of each request [OTEL-1]. It therefore shows the calls that were traced in a period, not every call that the code can make.

**Skill guideline**

- One environment and one origin per diagram: declared in the files, printed by a tool, or observed in traces. The title states both.
- Draw each arrow in the direction of the traffic. Its label names the field that joins the two objects (`parentRefs`, `backendRefs`, `selector`) or the protocol and the port. In a resource dependency diagram there is no traffic: draw each arrow from the resource that refers to the one it refers to, label it with the argument or `depends_on`, and say so in the legend.
- Draw the workload (Deployment, StatefulSet, DaemonSet, Job), not its Pods or ReplicaSets, and write the copies in its name.
- Leave out ConfigMaps, Secrets, service accounts and roles unless they are the question. Never show the content of a Secret.
- Keep a diagram to about twenty nodes. Above that, group, filter or split it as in "Large estates".

## Deriving the diagram from the code

This whole section is a **skill guideline**.

1. Choose the environment and find what declares it: plain manifests, a kustomize overlay, a Helm chart with its values file, or a Terraform root module with its variables file.
2. Resolve the templates. If the user already has the tool, ask for its output: `kubectl kustomize <directory>` prints the result of an overlay [K8S-8], `helm template` renders a chart locally [HELM-1] and `terraform graph` prints the dependencies in DOT [TF-1]. Do not install them. Without them, read the templates and the values by hand, and mark as unverified whatever depends on a value you could not resolve.
3. Resolve every reference with the table below. Note the file and the key of each object and each reference.
4. Report every reference that resolves to nothing, such as a selector that matches no Pod template. Do not draw an arrow for it.

For a Compose project, `scripts/generate_compose_diagram.py` draws a first map of the services. See "Deriving the deployment from the code" in `deployment-diagrams.md`. It reads neither Kubernetes manifests nor Terraform.

| What to look for | What it represents |
|---|---|
| `spec.selector` of a Service against `spec.template.metadata.labels` of each workload | Arrow from the Service to the workload. Compare every key and value |
| `parentRefs` and `backendRefs` of an HTTPRoute; `rules` and `backend.service` of an Ingress | Path from the entry point to the Service |
| `replicas`, autoscaler objects | Copies of a workload |
| A Service name in an environment variable or a ConfigMap of a workload | Call from that workload to the Service: inferred until the code confirms it |
| `resources` and `patches` of a `kustomization.yaml`; values files and conditions in Helm templates | What one environment includes or changes |
| `resource`, `data` and `module` blocks, references between them, `depends_on` | Terraform resources and dependencies |
| `NetworkPolicy` objects | Allowed traffic. See `network-diagrams.md` |

**Declared is not deployed.** The manifests state a desired state [K8S-4]; `helm template` fakes the values it would look up in the cluster and skips the server-side validation [HELM-1]. In Terraform, the configuration is what is declared, a plan is a preview of the changes [TF-3] and the state records the remote objects that Terraform manages [TF-2]. Changes made by hand and objects created by other repositories are in none of them. Write "declared in" and the file, and ask for the running state when the diagram must describe it.

**Never copy** the values of Secrets, credentials, account or project identifiers, cluster addresses, real host names or registry hosts. Do not open a Terraform state file or a saved plan to draw the diagram: both can hold secrets [TF-2][TF-3], a saved plan in cleartext [TF-3]. See also "Deriving the deployment from the code" in `deployment-diagrams.md`.

## Evidence and uncertainty

- Accompany the diagram with a table: object or reference, evidence (`file:key`) and status: verified, inferred or unverified. If the user asked only for the diagram, omit it and mention only what is inferred or unverified.
- Draw inferred traffic with a dashed line (`-.->`) and write "(inferred)" in the label.

## Large estates

- Mermaid 12.4.1 does not draw more than 500 edges. It stops with `Edge limit exceeded. 500 edges found, but the limit is 500.` Each pair that `A & B --> C & D` expands to counts as one edge.
- The limit is `maxEdges`. It is a secure key, set only when the renderer is initialized [MER-2]: in the front matter of a diagram it is ignored, and the error stays. A configuration file passed to the Mermaid CLI with `-c` raises it, but the viewer of the reader keeps its own limit. Do not rely on it. [MER-2] now documents a default of 5000, which is not the limit of 12.4.1.
- A diagram stops being readable long before 500 edges. Reduce it (skill guideline):
  - **Group:** one node per namespace, team or domain, with the number of services in its name, and one arrow per pair of groups.
  - **Filter:** one namespace, one kind of reference, or without the platform services that everything calls. Say what was left out.
  - **Split:** one diagram per service with its direct neighbors [C4-1], plus the grouped map as the overview.
- Do not draw a large estate by hand. Ask for a list that a tool already produces: the manifests, the service graph of the tracing system [OTEL-1] or, for Java and Kotlin, the module map of `code-graph.md`. State the origin and the period in the title.

## Writing it in Mermaid

- Mermaid has no Kubernetes or infrastructure type. Use `flowchart` with nested `subgraph` blocks, and put all texts in double quotes. The rules of "Writing it in Mermaid" in `network-diagrams.md` also apply here: `look: classic`, no icons, and no node in two subgraphs.
- Prefer `flowchart LR` for a chain of objects inside namespaces. With `TB`, the arrows of the example ran through the titles of the subgraphs.

## Example

This system is fictitious: in a real project, each object and each solid arrow needs evidence.

```mermaid
---
title: "Kubernetes objects: Store (declared in overlays/production)"
config:
  look: classic
---
flowchart LR
    internet(("Internet"))
    subgraph cluster["Cluster"]
        subgraph shop["Namespace: shop"]
            gw["Gateway<br/>public"]
            route["HTTPRoute<br/>store"]
            websvc["Service<br/>web"]
            web["Deployment<br/>web (x3)"]
            apisvc["Service<br/>api"]
            api["Deployment<br/>api (x2)"]
        end
        subgraph data["Namespace: data"]
            dbsvc["Service<br/>orders-db"]
            db["StatefulSet<br/>orders-db (x1)"]
        end
    end
    internet -->|"HTTPS 443"| gw
    gw -->|"parentRefs"| route
    route -->|"backendRefs, port 80"| websvc
    websvc -->|"selector app=web"| web
    web -->|"HTTP 8080"| apisvc
    apisvc -->|"selector app=api"| api
    api -.->|"TCP 5432 (inferred)"| dbsvc
    dbsvc -->|"selector app=orders-db"| db
```

Legend: box with a title, cluster or namespace; rectangle, object with its kind and name; circle, external network; arrow, direction of the traffic, labeled with the field that joins the two objects or with protocol and port; dashed arrow, inferred.

## Generating the diagram with the script

`scripts/generate_model_diagram.py` draws the infrastructure diagram from a JSON model that you write, as Mermaid (`.mmd`) and Markdown with a legend, a table of objects and a table of references, each with its status and evidence. It needs no Graphviz. It checks the model and draws it; it does not read the manifests.

```json
{
  "type": "infrastructure",
  "title": "Kubernetes objects: Store (declared in overlays/production)",
  "elements": [
    {"id": "internet", "kind": "external", "name": "Internet", "status": "verified", "evidence": "k8s/gateway.yaml:spec.listeners"},
    {"id": "cluster", "kind": "group", "name": "Cluster", "status": "verified", "evidence": "overlays/production/kustomization.yaml"},
    {"id": "shop", "kind": "group", "parent": "cluster", "name": "Namespace: shop", "status": "verified", "evidence": "k8s/namespaces.yaml:shop"},
    {"id": "gw", "kind": "object", "parent": "shop", "object_type": "Gateway", "name": "public", "status": "verified", "evidence": "k8s/gateway.yaml:metadata.name"},
    {"id": "route", "kind": "object", "parent": "shop", "object_type": "HTTPRoute", "name": "store", "status": "verified", "evidence": "k8s/route.yaml:metadata.name"},
    {"id": "websvc", "kind": "object", "parent": "shop", "object_type": "Service", "name": "web", "status": "verified", "evidence": "k8s/web.yaml:Service"},
    {"id": "web", "kind": "object", "parent": "shop", "object_type": "Deployment", "name": "web (x3)", "status": "verified", "evidence": "k8s/web.yaml:spec.replicas"},
    {"id": "apisvc", "kind": "object", "parent": "shop", "object_type": "Service", "name": "api", "status": "verified", "evidence": "k8s/api.yaml:Service"},
    {"id": "api", "kind": "object", "parent": "shop", "object_type": "Deployment", "name": "api (x2)", "status": "verified", "evidence": "k8s/api.yaml:spec.replicas"},
    {"id": "data", "kind": "group", "parent": "cluster", "name": "Namespace: data", "status": "verified", "evidence": "k8s/namespaces.yaml:data"},
    {"id": "dbsvc", "kind": "object", "parent": "data", "object_type": "Service", "name": "orders-db", "status": "verified", "evidence": "k8s/db.yaml:Service"},
    {"id": "db", "kind": "object", "parent": "data", "object_type": "StatefulSet", "name": "orders-db (x1)", "status": "verified", "evidence": "k8s/db.yaml:spec.replicas"}
  ],
  "relationships": [
    {"from": "internet", "to": "gw", "label": "HTTPS 443", "status": "verified", "evidence": "k8s/gateway.yaml:spec.listeners"},
    {"from": "gw", "to": "route", "label": "parentRefs", "status": "verified", "evidence": "k8s/route.yaml:spec.parentRefs"},
    {"from": "route", "to": "websvc", "label": "backendRefs, port 80", "status": "verified", "evidence": "k8s/route.yaml:spec.rules"},
    {"from": "websvc", "to": "web", "label": "selector app=web", "status": "verified", "evidence": "k8s/web.yaml:spec.selector"},
    {"from": "web", "to": "apisvc", "label": "HTTP 8080", "status": "verified", "evidence": "k8s/web.yaml:API_URL"},
    {"from": "apisvc", "to": "api", "label": "selector app=api", "status": "verified", "evidence": "k8s/api.yaml:spec.selector"},
    {"from": "api", "to": "dbsvc", "label": "TCP 5432", "status": "inferred"},
    {"from": "dbsvc", "to": "db", "label": "selector app=orders-db", "status": "verified", "evidence": "k8s/db.yaml:spec.selector"}
  ]
}
```

```bash
python "<skill>/scripts/generate_model_diagram.py" \
  --input ./infrastructure.json \
  --output ./infrastructure \
  --format md
```

The paths in the example are fictitious.

- `type` is `infrastructure`. `type`, `title` and `elements` are required; `notes` is a list of sentences written under the legend of the `.md` file.
- Each element has `id`, `kind` and `name`, and may have `parent`, `detail` (a second line), `status` and `evidence`. `group` is a box, such as a cluster, a namespace or a Terraform module, and holds groups and objects. `object` is a rectangle and may have `object_type`, such as `Deployment`. `external` is a circle.
- Elements and relationships take `status`: `verified`, `inferred` or `unverified`, which is the default. `verified` requires `evidence`. Any other status is written in the text, and a relationship is also drawn dashed.
- Each relationship has `from`, `to` and `label`, and joins objects and external networks. An arrow cannot start or end at a group with something inside: connect one of its objects. To draw a dependency between modules, use a folded module: an `object` with `object_type: "module"`.
- The script rejects, with exit code 2 and no output, an empty group, an arrow at a group, an arrow without a label, an unknown or repeated key and a `verified` item without evidence.
- It warns on stderr, and still draws, about more than twenty nodes; groups are not counted.
- More than 500 arrows or 50000 characters is exit code 1: group, filter or split as in "Large estates".
- **The script does not check whether the evidence is true**, or whether a selector matches. Review the model and look at the rendered diagram.
- For a Compose project, `generate_compose_diagram.py` draws a first map from the Compose file: see "Deriving the diagram from the code". Use `generate_model_diagram.py` for Kubernetes and Terraform.
- `--format` chooses `mmd` or `md`. `--output` is relative to the current directory and defaults to `model-diagram`. `--lang` chooses the language of the fixed texts; the texts of the model are drawn as written.

## Common mistakes

- Joining a Service and a workload because their names match, without comparing the selector and the labels.
- Presenting what the files declare as what is running, or not saying which of the two the diagram shows.
- Reading an absent arrow as blocked traffic.
- Drawing every object of the cluster in one diagram, or raising the edge limit instead of grouping.
- Copying Secret values, account identifiers or host names, or opening the Terraform state to draw.

## Review checklist

- Does the title state the system, the environment and the origin: declared, printed by a tool or observed?
- Does every arrow follow the traffic, or the reference between resources, and name the field, or the protocol and port, that proves it?
- Was every selector compared with the labels of the Pod template, and every unresolved reference reported?
- Is every object backed by a file and a key, or marked as inferred?
- Does a grouped or filtered diagram say what each node contains and what was left out?
- Are there no secrets, identifiers or real host names?
- Was the diagram rendered and checked for missing text, for lines over titles and for dashed lines drawn solid?

## Sources

Checked against the original text on 2026-12-27. The pages have no fixed version: they are the current documentation on that date.

- [K8S-1] Kubernetes, Service: https://kubernetes.io/docs/concepts/services-networking/service/
- [K8S-2] Kubernetes, Ingress: https://kubernetes.io/docs/concepts/services-networking/ingress/
- [K8S-3] Kubernetes, Gateway API: https://kubernetes.io/docs/concepts/services-networking/gateway/
- [K8S-4] Kubernetes, Deployments: https://kubernetes.io/docs/concepts/workloads/controllers/deployment/
- [K8S-5] Kubernetes, Namespaces: https://kubernetes.io/docs/concepts/overview/working-with-objects/namespaces/
- [K8S-6] Kubernetes, Labels and Selectors: https://kubernetes.io/docs/concepts/overview/working-with-objects/labels/
- [K8S-7] Kubernetes, Network Policies: https://kubernetes.io/docs/concepts/services-networking/network-policies/
- [K8S-8] Kubernetes, Kustomize: https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/
- [TF-1] Terraform, `terraform graph`: https://developer.hashicorp.com/terraform/cli/commands/graph
- [TF-2] Terraform, State: https://developer.hashicorp.com/terraform/language/state
- [TF-3] Terraform, `terraform plan`: https://developer.hashicorp.com/terraform/cli/commands/plan
- [HELM-1] Helm, `helm template`: https://helm.sh/docs/helm/helm_template/
- [C4-1] C4 model, frequently asked questions: https://c4model.com/faq
- [OTEL-1] OpenTelemetry Collector, service graph connector (alpha): https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/connector/servicegraphconnector
- [MER-1] Mermaid, flowcharts: https://mermaid.js.org/syntax/flowchart.html
- [MER-2] Mermaid, configuration schema: https://mermaid.js.org/config/schema-docs/config.html

The edge limit, its error, the front matter that does not raise it, the `-c` file that does, the `TB` layout and the example were rendered with Mermaid 12.4.1. None of the commands of other tools was run, and the table of "Deriving the diagram from the code" is a skill guideline.
