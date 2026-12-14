```mermaid
C4Container
    System_Boundary(ai_fluxnova_platform, "FluxNova Platform") {
        Container(ai_fluxnova_engine, "FluxNova BPM Engine", "fluxnova:engine", "Core BPMN 2.0 / DMN 1.3 engine orchestrating AI agent task dispatch, monitoring, and human-in-the-loop escalation workflows")
        Container(ai_fluxnova_rest_api, "FluxNova REST API", "fluxnova:rest-api", "RESTful API layer for AI process deployment, agent task polling, and result submission")
        Container(ai_fluxnova_cockpit, "FluxNova Cockpit", "fluxnova:cockpit", "Process monitoring dashboard for AI agent task instances, LLM latency, guardrail rejection rates, and escalation incidents")
        Container(ai_fluxnova_admin, "FluxNova Admin", "fluxnova:admin", "Management console for AI agent configuration, LLM model version management, and guardrail policy administration")
        Container(ai_fluxnova_tasklist, "FluxNova Tasklist", "fluxnova:tasklist", "Human-in-the-loop task UI for reviewing AI agent decisions, approving high-risk actions, and resolving guardrail rejections")
        Container(ai_fluxnova_process_db, "Process Database", "fluxnova:process-db", "Relational database storing AI agent process definitions, runtime state, LLM interaction history, and AIGF audit logs")
    }
    System(ai_agent, "AI Agent", "Autonomous AI agent executing tasks assigned by the FluxNova process engine — uses LLM for reasoning, tools for action, and guardrails for safety")
    Rel(ai_fluxnova_engine, ai_fluxnova_process_db, "Engine persists AI agent process state, LLM interaction history, and audit data to the process database", "JDBC")
    Rel(ai_fluxnova_rest_api, ai_fluxnova_engine, "REST API delegates all requests to the embedded engine via internal Java API calls", "HTTP")
    Rel(ai_fluxnova_cockpit, ai_fluxnova_rest_api, "Cockpit queries AI agent process instances and LLM performance metrics via the REST API", "HTTPS")
    Rel(ai_fluxnova_admin, ai_fluxnova_rest_api, "Admin manages AI agent configuration, model versions, and guardrail policies via the REST API", "HTTPS")
    Rel(ai_fluxnova_tasklist, ai_fluxnova_rest_api, "Tasklist retrieves and completes human-in-the-loop review and escalation tasks via the REST API", "HTTPS")
    Rel(ai_fluxnova_engine, ai_agent, "Engine dispatches AI agent tasks via the external task worker pattern — agent polls for tasks, executes, and submits results", "HTTPS")
```

