workspace "Harbour Mutual Claims" "Claims handling for a mid-sized property insurer" {
    !adrs adrs

    // The sample for the architecture-view publish template: every tab has
    // something to show. `c4 publish workspace.dsl` picks the template up
    // from the property below; capabilities.yaml, data-concepts.yaml and
    // requirements/ sit beside this file.
    properties {
        "c4studio.publish.template" "architecture-view"
    }

    model {
        policyholder = person "Policyholder" "A customer reporting and following a claim"
        handler = person "Claims Handler" "Assesses claims and authorises settlement"

        claims = softwareSystem "Claims Platform" "Takes claims from first notice to settlement" {
            properties {
                "capability" "Claims"
                "data.owns" "Claim"
            }
            portal = container "Customer Portal" "Lets policyholders report and track claims" "React, TypeScript" {
                properties {
                    "capability" "First notice of loss, Claim tracking"
                }
            }
            workbench = container "Handler Workbench" "Where handlers assess and settle claims" "React, TypeScript" {
                properties {
                    "capability" "Damage estimation"
                }
            }
            claimsApi = container "Claims API" "Claim lifecycle and business rules" "Kotlin, Spring Boot" {
                fnol = component "FNOL Intake" "Validates and registers a first notice of loss" "Spring MVC" {
                    properties {
                        "capability" "First notice of loss"
                    }
                }
                assessment = component "Assessment Service" "Coordinates estimation and fraud checks" "Spring" {
                    properties {
                        "capability" "Assessment"
                    }
                }
                settlement = component "Settlement Service" "Calculates and releases payment" "Spring" {
                    properties {
                        "capability" "Claim payment"
                    }
                }
                fnol -> assessment "Hands new claims to" "In-process"
                assessment -> settlement "Passes approved claims to" "In-process"
            }
            fraud = container "Fraud Screening" "Scores claims for fraud risk" "Python, scikit-learn" {
                properties {
                    "capability" "Fraud screening"
                }
            }
            claimsDb = container "Claims Database" "Claims, assessments and payments" "PostgreSQL" "Database"
            documents = container "Document Store" "Photos, invoices and reports attached to claims" "Amazon S3" "Database" {
                properties {
                    "data.owns" "Evidence"
                }
            }
        }

        policyAdmin = softwareSystem "Policy Administration" "Policies, cover and customer records" {
            properties {
                "capability" "Policy administration, Customer records"
                "data.owns" "Policy, Customer"
            }
        }
        payments = softwareSystem "Payments Gateway" "Pays policyholders and repairers" "External" {
            properties {
                "data.owns" "Payment"
            }
        }
        bureau = softwareSystem "Fraud Bureau" "Industry register of known fraud" "External"
        warehouse = softwareSystem "Data Warehouse" "Reporting and actuarial analysis" {
            properties {
                "capability" "Claims reporting"
            }
        }

        policyholder -> portal "Reports and tracks claims with" "HTTPS"
        handler -> workbench "Assesses claims with" "HTTPS"
        portal -> fnol "Submits claims to" "JSON/HTTPS" {
            properties {
                "data" "Claim, Evidence"
            }
        }
        portal -> documents "Uploads evidence to" "HTTPS" {
            properties {
                "data" "Evidence"
            }
        }
        workbench -> assessment "Records assessments through" "JSON/HTTPS" {
            properties {
                "data" "Claim"
            }
        }
        fnol -> policyAdmin "Checks cover with" "JSON/HTTPS" {
            properties {
                "data" "Policy"
            }
        }
        policyAdmin -> fnol "Returns policy and customer to" "JSON/HTTPS" {
            properties {
                "data" "Policy, Customer"
            }
        }
        fnol -> claimsDb "Stores claims in" "JDBC" {
            properties {
                "data" "Claim, Customer"
            }
        }
        assessment -> fraud "Asks for a fraud score from" "gRPC" {
            properties {
                "data" "Claim"
            }
        }
        fraud -> bureau "Checks claimants against" "SOAP" {
            properties {
                "data" "Customer"
            }
        }
        settlement -> payments "Releases payments through" "ISO 20022" {
            properties {
                "data" "Payment"
            }
        }
        claimsDb -> warehouse "Is copied nightly to" "CDC, Kafka" {
            properties {
                "data" "Claim, Customer"
            }
        }
        warehouse -> fraud "Feeds training data to" "Parquet" {
            properties {
                "data" "Claim"
            }
        }
    }

    views {
        systemLandscape "Landscape" "Harbour Mutual's claims estate" {
            include *
        }
        systemContext claims "ClaimsContext" "The Claims Platform and what it talks to" {
            include *
        }
        container claims "ClaimsContainers" "Inside the Claims Platform" {
            include *
        }
        component claimsApi "ClaimsApiComponents" "Inside the Claims API" {
            include *
        }
        dynamic claims "FirstNotice" "First notice of loss" {
            policyholder -> portal "Reports a burst pipe"
            portal -> fnol "Submits the claim"
            fnol -> policyAdmin "Checks cover"
            fnol -> claimsDb "Registers the claim"
            properties {
                "c4studio.publish.dataFlow" "true"
            }
        }
        styles {
            element "Database" {
                shape Cylinder
            }
            element "External" {
                background #8a8f98
            }
        }
    }
}
