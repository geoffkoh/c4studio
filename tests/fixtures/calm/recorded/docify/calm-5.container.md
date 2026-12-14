```mermaid
C4Container
    System_Boundary(calm_hub_system, "CALM Hub System") {
        Container(calm_hub, "CALM Hub API", "service", "Central registry and API service for CALM architectures, patterns, and standards built with Quarkus. Hosts the extensions framework and validates architectures against bound standards-only Patterns")
        Container(calm_hub_ui, "CALM Hub UI", "system", "React-based web interface for browsing and managing CALM architectures, patterns, and standards")
        ContainerDb(mongodb, "MongoDB", "database", "Document database for storing CALM architectures, patterns, and standards in CALM Hub")
    }
    Person(calm_user, "CALM User", "User working with CALM architectures through various tools and interfaces")
    System(__c4_implicit_system__, "Implicit software system", "The containers that no software system holds")
    Person(hub_operator, "Hub Operator", "Deploys CALM Hub, installs extensions and sets per-environment configuration")
    Person(automation_agent, "Automation or AI Agent", "A script or AI agent that calls extension commands through the CLI or MCP")
    System(identity_provider, "Identity Provider", "OIDC provider for the secure profile, or an authenticating reverse proxy for proxy-auth")
    Rel(calm_user, calm_hub_ui, "CALM user interacts with CALM Hub UI through web browser")
    Rel(__c4_implicit_system__, calm_hub, "CLI interacts with CALM Hub API REST endpoint for publishing and retrieving architectures (4 relationships)", "HTTPS")
    Rel(calm_hub, mongodb, "CALM Hub API stores and retrieves data from MongoDB", "TCP")
    Rel(calm_hub_ui, calm_hub, "CALM Hub UI interacts with CALM Hub API via REST endpoint", "HTTPS")
    Rel(hub_operator, calm_hub, "The operator installs extension manifests and sets per-environment configuration")
    Rel(automation_agent, calm_hub, "AI agents call extension commands as MCP tools", "HTTPS")
    Rel(calm_hub, identity_provider, "Hub authenticates users through OIDC, or trusts the proxy-auth header", "HTTPS")
    Rel(calm_hub_ui, __c4_implicit_system__, "The browser loads an iframe-tier page from the extension's own origin, not through Hub", "HTTPS")
    Rel(calm_hub, __c4_implicit_system__, "Hub forwards a declared route with a signed identity assertion (3 relationships)", "HTTPS")
```

