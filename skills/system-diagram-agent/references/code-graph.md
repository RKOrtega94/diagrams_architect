# Code graph

Use this reference to gather evidence from an already compiled Java or Kotlin project: dependencies between modules, external systems, and the path between two methods. The graph is optional. Without it, analyze the source code as `SKILL.md` describes.

`scripts/build_graph.py` runs [jQAssistant](https://jqassistant.org), which reads the compiled classes and stores them in a Neo4j database embedded in the tool. The rules in `assets/graph-rules/graph.xml` add the missing links.

## Requirements

- Java 17 or later.
- jQAssistant command line for Neo4j 5: download the `-distribution.zip` file of the [latest stable version](https://repo1.maven.org/maven2/com/buschmais/jqassistant/cli/jqassistant-commandline-neo4jv5/) and unzip it. It takes up about 80 MB. Tested with 2.9.1.
- The project compiled with Gradle or Maven. The script does not compile it.

The first run downloads plugins to `~/.jqassistant`.

## Building the graph

```bash
python "<skill>/scripts/build_graph.py" \
  --root /path/to/project \
  --graph /path/outside/the/project/graph \
  --jqassistant /path/to/jqassistant/bin/jqassistant \
  --output ./module-dependencies \
  --module-depth 2 \
  --exclude 'libs/*' \
  --format md
```

- `--graph`: database directory. Each scan replaces the previous graph. If the directory holds a database that the script did not create, the script stops without touching it.
- `--module-depth`: groups by the first components of the path. With `2`, `modules/orders/domain` becomes `modules/orders`.
- `--exclude`: omits modules by their grouped name. The Markdown says which ones. Exclude them when a common library fills the map with arrows.
- `--skip-scan`: redraws the existing graph. Use it to adjust `--module-depth` and `--exclude` without repeating the scan, which can take minutes.
- `--classes`: chooses the class directories and replaces the search. It is required for Android application modules, whose output is not in `build/classes`. A warning lists the build directories that were omitted.

In Kotlin Multiplatform only one target per module is scanned, the one with the most classes, and a warning lists the others. Web (Wasm) and iOS do not generate Java classes: their own code is left out.

## Reports

The scan writes these CSV files to `jqassistant/report/csv/` inside `--graph`:

| File | Columns | Read by |
|---|---|---|
| `graph_Modules.csv` | `Artifact`, `Classes`, `Routes`, `Tables`, `Tasks` | `build_graph.py` |
| `graph_ModuleDependencies.csv` | `Source`, `Target`, `Dependencies`, `Example` | `build_graph.py` |
| `graph_ModuleSystems.csv` | `Artifact`, `System`, `Methods`, `Example` | `build_graph.py` |
| `graph_Types.csv` | `Type`, `Kind`, `Abstract` | `generate_package_diagram.py`, `generate_class_diagram.py` |
| `graph_Members.csv` | `Type`, `Kind`, `Name`, `Signature`, `Visibility`, `Static`, `Abstract`, `Line` | `generate_class_diagram.py` |
| `graph_TypeLinks.csv` | `Source`, `Kind`, `Name`, `Target`, `Container` | `generate_package_diagram.py`, `generate_class_diagram.py` |

`Kind` in `graph_TypeLinks.csv` is `extends`, `implements`, `field`, `argument` (a type argument of a generic field, with the generic type in `Container`) or `depends`. Only links between scanned types are listed, only the first level of generics is followed, and a field of its own type is left out.

`Abstract` is `false` for interfaces: use `Kind` to recognize them.

jQAssistant also copies every row to `jqassistant-report.xml`. On a project with a few thousand types, these reports add about 60 MB to `--graph`. The HTML version of the XML report is turned off, because producing it takes minutes.

## Querying the graph

Start the server from the `--graph` directory. It stops when its standard input is closed:

```bash
cd /path/outside/the/project/graph
/path/to/jqassistant/bin/jqassistant server
```

Open `http://localhost:7474` and connect to `bolt://localhost:7687`, without authentication. Any Bolt client also works.

| Element | Meaning |
|---|---|
| `(:Route)` | Method that handles a Spring MVC route: `httpMethod` (`ANY` if it declares none) and `path` |
| `(:ScheduledTask)` | Method with `@Scheduled` |
| `(:Table)` | JPA or Room entity: `table` |
| `[:STORES_IN]` | From a Spring Data repository or Room DAO to its table |
| `[:VIRTUAL_INVOKES]` | Call resolved to each possible implementation |
| `[:CONTINUES_IN]` | From a method to the lambda or coroutine it creates |
| `[:NOTIFIES]` | From the publisher of a Spring event to its receiver. Inferred |
| `[:CONNECTS_TO]` | From a method to an `(:ExternalSystem)`, based on the client library it uses |

Path between two methods, to know what to read before a flowchart or sequence diagram:

```cypher
MATCH (from:Type {name: 'OrderController'})-[:DECLARES]->(start:Method {name: 'create'}),
      (:Type {name: 'OrderRepository'})-[:DECLARES]->(end:Method)
MATCH p = shortestPath((start)-[:INVOKES|VIRTUAL_INVOKES|CONTINUES_IN|NOTIFIES*..20]->(end))
WITH p ORDER BY length(p) LIMIT 1
UNWIND range(0, length(p)) AS i
WITH p, i, nodes(p)[i] AS method
MATCH (type:Type)-[:DECLARES]->(method)
RETURN i, type.fqn, method.signature,
       CASE WHEN i > 0 THEN relationships(p)[i - 1].lineNumber END AS line
ORDER BY i
```

`line` is the line of the previous method where the call is made. It is `null` in the `CONTINUES_IN` and `NOTIFIES` steps, which store no line.

## How to use it as evidence

- **The graph reflects the last build.** Check its date and compare it with the source code before citing a line.
- **A path is possible, not certain.** `VIRTUAL_INVOKES` follows every implementation. Mark the relationship as inferred if you did not confirm which one is used.
- **It does not show conditions.** For a flowchart, read the methods along the path.
- **Absence proves nothing.** It does not see reflection, handwritten SQL, routes outside Spring MVC, or clients that are not in the `graph.xml` list.
- **Direct use.** A module that reaches an external system through another one does not appear connected to it.
- The map counts nested classes and the ones Kotlin generates as part of their outer class.
- `(:Table)` counts entities, not every table in the database.
- The module map groups the classes by build path, not by language package. For the namespaces of the code, use `generate_package_diagram.py`; see `package-diagrams.md`. For its types, use `generate_class_diagram.py`; see `class-diagrams.md`.
