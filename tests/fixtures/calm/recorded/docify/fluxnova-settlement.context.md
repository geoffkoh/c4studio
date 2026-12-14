```mermaid
C4Context
    System(st_fluxnova_platform, "FluxNova Platform", "Full FluxNova BPM platform deployment hosting the post-trade settlement process")
    System(__c4_implicit_system__, "Implicit software system", "The containers that no software system holds")
    Rel(st_fluxnova_platform, __c4_implicit_system__, "Engine invokes the counterparty gateway for trade confirmation matching and settlement instruction exchange (4 relationships)", "HTTPS")
```

