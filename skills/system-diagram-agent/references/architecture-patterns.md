# Architectural patterns

This reference helps recognize patterns through folder structure, dependencies, types and execution flows. A structural match does not replace evidence of rules and dependencies.

Sourced statements carry a marker such as [COC-1]; the URLs are at the end. "Strong signals", "Common risks" and "Detection question" are **skill guidelines** unless they carry a marker. In "Characteristics", statements without a source are marked "skill guideline".

## Layered architecture

**Characteristics**

- Horizontal layers, typically presentation, domain logic and data access [FOW-3].
- Dependencies generally run top to bottom: presentation depends on the domain, which depends on the data source [FOW-3].
- Variation: the domain does not depend on its data sources. This is often referred to as a hexagonal architecture [FOW-3].
- Technical details are usually abstracted behind interfaces or repositories (skill guideline).
- It is common to find controllers, services, models and repositories (skill guideline).

**Strong signals**

- Stable separation between layers.
- Dependencies that point in a single direction.

**Common risks**

- Layers that are too large, or excessive conversions.
- A service that concentrates coordination and logic.
- A persistence entity used as the domain model.
- Infrastructure leaks into the domain or presentation.

**Detection question**

Do dependencies between packages respect a stable hierarchy, and are the business rules separated from transport and storage?

## Hexagonal architecture

**Characteristics**

- The application core works without a user interface or a database [COC-1].
- Ports and adapters: a technology-specific adapter converts an external signal into a call or message for the application [COC-1].
- There are primary (driving) and secondary (driven) adapters [COC-1].
- Code of the inside does not leak into the outside [COC-1].
- Dependency inversion is a common way to build swappable driven adapters; it is listed as a related pattern [COC-1].

**Strong signals**

- Input interfaces or ports close to the use cases.
- External implementations located in infrastructure or adapters.
- Controllers call use cases through interfaces.
- Repositories have ports that are implemented by adapters.

**Common risks**

- Ports that are mere pass-throughs and isolate no technology.
- DTOs used as the core of the model.
- Adapters that contain business rules.
- Direct framework dependencies inside the core.

**Detection question**

Can the application core run without HTTP, databases, queues or specific frameworks?

## Clean architecture

**Characteristics**

- Source code dependencies point only inward [MAR-1].
- The diagram shows four circles, but the number is not fixed [MAR-1].
- Entities at the core [MAR-1].
- Use cases use abstractions (skill guideline).
- Interface adapters, frameworks and drivers are kept in the outer circles [MAR-1].

**Strong signals**

- Independent entities or rules.
- Interactors or use cases with intention-revealing methods.
- Input and output ports. The article text names the output port; the input port appears in its diagram [MAR-1].
- External presenters, controllers and gateways.

**Common risks**

- Nominal clean structure without real separation.
- Presentation models used as use case input.
- Circular dependency or upward imports.
- Too many DTOs that duplicate the model without a reason.

**Detection question**

Do dependencies point toward high-level rules and not toward volatile details?

## Onion architecture

**Characteristics**

- The domain model is in the center [PAL-1].
- All coupling is toward the center [PAL-1].
- Successive rings include domain services and application services, as drawn in the diagram [PAL-1].
- Interfaces are in the application core and their implementations outside [PAL-1].
- Relies heavily on the Dependency Inversion principle [PAL-1].

**Strong signals**

- Domain at the center with no technology imports.
- Application services coordinate use cases.
- Persistence implements domain or application interfaces.

**Common risks**

- Folder rings with no dependency control.
- Infrastructure tools used directly by the domain.
- Anemic services over entities.

**Detection question**

Does the project prevent, through structure or tooling, the outer layers from contaminating the core?

## Domain-Driven Design

**Characteristics**

- A ubiquitous language, structured around the domain model and used by the whole team within a bounded context [EVA-1].
- Bounded contexts: the boundary within which a particular model is defined and applicable [EVA-1].
- Entities are distinguished by identity; value objects are treated as immutable [EVA-1].
- Aggregates are consistency boundaries: rules apply synchronously inside and updates are asynchronous across them [EVA-1]. Transactions should not cross them [FOW-1].
- Repositories give query access to aggregates in the ubiquitous language [EVA-1].
- Domain services, domain events, factories and application services (skill guideline).
- A context map describes the points of contact between models [EVA-1][FOW-2].

