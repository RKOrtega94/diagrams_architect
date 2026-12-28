# Architecture assessment rubric

Use this rubric to score the observed project. Never replace evidence with visual impression or folder names.

## Minimum evidence

Look for at least:

- Directory tree and main modules.
- Entry point.
- A representative graph of imports or calls.
- Flow input -> use case -> domain -> persistence -> response.
- External dependencies.
- Domain, application and infrastructure tests.
- Deployment configuration.
- Container and CI files or manifests when they are available.

If the project is large, take representative samples of:

- A write operation.
- A read operation.
- An external integration.
- An asynchronous process, if one exists.

## Dependency analysis

Classify each dependency as:

- Input: UI, CLI, HTTP, messaging or primary adapter.
- Process: application or use cases.
- Domain: entities and rules.
- Output: repository, mail, queues, APIs or secondary adapter.
- Framework: runtime, transport or infrastructure.

Check for:

- Direct downward imports.
- Imports that cross a forbidden boundary.
- Circular dependencies.
- Knowledge of the framework in the domain.
- Use of infrastructure models as the main models.
- Global coupling to shared names.

## 1. Responsibility and boundaries: 20 points

Award:

- 18-20: explicit boundaries, high cohesion and clear responsibility.
- 14-17: useful boundaries with a few minor violations.
- 10-13: partially mixed responsibilities.
- 5-9: weak boundaries and generic modules.
- 0-4: no verifiable separation.

Positive signals:

- Modules by capability or responsibility.
- Explicit internal APIs.
- Names aligned with the business language.
- Small or cohesive classes.

Negative signals:

- Purely technical folders.
- Giant utility classes.
- Duplicated responsibilities.
- Modules that do everything.

## 2. Dependency direction: 20 points

Award:

- 18-20: clear and consistent dependencies toward abstractions or higher levels.
- 14-17: mostly correct direction with few exceptions.
- 10-13: partially documented or inconsistent direction.
- 5-9: frequent boundary crossings.
- 0-4: circular dependencies or direction dominated by technology.

Check the specific rule of each candidate pattern:

- In hexagonal and clean: the domain does not depend on adapters.
- In DDD: bounded contexts do not share models indiscriminately.
- In layered: presentation does not access persistence directly.
- In modules: imports go through the internal API.
- In microservices: contracts, not internal types, cross the service.
- In onion: the domain at the center imports nothing from the outer rings.
- In Screaming Architecture: use cases do not depend on the framework.
- In vertical slices: a slice keeps imports from another slice's internals to a minimum.
- In CQRS: updates go through one model and reads through another.
- In event-driven: a publisher does not depend on the implementation of its subscribers.
- In plugin-oriented: the core reaches plug-ins only through the registry and their contracts.
- In MVC, MVP and MVVM: the model does not depend on views, controllers, presenters or view models.
- In pipeline: a filter does not depend on the implementation of another, only on its contract.
- In serverless: state that must persist lives outside the function.

## 3. Protection of the domain and business rules: 20 points

Award:

- 18-20: rules, invariants and use cases are protected.
- 14-17: central rules are visible with some leaks.
- 10-13: logic scattered across services, controllers and entities.
- 5-9: mainly anemic models or dominant controllers.
- 0-4: rules spread around without a verifiable location.

Positive signals:

- Aggregate or entity operations protect invariants.
- Use cases use contracts.
- Critical validations are in the domain or application.
- External DTOs do not replace the internal model.

Negative signals:

- Getters and setters without invariants.
- Critical validation only in the UI or controller.
- Persistence contains business logic.
- Controllers perform essential calculations.

## 4. Modularity and cohesion: 20 points

Award:

- 18-20: independent, cohesive modules with stable contracts.
- 14-17: adequate modularity with localized coupling.
- 10-13: local mixing but mostly manageable.
- 5-9: broad coupling or circular dependencies.
- 0-4: accidental monolith or global coupling.

Assess qualitative signals:

- Number of shared modules.
- Central packages that everything imports.
- Circular dependencies.
- Changes that require touching unrelated modules.
- Amount of global configuration.

## 5. Evolution, testing and operability: 20 points

Award:

- 18-20: good tests, explicit configuration and sufficient observability.
- 14-17: useful coverage and mostly maintainable operation.
- 10-13: partial tests or scattered configuration.
- 5-9: difficult to run, test or deploy.
- 0-4: risky changes, opaque deployment or no functional tests.

Consider:

- Unit and integration tests.
- Architecture tests.
- CI and automated quality.
- Configuration per environment.
- Logs, metrics and traces.
- Migrations and compatibility.
- Deployment strategies.

## Classification

Add up the five dimensions:

- 90-100: Excellent
- 75-89: Solid
- 60-74: Partial
- 40-59: Weak
- 0-39: Critical

Also include a confidence level:

- High: there is strong evidence in several flows and packages.
- Medium: there is partial evidence or part of the system was not accessible.
- Low: the result depends mainly on names or documentation.

## Conformance assessment by pattern

For each candidate pattern, report:

| Field | Content |
|---|---|
| Pattern | Name of the pattern |
| Evidence for | Observed imports, folders, classes and flows |
| Evidence against | Violations and exceptions |
| Conformance | High, medium or low |
| Diagnosis | Which part is faithful and which part is nominal |

Do not select a pattern because of superficial resemblance. Distinguish:

- Explicit implementation.
- Partial implementation.
- Influence or vocabulary.
- Hybrid.
- Not enough evidence.

Examples:

- Partial hexagonal: ports are present, but the domain imports infrastructure.
- Hybrid Clean Architecture: clean use cases, but the framework is mixed into the model.
- Nominal DDD: `domain` and `entities` folders, but CRUD and anemic entities.
- Partial Screaming Architecture: modules by business capability, but the framework and horizontal services dominate.

## Final checklist

Before issuing the diagnosis, answer:

- What purpose does the system serve?
- Which bounded contexts or modules exist?
- Where is the domain?
- Who calls whom?
- What crosses the boundaries?
- Where do the business rules live?
- What can change without breaking modules?
- Which dependencies are reversible?
- What can be deployed independently?
- What evidence could not be verified?

## Report format

Use this structure:

```markdown
## Architectural diagnosis

**Main classification:** ...

**Secondary or hybrid architecture:** ...

**Score:** xx/100

**Confidence:** high | medium | low

### Observed evidence

- `path/file`: responsibility or dependency.
- `path/other`: flow and relationship.

### Dimensions

| Dimension | Points | Rationale |
|---|---:|---|
| Responsibility and boundaries | xx/20 | ... |
| Dependency direction | xx/20 | ... |
| Protection of the domain and business rules | xx/20 | ... |
| Modularity and cohesion | xx/20 | ... |
| Evolution, testing and operability | xx/20 | ... |

### Pattern conformance

| Pattern | Conformance | Evidence |
|---|---|---|
| ... | high/medium/low | ... |

### Priority risks

1. ...
2. ...

### Recommended improvements

1. ...
2. ...

### Limitations

- ...
```
