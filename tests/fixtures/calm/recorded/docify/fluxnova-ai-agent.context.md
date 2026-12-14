```mermaid
C4Context
    System(ai_fluxnova_platform, "FluxNova Platform", "Full FluxNova BPM platform deployment hosting the AI agent orchestration process")
    System(ai_agent, "AI Agent", "Autonomous AI agent executing tasks assigned by the FluxNova process engine — uses LLM for reasoning, tools for action, and guardrails for safety")
    Rel(ai_fluxnova_platform, ai_agent, "Engine dispatches AI agent tasks via the external task worker pattern — agent polls for tasks, executes, and submits results", "HTTPS")
```