**Strong signals**

- Folders or modules per bounded context.
- Aggregate roots that enforce invariants [EVA-1].
- Aggregates with explicit consistency boundaries.
- Integration between contexts through contracts or events.
- Operations named with the vocabulary of the business.

**Common risks**

- CRUD modeled as DDD.
- A bounded context name without real separation.
- Huge aggregates.
- Anemic entities with the logic in services.
- No context map.
- A global shared model for concepts that have different meanings.

**Detection question**

Do the boundaries and the language reflect the business and protect relevant invariants?

## Screaming Architecture

Screaming Architecture is an architecture whose top-level structure announces the use cases of the system, not its framework [MAR-2].

**Characteristics**

- Frameworks are tools to be used, not architectures to be conformed to [MAR-2].
- Modules and folders named after use cases, domains or capabilities (skill guideline).
- The framework, framework hooks and technology details remain secondary (skill guideline).
- A module may contain transport, use cases and local adapters if its purpose stays clear (skill guideline).

**Strong signals**

- Root or first level organized by features or bounded contexts.
- Names such as `orders`, `billing`, `checkout` instead of only `controllers`, `models` and `services`.
- Use cases visible as the main units.
- The framework appears as a detail and not as the global architectural model.

**Common risks**

- Business folders that follow a rigid technical structure.
- Domain names not reflected in boundaries or execution.
- A mix of multiple domains without internal boundaries.

**Detection question**

On opening the project, can you understand what the business does before seeing which framework it uses?

## Vertical slice / feature-based architecture

**Characteristics**

- Organization around distinct requests [BOG-1].
- Each slice groups all the concerns from front end to back [BOG-1].
- Minimizes coupling between slices and maximizes coupling within a slice [BOG-1].
- Keeps logic shared across slices to a minimum [BOG-1].

**Strong signals**

- Folders per business operation.
- Handlers or commands kept together with their flow.
- Local dependencies according to the use case.

**Common risks**

- Duplicated slices that should share a domain.
- Coupling between slices.
- Lack of shared rules for central entities.

**Detection question**

Can each operation change without editing scattered horizontal components?

## CQRS

**Characteristics**

- Uses a different model to update information than to read it [FOW-4].
- Belongs on specific portions of a system; for most systems it adds risky complexity [FOW-4].
- It does not require events [FOW-5].
- It does not imply microservices (skill guideline).

**Strong signals**

- Separate commands and queries.
- Distinct handlers.
- Projections or read stores.
- A read DTO distinct from the aggregate or write model.

**Common risks**

- CQRS applied to simple CRUD operations.
- Nominal separation without benefits.
- Inconsistent synchronization between models.
- Unjustified operational complexity.

**Detection question**

Is there a real functional separation between state changes and reads?

## Event-driven architecture

**Characteristics**

- Components communicate through events or messages (skill guideline).
- The term covers different patterns, such as event notification, event-carried state transfer, event sourcing and CQRS [FOW-5].
- It may use a transactional outbox: the message is stored in the database in the same transaction as the business change, and a separate process sends it [RIC-3].
- It may also use brokers, buses, inbox or sagas (skill guideline).
- Favors temporal and asynchronous decoupling (skill guideline).

**Strong signals**

- Event publishers, subscribers or handlers.
- Versioned contracts.
- Outbox for consistency.
- Asynchronous integration between modules or services.

**Common risks**

- Events used only as indirect calls.
- Distribution without idempotency. With an outbox, consumers must be idempotent [RIC-3].
- Losing sight of the larger-scale flow [FOW-5]. To draw that flow, see `event-driven-diagrams.md`.
- Loss of traceability or observability.
- Eventual consistency not taken into account.

**Detection question**

Are events part of the integration architecture, and do they have domain or operational semantics?

## Microservices-based architecture

**Characteristics**

- Independently deployable services built around business capabilities [LEW-1].
- Each service usually manages its own database [LEW-1].
- Service boundaries may follow bounded contexts (skill guideline).
- Communication through APIs or events (skill guideline).

