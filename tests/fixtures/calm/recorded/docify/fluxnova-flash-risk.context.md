```mermaid
C4Context
    System(fr_fluxnova_platform, "FluxNova Platform", "Full FluxNova BPM platform deployment hosting the flash risk orchestration process")
    System(__c4_implicit_system__, "Implicit software system", "The containers that no software system holds")
    Rel(fr_fluxnova_platform, __c4_implicit_system__, "Engine dispatches risk calculation tasks to the on-premise compute engine for low-latency position risk calculations (3 relationships)", "HTTPS")
```

