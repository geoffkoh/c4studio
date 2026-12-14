```mermaid
C4Context
    System(kyc_fluxnova_platform, "FluxNova Platform", "Full FluxNova BPM platform deployment hosting the KYC onboarding process")
    Person(kyc_customer, "Customer", "Prospective client submitting a KYC onboarding application, providing identity documents, proof of address, and corporate documentation")
    Person(kyc_compliance_officer, "Compliance Officer", "Reviews medium-risk KYC applications, conducts compliance investigations on sanctions matches, and makes approval/rejection decisions")
    Person(kyc_senior_compliance, "Senior Compliance Officer", "Conducts enhanced due diligence for high-risk KYC applications and handles escalated compliance decisions")
    Person(kyc_ops_manager, "Operations Manager", "Receives escalations when document verification SLA (48 hours) is breached and manages operational remediation")
    System(__c4_implicit_system__, "Implicit software system", "The containers that no software system holds")
    Rel(kyc_customer, kyc_fluxnova_platform, "Customer submits onboarding application and uploads identity documents via the client portal")
    Rel(kyc_compliance_officer, kyc_fluxnova_platform, "Compliance officer claims and completes medium-risk review tasks, sanctions investigation tasks, and approval decisions")
    Rel(kyc_senior_compliance, kyc_fluxnova_platform, "Senior compliance officer conducts enhanced due diligence tasks for high-risk applications")
    Rel(kyc_ops_manager, kyc_fluxnova_platform, "Operations manager monitors SLA compliance and receives escalation alerts for document verification delays")
    Rel(kyc_fluxnova_platform, __c4_implicit_system__, "Engine dispatches document verification external tasks (ServiceTask_VerifyDocuments) with 48-hour SLA boundary timer (6 relationships)", "HTTPS")
```

