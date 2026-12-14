```mermaid
C4Container
    System_Boundary(ms_fluxnova_platform, "FluxNova Platform") {
        Container(ms_fluxnova_engine, "FluxNova BPM Engine", "fluxnova:engine", "Core BPMN 2.0 / DMN 1.3 engine orchestrating microservice workers via the external task pattern — coordinates payment, notification, and fraud-check service tasks")
        Container(ms_fluxnova_rest_api, "FluxNova REST API", "fluxnova:rest-api", "RESTful API layer providing external task fetch-and-lock, complete, and failure endpoints for worker microservices")
        Container(ms_fluxnova_cockpit, "FluxNova Cockpit", "fluxnova:cockpit", "Process monitoring dashboard for payment process instances, worker throughput, queue depths, and failed tasks")
        Container(ms_fluxnova_admin, "FluxNova Admin", "fluxnova:admin", "Management console for worker registration, user administration, and payment platform configuration")
        Container(ms_fluxnova_tasklist, "FluxNova Tasklist", "fluxnova:tasklist", "Human task UI for payment exception handling, fraud review escalations, and manual approval workflows")
        Container(ms_fluxnova_process_db, "Process Database", "fluxnova:process-db", "Relational database storing payment process definitions, runtime state, external task queues, and audit logs")
    }
    System(ms_payment_worker, "Payment Worker", "External task worker microservice that processes payment transaction tasks — polls the FluxNova engine for tasks, executes payment settlement, and reports completion")
    System(ms_notification_worker, "Notification Worker", "External task worker microservice that handles notification delivery tasks — sends SMS, email, and push notifications based on process variables")
    System(ms_fraud_check_worker, "Fraud Check Worker", "External task worker microservice that executes fraud detection tasks — scores transactions via ML models, returns risk scores to the process engine")
    System(__c4_implicit_system__, "Implicit software system", "The containers that no software system holds")
    Rel(ms_fluxnova_engine, ms_fluxnova_process_db, "Engine persists payment process state, external task queues, and audit data to the process database", "JDBC")
    Rel(ms_fluxnova_rest_api, ms_fluxnova_engine, "REST API delegates all requests to the embedded engine via internal Java API calls", "HTTP")
    Rel(ms_fluxnova_cockpit, ms_fluxnova_rest_api, "Cockpit queries payment process instances and worker metrics via the REST API", "HTTPS")
    Rel(ms_fluxnova_admin, ms_fluxnova_rest_api, "Admin manages worker registration, users, and payment platform configuration via the REST API", "HTTPS")
    Rel(ms_fluxnova_tasklist, ms_fluxnova_rest_api, "Tasklist retrieves and completes human escalation and exception tasks via the REST API", "HTTPS")
    Rel(ms_payment_worker, ms_fluxnova_rest_api, "Payment worker polls FluxNova REST API for external tasks, locks them for execution, and submits completion or failure results", "HTTPS")
    Rel(ms_notification_worker, ms_fluxnova_rest_api, "Notification worker polls FluxNova REST API for notification tasks, executes delivery, and reports back", "HTTPS")
    Rel(ms_fraud_check_worker, ms_fluxnova_rest_api, "Fraud check worker polls FluxNova REST API for fraud scoring tasks, runs ML inference, and reports risk scores", "HTTPS")
    Rel(__c4_implicit_system__, ms_fluxnova_rest_api, "API gateway proxies authenticated external requests to the FluxNova REST API after TLS termination and rate-limit checks", "HTTPS")
```

