```mermaid
C4Deployment
    Deployment_Node(k8s_cluster, "Kubernetes Cluster", "system") {
        Deployment_Node(deployment_load_balancer, "Load Balancer", "network") {
            Container(load_balancer, "Load Balancer", "network", "The attendees service, or a placeholder for another application")
        }
        Container(attendees, "Attendees Service", "service", "The attendees service, or a placeholder for another application")
        ContainerDb(attendees_store, "Attendees Store", "database", "Persistent storage for attendees")
    }
    Rel(load_balancer, attendees, "Forward", "mTLS")
    Rel(attendees, attendees_store, "Store or request attendee details", "JDBC")
```

