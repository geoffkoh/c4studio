```mermaid
C4Container
    System_Boundary(fr_fluxnova_platform, "FluxNova Platform") {
        Container(fr_fluxnova_engine, "FluxNova BPM Engine", "fluxnova:engine", "Core BPMN 2.0 / DMN 1.3 engine orchestrating the flash risk calculation workflow, dispatching tasks to on-premise and cloud compute nodes")
        Container(fr_fluxnova_rest_api, "FluxNova REST API", "fluxnova:rest-api", "RESTful API layer providing endpoints for risk process deployment, external task worker integration, and risk result retrieval")
        Container(fr_fluxnova_cockpit, "FluxNova Cockpit", "fluxnova:cockpit", "Process monitoring dashboard providing real-time visibility into risk calculation instances, incidents, and batch operations")
        Container(fr_fluxnova_admin, "FluxNova Admin", "fluxnova:admin", "Management console for user, group, and tenant administration for the risk management platform")
        Container(fr_fluxnova_tasklist, "FluxNova Tasklist", "fluxnova:tasklist", "Task assignment UI for human review and exception handling in risk calculation workflows")
        Container(fr_fluxnova_process_db, "Process Database", "fluxnova:process-db", "Relational database storing risk process definitions, runtime state, history, and audit logs")
    }
    System(__c4_implicit_system__, "Implicit software system", "The containers that no software system holds")
    Rel(fr_fluxnova_engine, fr_fluxnova_process_db, "Engine persists risk process state, history, and audit data to the process database", "JDBC")
    Rel(fr_fluxnova_rest_api, fr_fluxnova_engine, "REST API delegates all requests to the embedded engine via internal Java API calls", "HTTP")
    Rel(fr_fluxnova_cockpit, fr_fluxnova_rest_api, "Cockpit queries risk process instances and incidents via the REST API", "HTTPS")
    Rel(fr_fluxnova_admin, fr_fluxnova_rest_api, "Admin manages users, authorizations, and risk platform configuration via the REST API", "HTTPS")
    Rel(fr_fluxnova_tasklist, fr_fluxnova_rest_api, "Tasklist retrieves and completes human exception-handling tasks via the REST API", "HTTPS")
    Rel(fr_fluxnova_engine, __c4_implicit_system__, "Engine dispatches risk calculation tasks to the on-premise compute engine for low-latency position risk calculations (3 relationships)", "HTTPS")
```

