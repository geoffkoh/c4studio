```mermaid
C4Context
    System(calm_hub_system, "CALM Hub System", "Complete CALM Hub system including API backend, web UI, and database")
    Person(calm_user, "CALM User", "User working with CALM architectures through various tools and interfaces")
    System(__c4_implicit_system__, "Implicit software system", "The containers that no software system holds")
    Person(hub_operator, "Hub Operator", "Deploys CALM Hub, installs extensions and sets per-environment configuration")
    Person(automation_agent, "Automation or AI Agent", "A script or AI agent that calls extension commands through the CLI or MCP")
    System(identity_provider, "Identity Provider", "OIDC provider for the secure profile, or an authenticating reverse proxy for proxy-auth")
    Rel(calm_user, calm_hub_system, "CALM user interacts with CALM Hub UI through web browser")
    Rel(__c4_implicit_system__, calm_hub_system, "CLI interacts with CALM Hub API REST endpoint for publishing and retrieving architectures (4 relationships)", "HTTPS")
    Rel(hub_operator, calm_hub_system, "The operator installs extension manifests and sets per-environment configuration")
    Rel(automation_agent, calm_hub_system, "AI agents call extension commands as MCP tools", "HTTPS")
    Rel(calm_hub_system, identity_provider, "Hub authenticates users through OIDC, or trusts the proxy-auth header", "HTTPS")
    Rel(calm_hub_system, __c4_implicit_system__, "The browser loads an iframe-tier page from the extension's own origin, not through Hub (4 relationships)", "HTTPS")
```

