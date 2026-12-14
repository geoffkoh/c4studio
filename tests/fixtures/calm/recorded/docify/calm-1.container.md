```mermaid
C4Container
    System_Boundary(calm_hub_system, "CALM Hub System") {
        Container(calm_hub, "CALM Hub API", "service", "Central registry and API service for CALM architectures, patterns, and standards built with Quarkus")
        Container(calm_hub_ui, "CALM Hub UI", "system", "React-based web interface for browsing and managing CALM architectures, patterns, and standards")
        ContainerDb(mongodb, "MongoDB", "database", "Document database for storing CALM architectures, patterns, and standards in CALM Hub")
    }
    Person(calm_user, "CALM User", "User working with CALM architectures through various tools and interfaces")
    System(__c4_implicit_system__, "Implicit software system", "The containers that no software system holds")
    Rel(calm_user, calm_hub_ui, "CALM user interacts with CALM Hub UI through web browser")
    Rel(__c4_implicit_system__, calm_hub, "CLI interacts with CALM Hub API REST endpoint for publishing and retrieving architectures", "HTTPS")
    Rel(calm_hub, mongodb, "CALM Hub API stores and retrieves data from MongoDB", "TCP")
    Rel(calm_hub_ui, calm_hub, "CALM Hub UI interacts with CALM Hub API via REST endpoint", "HTTPS")
```