**Strong signals**

- Separate deployable processes or artifacts.
- Integration APIs or events.
- Clear ownership boundaries.
- Independent deployment cycles.

**Common risks**

- Distributed monolith, caused by excessive design-time and runtime coupling [RIC-2].
- Transitive dependencies or synchronized deployments.
- Shared databases [RIC-1].
- Chatty communication between services that performs poorly [LEW-1].

**Detection question**

Can the services be deployed and evolve independently?

## Modular monolith architecture

**Characteristics**

- Modules with specific functionality, developed and tested independently, in an application deployed as a single unit [THW-1].
- Modularity matters at the API boundaries and in how the data is stored [FOW-6].
- A shared database may exist with modular ownership (skill guideline).

**Strong signals**

- Packages or namespaces by capability.
- Imports that respect public interfaces.
- Each module knows few external contracts.

**Common risks**

- Direct imports between modules.
- Globally shared entities.
- Circular dependencies.

**Detection question**

Does the monolith have modular boundaries and not just uncontrolled folders?

## MVC, MVP and MVVM

**Characteristics**

- All three keep the domain model unaware of the presentation: domain objects work without reference to it [FOW-7], and in MVVM the model is unaware of the view model [MS-1].
- MVC: the view represents presentation and the controller coordinates input and execution (skill guideline).
- MVP: the view passes user events to the presenter, which decides how to react [FOW-7].
- MVVM: the view data-binds to properties and commands of the view model, which notifies it of state changes [MS-1].

**Strong signals**

- MVC: controllers that handle input, separate from views and models.
- MVP: presenters that receive view events, one per view or screen.
- MVVM: view models with observable properties and commands, and bindings declared in the views.

**Common risks**

- Controllers or presenters with business rules.
- Models tied to storage or a framework.
- View with complex business logic.

**Detection question**

Does the presentation separation exist, and do the core rules stay out of UI components?

## Plugin-oriented architecture

**Characteristics**

- A core system and plug-in modules [RICH-1].
- The core knows which plug-ins are available through a registry [RICH-1].
- Plugin contracts (skill guideline).

**Strong signals**

- Extension interfaces.
- Plugin registry.
- Core reaches plug-ins only through the registry and their contracts.

**Common risks**

- Contracts that are too large.
- Extensions and core depending on each other in both directions.
- Uncontrolled versioning and compatibility.

**Detection question**

Can the application add new capabilities without modifying the core?

## Pipeline architecture

A pipeline here is a structure of the software; it is neither a data flow diagram (DFD) nor a CI/CD pipeline. To draw a data pipeline (ETL, ELT) or its lineage, see `data-pipeline-diagrams.md`.

**Characteristics**

- A larger processing task is divided into a sequence of smaller, independent steps (filters) connected by channels (pipes) [EIP-1].
- Filters share the same external interface, so they can be composed into different solutions [EIP-1].
- Filters are typically stateless: they do not depend on processing state left in memory by earlier messages [MS-2].
- Each filter has a contract: the data it accepts and produces, and the changes it makes to other systems [MS-2].
- Filters can run in one process or be deployed separately [MS-2].

**Strong signals**

- Steps with a common input and output type.
- A composition point that chains the steps.
- Queues, streams or channels between steps.

**Common risks**

- A filter that depends on the implementation of another.
- Steps that are not idempotent; each filter should be designed to be idempotent [MS-2].
- Failures in the middle of the chain without a recovery path.

**Detection question**

Can a step be added, replaced or reordered without editing the other steps, as long as data dependencies are preserved?

## Serverless (function-based) architecture

**Characteristics**

- Uses third-party Backend as a Service (BaaS), custom code on a Functions as a Service (FaaS) platform, or both [ROB-1].
- State that must persist is kept outside the function instance [ROB-1].
- An invocation may incur a cold start, when a new instance has to be created and started [ROB-1].
- Each invocation has a limited execution duration [ROB-1].

**Strong signals**

- Function handlers bound to event or HTTP triggers.
- Deployment descriptors that declare functions and triggers.
- Managed services used for state, identity or messaging.

**Common risks**

