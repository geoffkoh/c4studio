```mermaid
C4Context
    System(ms_fluxnova_platform, "FluxNova Platform", "Full FluxNova BPM platform deployment hosting the microservices orchestration process")
    System(ms_payment_worker, "Payment Worker", "External task worker microservice that processes payment transaction tasks — polls the FluxNova engine for tasks, executes payment settlement, and reports completion")
    System(ms_notification_worker, "Notification Worker", "External task worker microservice that handles notification delivery tasks — sends SMS, email, and push notifications based on process variables")
    System(ms_fraud_check_worker, "Fraud Check Worker", "External task worker microservice that executes fraud detection tasks — scores transactions via ML models, returns risk scores to the process engine")
    System(__c4_implicit_system__, "Implicit software system", "The containers that no software system holds")
    Rel(ms_payment_worker, ms_fluxnova_platform, "Payment worker polls FluxNova REST API for external tasks, locks them for execution, and submits completion or failure results", "HTTPS")
    Rel(ms_notification_worker, ms_fluxnova_platform, "Notification worker polls FluxNova REST API for notification tasks, executes delivery, and reports back", "HTTPS")
    Rel(ms_fraud_check_worker, ms_fluxnova_platform, "Fraud check worker polls FluxNova REST API for fraud scoring tasks, runs ML inference, and reports risk scores", "HTTPS")
    Rel(__c4_implicit_system__, ms_fluxnova_platform, "API gateway proxies authenticated external requests to the FluxNova REST API after TLS termination and rate-limit checks", "HTTPS")
```

