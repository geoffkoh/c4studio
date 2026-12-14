```mermaid
C4Context
    System(__c4_implicit_system__, "Implicit software system", "The containers that no software system holds")
    System(github_repository, "GitHub Repository", "Read-only source of CALM documents when calm.database.mode is github. Writes return 501, so there are no write events. The sync job emits one synced event for each commit. Hub does not validate in GitHub mode")
    Rel(__c4_implicit_system__, github_repository, "Reads from, when calm.database.mode is github. Writes return 501", "HTTPS")
```