- State kept in the memory of an instance.
- Latency from cold starts on sensitive paths.
- Long processes that exceed the execution limit.
- Business logic tied to the provider's event types.

**Detection question**

Do the functions keep persistent state outside themselves, and can each one finish within the execution limit?

## Sources

Checked against the original text on 2026-12-27. "Undated" means the page shows no date.

- [COC-1] Alistair Cockburn, "Hexagonal architecture", 2005-09-04: https://alistair.cockburn.us/hexagonal-architecture/
- [MAR-1] Robert C. Martin, "The Clean Architecture", 2012-08-13: https://blog.cleancoder.com/uncle-bob/2012/08/13/the-clean-architecture.html
- [MAR-2] Robert C. Martin, "Screaming Architecture", 2011-09-30: https://blog.cleancoder.com/uncle-bob/2011/09/30/Screaming-Architecture.html
- [PAL-1] Jeffrey Palermo, "The Onion Architecture: part 1", 2008-07-29: https://jeffreypalermo.com/2008/07/the-onion-architecture-part-1/
- [EVA-1] Eric Evans, "Domain-Driven Design Reference", 2015: https://www.domainlanguage.com/wp-content/uploads/2016/05/DDD_Reference_2015-03.pdf
- [FOW-1] Martin Fowler, "DDD_Aggregate", 2013-04-23: https://martinfowler.com/bliki/DDD_Aggregate.html
- [FOW-2] Martin Fowler, "BoundedContext", 2014-01-15: https://martinfowler.com/bliki/BoundedContext.html
- [FOW-3] Martin Fowler, "PresentationDomainDataLayering", 2015-08-26: https://martinfowler.com/bliki/PresentationDomainDataLayering.html
- [FOW-4] Martin Fowler, "CQRS", 2011-07-14: https://martinfowler.com/bliki/CQRS.html
- [FOW-5] Martin Fowler, "What do you mean by 'Event-Driven'?", 2017-02-07: https://martinfowler.com/articles/201701-event-driven.html
- [FOW-6] Martin Fowler, "MonolithFirst", 2015-06-03: https://martinfowler.com/bliki/MonolithFirst.html
- [FOW-7] Martin Fowler, "GUI Architectures", 2006-07-18: https://martinfowler.com/eaaDev/uiArchs.html
- [BOG-1] Jimmy Bogard, "Vertical Slice Architecture", 2018-04-19: https://www.jimmybogard.com/vertical-slice-architecture/
- [LEW-1] James Lewis and Martin Fowler, "Microservices", 2014-03-25: https://martinfowler.com/articles/microservices.html
- [RIC-1] Chris Richardson, "Database per service", undated: https://microservices.io/patterns/data/database-per-service.html
- [RIC-2] Secondary source. Chris Richardson, "Designing an architecture using dark matter and dark energy", 2021: https://microservices.io/post/microservices/2021/11/30/dark-matter-dark-energy.html
- [RIC-3] Chris Richardson, "Transactional outbox", undated: https://microservices.io/patterns/data/transactional-outbox.html
- [THW-1] Secondary source. Rahul Garg, Thoughtworks, "When (modular) monolith is the better way to build software", 2023-06-03: https://www.thoughtworks.com/insights/blog/microservices/modular-monolith-better-way-build-software
- [MS-1] Microsoft Learn, "MVVM", updated 2024-09-10: https://learn.microsoft.com/en-us/dotnet/architecture/maui/mvvm
- [MS-2] Microsoft Learn, "Pipes and Filters pattern", updated 2026-11-17: https://learn.microsoft.com/en-us/azure/architecture/patterns/pipes-and-filters
- [RICH-1] Secondary source. Mark Richards, "Software Architecture Patterns", 2015-08-15: https://www.oreilly.com/content/software-architecture-patterns/
- [EIP-1] Enterprise Integration Patterns, "Pipes and Filters", 2003 and 2023 (page footer: Bobby Woolf): https://www.enterpriseintegrationpatterns.com/patterns/messaging/PipesAndFilters.html
- [ROB-1] Mike Roberts, "Serverless Architectures", 2018-05-22: https://martinfowler.com/articles/serverless.html
