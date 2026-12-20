workspace "Network Security" "Firewall rules and proxy routes on a deployment diagram: what goes on the edge label, in a perspective, and in properties" {

    // How network policy is encoded here, and where each part shows up:
    //
    //   1. The edge label (description + technology) carries the one-line
    //      summary people need at a glance: "EDGE-110 allow HTTPS" [TCP/443].
    //      Always drawn.
    //   2. Perspectives carry the cross-cutting reading: "Firewall" (allow /
    //      deny), "Proxy" (the route) and "Exposure" (public / internal /
    //      restricted). Pick one in the Studio, `Show Perspective…` in VS Code
    //      or `c4 render --perspective Firewall`: whatever carries it gets a
    //      value badge and the rest of the diagram fades.
    //   3. Properties carry the full record: CIDRs, ports, rule-set versions,
    //      timeouts, rewrites. Shown in the details card when an element or
    //      edge is clicked, and kept in the JSON export. Keys are namespaced
    //      (fw.*, proxy.*, net.*) so they group and can be checked later.
    //
    // Modelling rules:
    //   - Firewalls and proxies are infrastructure nodes, so the path a
    //     request takes is drawn through them.
    //   - An edge *leaving a firewall* is one firewall rule; an edge
    //     *leaving a proxy* is one proxy route. Each edge holds one concern.
    //   - Deny rules are drawn only when the block is part of the design
    //     (here: the internet may not reach the internal zones directly).
    //     Everything else is covered by fw.defaultPolicy on the firewall.
    //   - The container-level relationships say *what* talks to what. Each
    //     is copied onto the instances, so the deployment view excludes
    //     those copies pair by pair and shows *how* the traffic actually
    //     travels instead. A copy carries no tags (as upstream), so it is
    //     named by its instances, not by a tag on the container relationship.

    // The house rules above, as a schema `c4 lint` checks (PP-281): every
    // firewall states its policy, every line leaving a firewall is one
    // identified rule, every listener in a zone is reached through one.
    properties {
        "c4studio.schema" "network_security.schema.json"
        "c4studio.layout.engine" "elk"
    }

    model {
        customer = person "Policyholder" "Files insurance claims and tracks their progress"

        claims = softwareSystem "Claims Platform" "Takes claims from policyholders and pays approved ones" {
            portal = container "Customer Portal" "Claim forms, document upload and status tracking" "TypeScript, React" "Browser"
            api = container "Claims API" "Validates claims, stores documents and records decisions" "Java, Spring Boot"
            worker = container "Payout Worker" "Picks up approved claims and pays them out" "Java"
            db = container "Claims Database" "Claims, decisions and payout records" "PostgreSQL" "Database"
            store = container "Document Store" "Photos, receipts and reports attached to claims" "MinIO, S3 API" "Database"
        }

        payments = softwareSystem "Payment Provider" "Sends payouts to the policyholder's bank account" "External"

        customer -> portal "Files and tracks claims with"
        portal -> api "Calls" "JSON/HTTPS"
        api -> db "Reads and writes claims" "SQL/TLS"
        api -> store "Stores uploaded documents in" "S3 API/HTTPS"
        worker -> db "Reads approved claims from" "SQL/TLS"
        worker -> payments "Pays out claims through" "HTTPS"

        production = deploymentEnvironment "Production" {

            device = deploymentNode "Policyholder's Device" "Any browser on the public internet" "Browser" {
                portalInstance = containerInstance portal {
                    perspectives {
                        Exposure "Untrusted client on the public internet" "public"
                    }
                }
            }

            dc = deploymentNode "Meridian Data Centre" "Primary site" "On-premises" {

                dmz = deploymentNode "DMZ" "Internet-facing zone" "VLAN 10" {
                    tags "Network Zone"
                    properties {
                        "net.cidr" "10.10.0.0/24"
                        "net.vlan" "10"
                    }

                    edgeFw = infrastructureNode "Edge Firewall" "Stateful perimeter firewall between the internet and the DMZ" "Palo Alto PA-3220" {
                        tags "Firewall"
                        properties {
                            "fw.defaultPolicy" "deny"
                            "fw.ruleset" "edge-2026.12"
                            "fw.logging" "all denies, allows on EDGE-1xx"
                            "fw.ha" "active/passive pair"
                        }
                        perspectives {
                            Exposure "Public address 203.0.113.10" "public"
                        }
                    }

                    revProxy = infrastructureNode "Reverse Proxy" "Terminates TLS and routes requests to the internal services" "NGINX 1.27" {
                        tags "Proxy"
                        properties {
                            "net.ip" "10.10.0.10"
                            "proxy.listen" "443"
                            "proxy.tls" "TLS 1.2+, HSTS max-age=31536000"
                            "proxy.certificate" "claims.meridian.example (ACME, 90 days)"
                            "proxy.rateLimit" "20 requests/s per client IP, burst 40"
                            "proxy.maxBodySize" "25m"
                        }
                        perspectives {
                            Exposure "Reachable from the internet through EDGE-110" "public"
                        }
                    }

                    egressProxy = infrastructureNode "Egress Proxy" "The only way out to the internet, by allowlist" "Squid 6" {
                        tags "Proxy"
                        properties {
                            "net.ip" "10.10.0.20"
                            "proxy.listen" "3128"
                            "proxy.mode" "forward, CONNECT only"
                            "proxy.allowlist" "api.payments.example:443"
                            "proxy.defaultPolicy" "deny"
                        }
                        perspectives {
                            Exposure "Outbound only; nothing inbound" "egress"
                        }
                    }
                }

                coreFw = infrastructureNode "Core Firewall" "Separates the DMZ, application and data zones" "Palo Alto PA-3220" {
                    tags "Firewall"
                    properties {
                        "fw.defaultPolicy" "deny"
                        "fw.ruleset" "core-2026.12"
                        "fw.logging" "all"
                        "fw.zones" "dmz, app, data"
                    }
                    perspectives {
                        Exposure "No address reachable from outside" "internal"
                    }
                }

                appZone = deploymentNode "Application Zone" "Application servers" "VLAN 20" {
                    tags "Network Zone"
                    properties {
                        "net.cidr" "10.20.0.0/24"
                        "net.vlan" "20"
                    }

                    appServers = deploymentNode "App Servers" "" "Ubuntu 24.04, Docker" "" "3" {
                        apiInstance = containerInstance api {
                            properties {
                                "net.port" "8443"
                            }
                            perspectives {
                                Exposure "Reachable only from the reverse proxy" "internal"
                            }
                        }
                        workerInstance = containerInstance worker {
                            perspectives {
                                Exposure "No inbound ports" "internal"
                            }
                        }
                    }
                }

                dataZone = deploymentNode "Data Zone" "Databases and storage" "VLAN 30" {
                    tags "Network Zone"
                    properties {
                        "net.cidr" "10.30.0.0/24"
                        "net.vlan" "30"
                    }

                    dbCluster = deploymentNode "Database Cluster" "PostgreSQL 16 with Patroni failover" "Patroni" "" "2" {
                        dbInstance = containerInstance db {
                            properties {
                                "net.port" "5432"
                            }
                            perspectives {
                                Exposure "Application zone only" "restricted"
                            }
                        }
                    }

                    storage = deploymentNode "Object Storage" "" "MinIO cluster" {
                        storeInstance = containerInstance store {
                            properties {
                                "net.port" "9000"
                            }
                            perspectives {
                                Exposure "Claims API only" "restricted"
                            }
                        }
                    }
                }
            }

            provider = deploymentNode "Payment Provider Cloud" "" "SaaS" {
                tags "External"
                paymentsInstance = softwareSystemInstance payments
            }

            // ---- Inbound: policyholder -> portal API ------------------------

            portalInstance -> edgeFw "Calls the API through" "HTTPS"

            edgeFw -> revProxy "EDGE-110 allow HTTPS from the internet" "TCP/443" {
                tags "Firewall rule"
                properties {
                    "fw.ruleId" "EDGE-110"
                    "fw.action" "allow"
                    "fw.source" "any (0.0.0.0/0)"
                    "fw.destination" "10.10.0.10/32 (reverse proxy)"
                    "fw.protocol" "tcp"
                    "fw.port" "443"
                    "fw.nat" "203.0.113.10:443 -> 10.10.0.10:443"
                    "fw.ticket" "CHG-4471"
                }
                perspectives {
                    Firewall "Rule EDGE-110: the only inbound rule" "allow"
                }
            }

            edgeFw -> coreFw "EDGE-190 deny internet to internal zones" "any" {
                tags "Firewall rule" "Denied"
                properties {
                    "fw.ruleId" "EDGE-190"
                    "fw.action" "deny"
                    "fw.source" "any (0.0.0.0/0)"
                    "fw.destination" "10.20.0.0/16, 10.30.0.0/16"
                    "fw.protocol" "any"
                    "fw.logging" "on, alert on > 100 hits/min"
                }
                perspectives {
                    Firewall "Rule EDGE-190: explicit block, logged and alerted" "deny"
                }
            }

            revProxy -> coreFw "Routes /api/* to the Claims API" "HTTPS" {
                tags "Proxy route"
                properties {
                    "proxy.match" "location /api/"
                    "proxy.upstream" "claims-api: 10.20.0.11-13:8443, least_conn"
                    "proxy.rewrite" "strip /api prefix"
                    "proxy.headers" "X-Forwarded-For, X-Request-Id"
                    "proxy.timeout" "connect 5s, read 30s"
                    "proxy.healthCheck" "GET /actuator/health every 10s"
                }
                perspectives {
                    Proxy "Route /api/* to the Claims API pool" "/api/*"
                }
            }

            coreFw -> apiInstance "CORE-210 allow reverse proxy to Claims API" "TCP/8443" {
                tags "Firewall rule"
                properties {
                    "fw.ruleId" "CORE-210"
                    "fw.action" "allow"
                    "fw.source" "10.10.0.10/32 (reverse proxy)"
                    "fw.destination" "10.20.0.11-13 (app servers)"
                    "fw.protocol" "tcp"
                    "fw.port" "8443"
                }
                perspectives {
                    Firewall "Rule CORE-210" "allow"
                }
            }

            // ---- Application zone -> data zone ------------------------------

            apiInstance -> coreFw "Reads and writes claims, stores documents" "SQL/TLS, S3/HTTPS"
            workerInstance -> coreFw "Reads approved claims, sends payouts" "SQL/TLS, HTTPS"

            coreFw -> dbInstance "CORE-220 allow application zone to PostgreSQL" "TCP/5432" {
                tags "Firewall rule"
                properties {
                    "fw.ruleId" "CORE-220"
                    "fw.action" "allow"
                    "fw.source" "10.20.0.0/24 (application zone)"
                    "fw.destination" "10.30.0.21-22 (database cluster)"
                    "fw.protocol" "tcp"
                    "fw.port" "5432"
                }
                perspectives {
                    Firewall "Rule CORE-220" "allow"
                }
            }

            coreFw -> storeInstance "CORE-230 allow Claims API to object storage" "TCP/9000" {
                tags "Firewall rule"
                properties {
                    "fw.ruleId" "CORE-230"
                    "fw.action" "allow"
                    "fw.source" "10.20.0.11-13 (Claims API hosts)"
                    "fw.destination" "10.30.0.31 (MinIO)"
                    "fw.protocol" "tcp"
                    "fw.port" "9000"
                }
                perspectives {
                    Firewall "Rule CORE-230" "allow"
                }
            }

            // ---- Outbound: payouts through the egress proxy -----------------

            coreFw -> egressProxy "CORE-240 allow app zone to egress proxy" "TCP/3128" {
                tags "Firewall rule"
                properties {
                    "fw.ruleId" "CORE-240"
                    "fw.action" "allow"
                    "fw.source" "10.20.0.0/24 (application zone)"
                    "fw.destination" "10.10.0.20/32 (egress proxy)"
                    "fw.protocol" "tcp"
                    "fw.port" "3128"
                }
                perspectives {
                    Firewall "Rule CORE-240" "allow"
                }
            }

            egressProxy -> edgeFw "Tunnels allowlisted payout calls" "HTTPS CONNECT" {
                tags "Proxy route"
                properties {
                    "proxy.match" "CONNECT api.payments.example:443"
                    "proxy.action" "allow (allowlist)"
                    "proxy.tlsInspection" "off (certificate pinned by provider)"
                    "proxy.timeout" "connect 10s, idle 60s"
                }
                perspectives {
                    Proxy "CONNECT to the payment provider only" "allowlist"
                }
            }

            edgeFw -> paymentsInstance "EDGE-150 allow egress proxy to payment provider" "TCP/443" {
                tags "Firewall rule"
                properties {
                    "fw.ruleId" "EDGE-150"
                    "fw.action" "allow"
                    "fw.source" "10.10.0.20/32 (egress proxy)"
                    "fw.destination" "198.51.100.0/24 (payment provider)"
                    "fw.protocol" "tcp"
                    "fw.port" "443"
                    "fw.nat" "source NAT to 203.0.113.20"
                }
                perspectives {
                    Firewall "Rule EDGE-150: the only outbound rule" "allow"
                }
            }
        }
    }

    views {
        systemContext claims "Context" "Who uses the Claims Platform and what it depends on" {
            include *
            autoLayout lr
        }

        container claims "Containers" "What talks to what, before any network is involved" {
            include *
            autoLayout lr
        }

        deployment claims production "ProductionNetwork" "How traffic travels: every firewall rule and proxy route on the path" {
            include *
            // The direct copies of the container relationships; the path
            // through the firewalls and proxies is drawn instead.
            exclude "portalInstance->apiInstance"
            exclude "apiInstance->dbInstance"
            exclude "apiInstance->storeInstance"
            exclude "workerInstance->dbInstance"
            exclude "workerInstance->paymentsInstance"
            autoLayout tb
            default
        }

        styles {
            element "Element" {
                color #ffffff
            }
            element "Person" {
                shape Person
                background #08427b
            }
            element "Software System" {
                background #1168bd
            }
            element "Container" {
                background #438dd5
            }
            element "Database" {
                shape Cylinder
            }
            element "Browser" {
                shape WebBrowser
            }
            element "External" {
                background #8a8a8a
            }
            element "Deployment Node" {
                color #333333
                stroke #888888
            }
            element "Network Zone" {
                stroke #b9770e
                strokeWidth 2
            }
            element "Firewall" {
                shape Hexagon
                background #c0392b
                color #ffffff
            }
            element "Proxy" {
                shape RoundedBox
                background #7d3c98
                color #ffffff
            }

            relationship "Firewall rule" {
                style solid
                thickness 2
                color #1e8449
            }
            relationship "Denied" {
                style dotted
                thickness 3
                color #c0392b
            }
            relationship "Proxy route" {
                style solid
                thickness 2
                color #7d3c98
            }

            // Colours for each perspective value, used while that
            // perspective is shown (and listed in its legend).
            relationship "Perspective:Firewall[value==allow]" {
                color #1e8449
            }
            relationship "Perspective:Firewall[value==deny]" {
                color #c0392b
            }
            relationship "Perspective:Proxy" {
                color #7d3c98
            }
            element "Perspective:Exposure[value==public]" {
                background #c0392b
                color #ffffff
            }
            element "Perspective:Exposure[value==egress]" {
                background #7d3c98
                color #ffffff
            }
            element "Perspective:Exposure[value==internal]" {
                background #1e8449
                color #ffffff
            }
            element "Perspective:Exposure[value==restricted]" {
                background #b9770e
                color #ffffff
            }
        }
    }
}
