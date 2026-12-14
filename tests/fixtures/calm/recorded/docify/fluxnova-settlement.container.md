```mermaid
C4Container
    System_Boundary(st_fluxnova_platform, "FluxNova Platform") {
        Container(st_fluxnova_engine, "FluxNova BPM Engine", "fluxnova:engine", "Core BPMN 2.0 / DMN 1.3 engine orchestrating trade confirmation, netting, novation, and settlement lifecycle workflows")
        Container(st_fluxnova_rest_api, "FluxNova REST API", "fluxnova:rest-api", "RESTful API layer for trade submission, settlement status queries, and external task worker integration")
        Container(st_fluxnova_cockpit, "FluxNova Cockpit", "fluxnova:cockpit", "Process monitoring dashboard providing real-time visibility into settlement process instances, failed trades, and regulatory deadlines")
        Container(st_fluxnova_admin, "FluxNova Admin", "fluxnova:admin", "Management console for counterparty onboarding, user administration, and settlement platform configuration")
        Container(st_fluxnova_tasklist, "FluxNova Tasklist", "fluxnova:tasklist", "Task management UI for trade exception handling, manual matching, and compliance review tasks in the settlement workflow")
        Container(st_fluxnova_process_db, "Process Database", "fluxnova:process-db", "Relational database storing settlement process definitions, runtime state, trade history, and compliance audit logs")
    }
    System(__c4_implicit_system__, "Implicit software system", "The containers that no software system holds")
    Rel(st_fluxnova_engine, st_fluxnova_process_db, "Engine persists settlement process state, history, and audit data to the process database", "JDBC")
    Rel(st_fluxnova_rest_api, st_fluxnova_engine, "REST API delegates all requests to the embedded engine via internal Java API calls", "HTTP")
    Rel(st_fluxnova_cockpit, st_fluxnova_rest_api, "Cockpit queries settlement process instances and compliance deadlines via the REST API", "HTTPS")
    Rel(st_fluxnova_admin, st_fluxnova_rest_api, "Admin manages counterparty onboarding, users, and platform configuration via the REST API", "HTTPS")
    Rel(st_fluxnova_tasklist, st_fluxnova_rest_api, "Tasklist retrieves and completes trade exception and compliance review tasks via the REST API", "HTTPS")
    Rel(st_fluxnova_engine, __c4_implicit_system__, "Engine invokes the counterparty gateway for trade confirmation matching and settlement instruction exchange (4 relationships)", "HTTPS")
```

