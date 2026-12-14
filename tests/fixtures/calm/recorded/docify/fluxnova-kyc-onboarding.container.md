```mermaid
C4Container
    System_Boundary(kyc_fluxnova_platform, "FluxNova Platform") {
        Container(kyc_fluxnova_engine, "FluxNova BPM Engine", "fluxnova:engine", "Core BPMN 2.0 / DMN 1.3 engine executing the Client Onboarding KYC process (Process_ClientOnboardingKYC) with boundary timers, escalation gateways, and DMN risk scoring")
        Container(kyc_fluxnova_rest_api, "FluxNova REST API", "fluxnova:rest-api", "RESTful API layer providing endpoints for KYC process deployment, task management, and external task worker integration")
        Container(kyc_fluxnova_cockpit, "FluxNova Cockpit", "fluxnova:cockpit", "Process monitoring dashboard for KYC onboarding — tracks in-flight applications, SLA breaches, and escalation incidents")
        Container(kyc_fluxnova_admin, "FluxNova Admin", "fluxnova:admin", "Management console for KYC user roles, group assignments, and authorization policies")
        Container(kyc_fluxnova_tasklist, "FluxNova Tasklist", "fluxnova:tasklist", "Task UI for compliance officers and operations staff to claim and complete KYC review tasks, remediation tasks, and enhanced due diligence assessments")
        Container(kyc_fluxnova_process_db, "Process Database", "fluxnova:process-db", "Relational database storing KYC process definitions, runtime state, decision audit history, and escalation records")
    }
    Person(kyc_customer, "Customer", "Prospective client submitting a KYC onboarding application, providing identity documents, proof of address, and corporate documentation")
    Person(kyc_compliance_officer, "Compliance Officer", "Reviews medium-risk KYC applications, conducts compliance investigations on sanctions matches, and makes approval/rejection decisions")
    Person(kyc_senior_compliance, "Senior Compliance Officer", "Conducts enhanced due diligence for high-risk KYC applications and handles escalated compliance decisions")
    Person(kyc_ops_manager, "Operations Manager", "Receives escalations when document verification SLA (48 hours) is breached and manages operational remediation")
    System(__c4_implicit_system__, "Implicit software system", "The containers that no software system holds")
    Rel(kyc_fluxnova_engine, kyc_fluxnova_process_db, "Engine persists KYC process state, history, decision audit data, and escalation records", "JDBC")
    Rel(kyc_fluxnova_rest_api, kyc_fluxnova_engine, "REST API delegates all requests to the embedded engine via internal Java API calls", "HTTP")
    Rel(kyc_fluxnova_cockpit, kyc_fluxnova_rest_api, "Cockpit queries KYC process instances, SLA breach incidents, and escalation status", "HTTPS")
    Rel(kyc_fluxnova_admin, kyc_fluxnova_rest_api, "Admin manages KYC user roles, compliance group assignments, and authorization policies", "HTTPS")
    Rel(kyc_fluxnova_tasklist, kyc_fluxnova_rest_api, "Tasklist enables compliance officers and ops staff to claim and complete KYC review tasks", "HTTPS")
    Rel(kyc_customer, kyc_fluxnova_tasklist, "Customer submits onboarding application and uploads identity documents via the client portal")
    Rel(kyc_compliance_officer, kyc_fluxnova_tasklist, "Compliance officer claims and completes medium-risk review tasks, sanctions investigation tasks, and approval decisions")
    Rel(kyc_senior_compliance, kyc_fluxnova_tasklist, "Senior compliance officer conducts enhanced due diligence tasks for high-risk applications")
    Rel(kyc_ops_manager, kyc_fluxnova_cockpit, "Operations manager monitors SLA compliance and receives escalation alerts for document verification delays")
    Rel(kyc_fluxnova_engine, __c4_implicit_system__, "Engine dispatches document verification external tasks (ServiceTask_VerifyDocuments) with 48-hour SLA boundary timer (6 relationships)", "HTTPS")
```

