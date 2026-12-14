```mermaid
C4Container
    System_Boundary(fluxnova_platform, "FluxNova Platform") {
        Container(fluxnova_engine, "FluxNova BPM Engine", "fluxnova:engine", "Core BPMN 2.0 / DMN 1.3 process execution engine responsible for orchestrating workflows, managing process state, and executing service tasks")
        Container(fluxnova_rest_api, "FluxNova REST API", "fluxnova:rest-api", "RESTful API layer providing 200+ endpoints for process deployment, task management, variable access, and external system integration (OpenAPI documented)")
        Container(fluxnova_cockpit, "FluxNova Cockpit", "fluxnova:cockpit", "Process monitoring and operations dashboard providing real-time visibility into running process instances, incidents, and batch operations")
        Container(fluxnova_admin, "FluxNova Admin", "fluxnova:admin", "Management console for user, group, and tenant administration, authorization configuration, and system settings")
        Container(fluxnova_tasklist, "FluxNova Tasklist", "fluxnova:tasklist", "Task assignment and lifecycle management UI enabling human task claiming, completion, and delegation within BPMN workflows")
        Container(fluxnova_process_db, "Process Database", "fluxnova:process-db", "Relational database storing process definitions, runtime state, history, job executor data, and audit logs")
    }
    Rel(fluxnova_engine, fluxnova_process_db, "Engine persists process state, history, and audit data to the process database", "JDBC")
    Rel(fluxnova_rest_api, fluxnova_engine, "REST API delegates all requests to the embedded engine via internal Java API calls", "HTTP")
    Rel(fluxnova_cockpit, fluxnova_rest_api, "Cockpit queries process instances, incidents, and deployments via the REST API", "HTTPS")
    Rel(fluxnova_admin, fluxnova_rest_api, "Admin manages users, groups, authorizations, and system configuration via the REST API", "HTTPS")
    Rel(fluxnova_tasklist, fluxnova_rest_api, "Tasklist retrieves and completes human tasks via the REST API", "HTTPS")
```

