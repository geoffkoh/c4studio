```mermaid
C4Context
    System(calm_hub_system, "CALM Hub System", "Complete CALM Hub system including API backend, web UI, and database")
    Person(calm_user, "CALM User", "User working with CALM architectures through various tools and interfaces")
    System(__c4_implicit_system__, "Implicit software system", "The containers that no software system holds")
    Rel(calm_user, calm_hub_system, "CALM user interacts with CALM Hub UI through web browser")
    Rel(__c4_implicit_system__, calm_hub_system, "CLI interacts with CALM Hub API REST endpoint for publishing and retrieving architectures", "HTTPS")
```

