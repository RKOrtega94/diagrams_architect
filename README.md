# System Diagram Agent

Portable skill for configuring coding agents and technical assistants that can analyze systems and produce maintainable technical diagrams.

## Contents

- `skills/system-diagram-agent/SKILL.md`: main package of the skill.
- `skills/system-diagram-agent/scripts/generate_project_structure.py`: generates complete Explorer diagrams in SVG, PNG, PDF, Mermaid and Markdown.
- `skills/system-diagram-agent/scripts/generate_context_diagram.py`: generates context diagrams from a JSON model.
- `skills/system-diagram-agent/scripts/generate_model_diagram.py`: draws data flow, threat model, logical network, deployment, infrastructure, C4 container and component, navigation, lineage and event flow diagrams from a JSON model.
- `skills/system-diagram-agent/scripts/generate_erd.py`: draws the entity-relationship diagram of a SQLite database, of SQLite scripts or of a plain-text PostgreSQL dump.
- `skills/system-diagram-agent/scripts/generate_compose_diagram.py`: draws the services, networks and published ports of a Compose project.
- `skills/system-diagram-agent/scripts/build_graph.py`: creates a graph of Java or Kotlin code and draws the dependencies between modules.
- `skills/system-diagram-agent/scripts/generate_package_diagram.py`: draws the dependencies between the packages of that graph.
- `skills/system-diagram-agent/scripts/generate_class_diagram.py`: draws the classes of packages or classes of that graph.
- `skills/system-diagram-agent/scripts/refresh_diagrams.py`: refreshes the saved diagrams and the code graph when their sources change; see [keeping diagrams updated](#keeping-diagrams-updated).
- `skills/system-diagram-agent/assets/graph-rules/`: jQAssistant rules that complete the graph.
- `skills/system-diagram-agent/assets/icons/`: official color icons of the VS Code Modern theme.
- `skills/system-diagram-agent/tests/`: tests of the scripts and snapshots of the structure generator.
- `skills/system-diagram-agent/references/architecture-patterns.md`: knowledge of patterns such as DDD, hexagonal, clean, onion, screaming, CQRS and microservices.
- `skills/system-diagram-agent/references/architecture-assessment.md`: heuristics, 0-100 rubric and diagnosis format.
- `skills/system-diagram-agent/references/context-diagrams.md`: variants, boundaries, evidence, notation and review of context diagrams.
- `skills/system-diagram-agent/references/c4-diagrams.md`: abstractions, construction from the code, evidence and review of C4 container and component diagrams.
- `skills/system-diagram-agent/references/flow-diagrams.md`: symbols, construction from the code, evidence and review of flowcharts.
- `skills/system-diagram-agent/references/activity-diagrams.md`: when to prefer it to a flowchart, UML notation for concurrency, partitions and object flow, and review of activity diagrams.
- `skills/system-diagram-agent/references/bpmn-diagrams.md`: BPMN notation in Mermaid and what it loses, construction from the code, executable models and review of business process diagrams.
- `skills/system-diagram-agent/references/state-diagrams.md`: states, transitions, construction from the code, unreachable states and review of state machine diagrams.
- `skills/system-diagram-agent/references/sequence-diagrams.md`: messages, fragments, construction from the code and review of sequence diagrams.
- `skills/system-diagram-agent/references/event-driven-diagrams.md`: saga, event flow and event storming diagrams: rules, construction from the code and review.
- `skills/system-diagram-agent/references/communication-diagrams.md`: sequence numbers, construction from the code and review of UML communication diagrams.
- `skills/system-diagram-agent/references/timing-diagrams.md`: when a timing diagram is needed, times from the code and how to draw it with a table and a Gantt chart.
- `skills/system-diagram-agent/references/interaction-overview-diagrams.md`: elements, construction from the code and review of UML interaction overview diagrams.
- `skills/system-diagram-agent/references/data-flow-diagrams.md`: elements, levels, rules, construction from the code and review of data flow diagrams (DFD).
- `skills/system-diagram-agent/references/data-pipeline-diagrams.md`: table-level and column-level lineage of data pipelines (ETL, ELT), construction from the code, evidence and review.
- `skills/system-diagram-agent/references/threat-model-diagrams.md`: trust boundaries, STRIDE, threat table, attack trees, construction from the code and review of threat model diagrams.
- `skills/system-diagram-agent/references/entity-relationship-diagrams.md`: levels, cardinality, construction from the schema and review of entity-relationship diagrams (ERD).
- `skills/system-diagram-agent/references/navigation-diagrams.md`: site maps and navigation diagrams: elements, construction from the code and review.
- `skills/system-diagram-agent/references/use-case-diagrams.md`: actors, relationships, construction from the code and review of use case diagrams.
- `skills/system-diagram-agent/references/package-diagrams.md`: notation, construction from the code, evidence and review of UML package diagrams.
- `skills/system-diagram-agent/references/component-diagrams.md`: notation, construction from the code, evidence and review of UML component diagrams.
- `skills/system-diagram-agent/references/composite-structure-diagrams.md`: notation, construction from the code, evidence and review of UML composite structure diagrams.
- `skills/system-diagram-agent/references/deployment-diagrams.md`: nodes, artifacts, execution environments, construction from the code and review of deployment diagrams.
- `skills/system-diagram-agent/references/network-diagrams.md`: logical and physical network diagrams: elements, construction from the code, evidence and review.
- `skills/system-diagram-agent/references/infrastructure-diagrams.md`: Kubernetes objects, infrastructure-as-code resources and service maps: elements, construction from the code, limits for large estates and review.
- `skills/system-diagram-agent/references/class-diagrams.md`: notation, construction from the code, evidence and review of UML class diagrams.
- `skills/system-diagram-agent/references/object-diagrams.md`: notation, where to find examples in the code, evidence and review of UML object diagrams.
- `skills/system-diagram-agent/references/profile-diagrams.md`: when a UML profile diagram is needed, notation and review.
- `skills/system-diagram-agent/references/mind-maps.md`: when to use a mind map, how to build it and its limits.
- `skills/system-diagram-agent/references/wireframes.md`: elements, states, construction from the code and review of wireframes.
- `skills/system-diagram-agent/references/code-graph.md`: how to build and query the code graph, and its limits.
- `skills/system-diagram-agent/references/keeping-diagrams-updated.md`: the refresh of saved diagrams, the Claude Code hook and the Engram note.

## Installation

Install with the [`skills`](https://www.npmjs.com/package/skills) command line, which needs Node.js 22.20 or later. Run it from the root of the project that will use the skill:

```bash
npx skills add RKOrtega94/diagrams_architect --skill system-diagram-agent
```

The installer asks nothing about the diagrams: the agent does, on [first use](#project-configuration).

A clone of this repository also works as the source:

```bash
npx skills add /path/to/diagrams_architect --skill system-diagram-agent
```

- `-g` installs for the user instead of the project.
- `-a` chooses the agents, for example `-a claude-code -a codex`. For Cursor, `skills` puts the skill in `.agents/skills`, according to the documentation of `skills`; the documentation of Cursor was not checked, so it is not in the table below.
- With a single agent, such as `-a claude-code`, `skills` 1.12.2 copies the files directly to its folder, here `.claude/skills`, and creates no `.agents/`.
- `--copy` copies the files where symbolic links are not available.
- `npx skills update` updates an installation made from a Git repository. It skips one made from a local path: run `add` again.
- A private Git repository works with your configured Git authentication.
- A project installation writes `skills-lock.json` in the project.
- `DISABLE_TELEMETRY=1` or `DO_NOT_TRACK=1` stops the telemetry and security-audit requests. Repository and skill identifiers are sent only for public GitHub repositories.

You can also copy the `skills/system-diagram-agent` folder by hand. The copy must keep `SKILL.md` at its root.

The [release page](https://github.com/RKOrtega94/diagrams_architect/releases) of this repository has a ZIP of the skill folder for a manual copy.

| Agent | Project folder | User folder |
|---|---|---|
| Claude Code | `.claude/skills` | `~/.claude/skills` |
| Codex | `.agents/skills` | `~/.agents/skills` |
| GitHub Copilot | `.agents/skills` (also `.github/skills`, `.claude/skills`) | `~/.agents/skills` (also `~/.copilot/skills`) |
| Gemini CLI | `.agents/skills` (also `.gemini/skills`) | `~/.agents/skills` (also `~/.gemini/skills`) |
| OpenCode | `.agents/skills` (also `.opencode/skills`, `.claude/skills`) | `~/.agents/skills` (also `~/.config/opencode/skills`, `~/.claude/skills`) |

## Requirements

- Python 3.10 or later (`python3` where `python` does not exist). With `--format mmd` or `--format md`, the scripts need only the standard library.
- Optional, for images of the structure diagram (`svg`, `png`, `pdf`, `dot` and `jpg`): the Python dependencies. `dot` and `jpg` also need Graphviz `dot` in `PATH`.

```bash
python -m pip install -r skills/system-diagram-agent/requirements.txt
```

- Optional, for `svg`, `png` and `pdf` of the context diagram: Graphviz `dot` in `PATH`, and no Python package.
- For the code graph only: Java 17 or later and [jQAssistant](https://jqassistant.org).

The default format of every diagram script is `all`, which fails in `generate_project_structure.py` without CairoSVG and in `generate_context_diagram.py` without Graphviz: without them, pass `--format md` or `--format mmd`.

The following commands are run from the folder that contains `skills/`. If you copied the skill somewhere else, adjust the script path.

## Usage

The skill includes these diagram generators and an optional [code graph](#code-graph) builder:

| | Project structure | System context |
|---|---|---|
| Question it answers | Which folders and files are there? | Who uses the system and what does it communicate with? |
| Input | A folder | A JSON model |
| Source of the content | The script walks the folder | An agent or a person gathers the evidence |
| Script | `generate_project_structure.py` | `generate_context_diagram.py` |
| Relative `--output` path | Resolved against `--root` | Resolved against the current directory |

By default, both generate SVG, PNG, PDF, Mermaid (`.mmd`) and Markdown (`.md`). Use `--format` to choose just one. A final format extension in `--output` (such as `.svg`, in any case) is ignored; any other dot stays in the name.

### From an agent

With the skill installed, ask for the diagram in natural language:

```text
Generate the structure diagram of this project, only for the src folder.
```

```text
Analyze this project and generate its context diagram. Cite the evidence for each relationship.
```

In the second case, the agent analyzes the code, writes the JSON model and runs the script. Review the model: the grouping and the system boundaries depend on the agent's judgment.

The agent writes the other diagrams directly in Mermaid; the [data flow, threat model, network, deployment, infrastructure, C4, navigation, lineage and event flow diagrams](#diagrams-from-a-json-model), the [entity-relationship diagram](#entity-relationship-diagram) of a supported schema, the [Compose diagram](#compose-diagram) and the package and class diagrams of a [code graph](#code-graph) have a script too.

```text
Generate the flowchart of an order confirmation, with its error paths.
```

```text
Generate the level 0 data flow diagram of this project and cite the evidence for each flow.
```

```text
Generate the site map of this project and the navigation diagram of the checkout. Cite the route of each page.
```

```text
Generate the use case diagram of this project and cite the evidence for each actor.
```

```text
Make a mind map of this project and keep what remains to be verified separate.
```

```text
Draw the wireframe of the orders screen from its code, with its empty and error states.
```

### Project configuration

A project keeps its preferences in `.system-diagram-agent.json` in its root. The first time, the agent asks for the language, the output folder and the formats, and writes the file. In Claude Code it also asks whether to [keep the diagrams updated](#keeping-diagrams-updated). To change them, ask "Configure the diagrams of this project" or edit the file. You can also create it yourself when you install the skill. All keys are optional:

```json
{"lang": "en", "format": "mmd", "output_dir": "docs/diagrams"}
```

`format` can also be a list, such as `"format": ["md", "svg"]`. Diagrams are in English, unless `lang` or the language of the user or of the project says otherwise.

The agent applies the file; the diagram scripts do not read it (only `refresh_diagrams.py` does), so a direct run needs `--lang`, `--format` and `--output`. The values and their limits are in "Project configuration" of `skills/system-diagram-agent/SKILL.md`. The configuration file was tested with Claude Code only.

### Structure diagram

```bash
python skills/system-diagram-agent/scripts/generate_project_structure.py \
  --root /path/to/project \
  --output /path/to/output/project-structure
```

If the output is inside `--root`, the diagram omits the files it generates in that run, but not those from previous runs with another name or format.

Mermaid result for a small project:

```mermaid
flowchart TB
  R["store"]
  R --> N1[/"src"/]
  N1 --> N2[/"orders"/]
  N2 --> N3["routes.py"]
  N2 --> N4["service.py"]
  R --> N5[/"tests"/]
  N5 --> N6["test_orders.py"]
  R --> N7["README.md"]
```

With its default limits, Mermaid 12.4.1 does not draw more than 500 edges or 50000 characters; the script then warns on stderr and adds a note to the `.md` file.

SVG, PNG and PDF show a tree with icons, similar to the VS Code explorer. The PDF is split into pages. The PNG is a single image, limited to 2500 rows (directories and files): above that, `--format png` fails and `--format all` skips only the PNG.

| Option | Effect |
|---|---|
| `--include-dir app` | Includes only that folder and its content. Can be repeated. A value that draws no folder, because it does not exist under `--root` or is excluded, hidden or deeper than `--max-depth`, is an error (exit code 2) |
| `--exclude "build/*"` | Excludes an additional pattern. Can be repeated |
| `--include-dotfiles` | Includes hidden files and folders |
| `--max-depth 4` | Limits the depth. The root is 0 |
| `--max-nodes 200` | Limits the number of files, not of folders. `0` means no limit |
| `--format dot` | Generates the Graphviz source. Not included in `all` |
| `--format jpg` | Generates JPG and also its `.dot` source. Not included in `all` |

Without limits, all files are included except for the default exclusions, such as `.git`, `node_modules`, `.venv` and `build`. Symbolic links are not followed.

```bash
python skills/system-diagram-agent/scripts/generate_project_structure.py \
  --root /path/to/project \
  --output /path/to/output/project-structure \
  --include-dir app --include-dir modules \
  --exclude "*.generated.py" \
  --format svg
```

### Context diagram

1. Describe the system in `context-model.json`:

```json
{
  "system": {"name": "Store", "description": "Manages orders"},
  "people": [
    {"id": "buyer", "name": "Buyer", "description": "Buys products"}
  ],
  "external_systems": [
    {"id": "payments", "name": "Payment gateway", "description": "Authorizes charges"}
  ],
  "relationships": [
    {
      "from": "buyer",
      "to": "system",
      "label": "Creates orders in",
      "status": "verified",
      "evidence": "src/orders/routes.py"
    },
    {"from": "system", "to": "payments", "label": "Requests charges from"}
  ]
}
```

2. Generate the diagram:

```bash
python skills/system-diagram-agent/scripts/generate_context_diagram.py \
  --input ./context-model.json \
  --output ./context-diagram
```

Mermaid result:

```mermaid
---
title: "System context diagram: Store"
---
flowchart LR
  n0["Store<br/>#91;System#93;<br/>Manages orders"]:::system
  n1("Buyer<br/>#91;Person#93;<br/>Buys products"):::person
  n2["Payment gateway<br/>#91;External system#93;<br/>Authorizes charges"]:::external
  n1 -->|"Creates orders in"| n0
  n0 -.->|"Requests charges from (unverified)"| n2
  classDef system fill:#0b4884,color:#fff,stroke:#000,stroke-width:3px
  classDef person fill:#dbe9f6,color:#000,stroke:#000
  classDef external fill:#e6e6e6,color:#000,stroke:#000
```

The `.md` file adds the legend and a table with who initiates each interaction, its status and its evidence.

Main rules of the model:

- `system` is the reserved identifier of the described system. Each relationship must join it with a person or an external system.
- `from` is whoever initiates the interaction.
- `status` accepts `verified`, `inferred` and `unverified`, which is the default value. `verified` requires `evidence`.
- Inferred or unverified relationships are drawn with a dashed line.

The script validates and draws, but it does not analyze code. If an integration changes, update the JSON and run it again. The full format and the criteria for deciding what to include are in `skills/system-diagram-agent/references/context-diagrams.md`.

### Diagrams from a JSON model

`generate_model_diagram.py` draws a data flow diagram (`"type": "dfd"`), one with trust boundaries (`"type": "threat-dfd"`), a logical network (`"type": "network"`), a deployment (`"type": "deployment"`), an infrastructure diagram (`"type": "infrastructure"`), a C4 container or component diagram (`"c4-container"`, `"c4-component"`), a navigation diagram (`"navigation"`), a table-level or column-level lineage (`"lineage"`, `"column-lineage"`) or an event flow (`"events"`) from a JSON model, after checking the rules of the diagram:

```bash
python skills/system-diagram-agent/scripts/generate_model_diagram.py \
  --input ./dfd.json \
  --output ./dfd
```

It writes Mermaid (`.mmd`) and Markdown (`.md`) with a table of relationships, and for deployment, infrastructure, C4 and navigation one of elements, with their status and evidence; it does not check whether the evidence is true. A relative `--output` path is resolved against the current directory. The model format is in the references of each diagram: `data-flow-diagrams.md`, `threat-model-diagrams.md`, `network-diagrams.md`, `deployment-diagrams.md`, `infrastructure-diagrams.md`, `c4-diagrams.md`, `navigation-diagrams.md`, `data-pipeline-diagrams.md` and `event-driven-diagrams.md`, in `skills/system-diagram-agent/references/`.

### Entity-relationship diagram

`generate_erd.py` draws the tables, keys and declared relationships of a SQLite database, of SQLite scripts applied in the given order, or of a plain-text `pg_dump` or `pg_dumpall` file (checked with pg_dump and pg_restore 18.7 and with a dump written by pg_dump 18.6), with one diagram for each schema:

```bash
python skills/system-diagram-agent/scripts/generate_erd.py \
  --input ./schema.sql \
  --output ./erd
```

It writes Mermaid (`.mmd`) and Markdown (`.md`); a relative `--output` path is resolved against the current directory. Options and limits are in `skills/system-diagram-agent/references/entity-relationship-diagrams.md`.

### Compose diagram

`generate_compose_diagram.py` draws the services of a Compose project, grouped by their networks, with images and published ports. Dashed arrows are inferred from environment variables; no value is written:

```bash
docker compose -f compose.yaml config --format json --no-interpolate --no-env-resolution > compose.json
python skills/system-diagram-agent/scripts/generate_compose_diagram.py \
  --input ./compose.json \
  --output ./compose
```

`compose.json` can hold secrets written in the Compose files: delete it after use. A relative `--output` path is resolved against the current directory. See `skills/system-diagram-agent/references/deployment-diagrams.md`.

### Code graph

`build_graph.py` reads the compiled classes of a Java or Kotlin project, stores their relationships in a Neo4j database and draws the dependencies between modules in Mermaid and Markdown:

```bash
python skills/system-diagram-agent/scripts/build_graph.py \
  --root /path/to/project \
  --graph /path/outside/the/project/graph \
  --jqassistant /path/to/jqassistant/bin/jqassistant \
  --module-depth 2
```

A relative `--output` path of `build_graph.py` is resolved against the current directory. The project must be compiled. The scan can take minutes; use `--skip-scan` to redraw without repeating it. Installation, options, queries and limits are in `skills/system-diagram-agent/references/code-graph.md`.

`generate_package_diagram.py` draws the dependencies between the packages of that graph. It does not run Java:

```bash
python skills/system-diagram-agent/scripts/generate_package_diagram.py \
  --graph /path/outside/the/project/graph \
  --output ./packages
```

A relative `--output` path is resolved against the current directory. See `skills/system-diagram-agent/references/package-diagrams.md`.

`generate_class_diagram.py` draws the types of chosen packages or classes, with their attributes, inheritance and associations:

```bash
python skills/system-diagram-agent/scripts/generate_class_diagram.py \
  --graph /path/outside/the/project/graph \
  --package com.example.shop.orders \
  --output ./classes
```

A relative `--output` path is resolved against the current directory. Options and limits are in `skills/system-diagram-agent/references/class-diagrams.md`.

### Keeping diagrams updated

In Claude Code, the agent can register a `Stop` hook that runs `refresh_diagrams.py` in the background at the end of each task. It is off unless you accept it, and it is added to `.claude/settings.local.json`.

- The structure diagram and the ERD are drawn again when their sources change; context, model and Compose diagrams only when their JSON changes; package and class diagrams when the code graph is built again.
- Handwritten diagrams are only marked as outdated; the agent redraws them when you ask.
- With your yes, the state of the diagrams is kept in one [Engram](https://github.com/Gentleman-Programming/engram) note.

Its records live in your user cache, never in the project. Other agents have no hook: ask them to update the diagrams. It was tested on Linux with Claude Code only. Commands, limits and how to turn it off are in `skills/system-diagram-agent/references/keeping-diagrams-updated.md`.

### Language

The scripts include English (`en`) and Spanish (`es`). The default is `en`. Choose another one with `--lang`:

```bash
python skills/system-diagram-agent/scripts/generate_context_diagram.py \
  --input ./context-model.json \
  --output ./context-diagram-es \
  --lang es
```

`--lang` changes the fixed texts: titles, types, statuses, legend and headings. The names, descriptions and labels of the model are not translated; write them in whatever language you want.

To choose the language of one project, use the [configuration file](#project-configuration). To add a language or to change the default of the scripts, edit `skills/system-diagram-agent/assets/locales.json`:

- **Change the default:** modify `default`, for example `"default": "es"`.
- **Add a language:** copy the `en` block inside `languages`, change its code, for example to `pt`, and translate the values. Keep all the keys and the `{name}`, `{names}`, `{source}`, `{count}`, `{protocol}`, `{published}` and `{target}` placeholders.

The structure PNG and PDF use the DejaVu Sans font, which does not include, for example, Chinese characters. For those languages use SVG or Mermaid.

If a key or a placeholder is missing, the script reports it and does not generate the diagram. Command line messages are always in English.

### Before publishing a diagram

Diagrams can reveal file names, integrations and internal paths. Review them before sharing them.

### Errors

Messages are written to stderr. The exit code is `2` if the arguments or the model are not valid, and `1` if generation fails.

## License

[MIT](LICENSE). The icons in `skills/system-diagram-agent/assets/icons/` are under their own notice: see [NOTICE.md](skills/system-diagram-agent/assets/icons/NOTICE.md).
