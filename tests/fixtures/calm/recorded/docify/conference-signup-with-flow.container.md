```mermaid
C4Container
    System_Boundary(__c4_implicit_system__, "Implicit software system") {
        Container(conference_website, "Conference Website", "webclient", "Website to sign up for a conference")
        Container(attendees, "Attendees Service", "service", "The attendees service, or a placeholder for another application")
        ContainerDb(attendees_store, "Attendees Store", "database", "Persistent storage for attendees")
    }
    Rel(attendees, attendees_store, "Store or request attendee details", "JDBC")
```

