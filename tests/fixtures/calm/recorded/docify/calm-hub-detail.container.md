```mermaid
C4Container
    System_Boundary(__c4_implicit_system__, "Implicit software system") {
        Container(calm_hub_resources, "REST Resources Layer", "service", "JAX-RS resource classes under org.finos.calm.resources exposing namespace-scoped endpoints for architectures, patterns, controls, ADRs, decorators, domains, flows, interfaces, standards, timelines, search, and user access")
        Container(calm_hub_services, "Services Layer", "service", "Business logic under org.finos.calm.services that orchestrates store access on behalf of the REST resources layer")
        Container(calm_hub_storage, "Storage Layer", "service", "Store abstraction under org.finos.calm.store, with CDI producers that select a MongoDB or NitriteDB implementation at runtime based on the calm.database.mode configuration property")
        ContainerDb(mongodb, "MongoDB", "database", "Production storage backend, used when calm.database.mode is mongo (the default)")
        ContainerDb(nitritedb, "NitriteDB", "database", "Embedded, file-based document database used in standalone and read-only deployment modes (calm.database.mode=standalone), avoiding the need for an external database")
    }
    Rel(calm_hub_resources, calm_hub_services, "Delegates business logic for validated requests to")
    Rel(calm_hub_services, calm_hub_storage, "Reads and writes CALM resources via")
    Rel(calm_hub_storage, mongodb, "Persists to, when calm.database.mode is mongo", "TCP")
    Rel(calm_hub_storage, nitritedb, "Persists to, when calm.database.mode is standalone, including read-only deployments using calm.readonly=true")
```

