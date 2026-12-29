/*
 * "Standardized architecture notation" v0.5, drawn by c4studio.
 *
 * A fictional bank replaces its payments batch with a payments hub. The
 * notation lives in the theme file; the model says what each thing is, with
 * tags, and what is known about it, with properties. Everything c4studio
 * adds is a `c4studio.*` property, so the workspace still opens in
 * Structurizr, which draws the plain shape under it.
 */
workspace "Payments hub" "A house notation: hue is the layer, fill is whose it is, weight is scope." {

    !identifiers hierarchical
    !docs docs
    !adrs decisions

    properties {
        // A box here is styled by several rules at once: one key row a rule.
        "c4studio.legend.mode" "cues"
        // Whatever else a box shows, it shows these when it has them.
        "c4studio.tags.protected" "AI, EUC, Secret"
        // What the badges stand for is in records.json, which this reads.
        "c4studio.publish.template" "architecture-portal"
    }

    model {
        properties {
            "structurizr.groupSeparator" "/"
        }

        analyst = person "Payments analyst" "Clears payments the hub could not match." {
            tags "Function" "Role"
        }

        hub = softwareSystem "Payments hub" "Accepts, checks and routes every payment." {
            tags "System" "New system" "In scope"
            properties {
                "c4studio.label.id" "true"
                "c4studio.badges" "OPN-002, ASM-008, RSK-011"
            }

            group "Office network" {
                console = container "Operations console" "Shows payments waiting for a person." "React" {
                    tags "System" "User interface" "New system" "In scope"
                    properties {
                        "c4studio.glyph" "+"
                    }
                }
            }
            group "Payments network" {
                router = container "Payment router" "Picks a scheme and sends the payment." "Kotlin" {
                    tags "System" "New system" "In scope" "Secret"
                    properties {
                        "c4studio.tags.show" "SaaS, on-prem"
                        "c4studio.badges" "ASM-008"
                        "c4studio.glyph" "~"
                    }
                }
                ledger = container "Payment ledger" "Every payment and its state." "PostgreSQL" {
                    tags "System" "Tables" "New system" "In scope"
                    properties {
                        "c4studio.label.id" "true"
                    }
                }
                events = container "Payment events" "One message per change of state." "Kafka" {
                    tags "System" "Queue" "In scope"
                    properties {
                        "c4studio.proposed" "true"
                    }
                }
                archive = container "Statement files" "Daily files for the regulator." "Object storage" {
                    tags "System" "Files" "Interim"
                    properties {
                        "c4studio.badges" "OPN-004"
                    }
                }
            }
        }

        core = softwareSystem "Core banking" "Holds accounts and balances." {
            tags "System"
        }
        batch = softwareSystem "Payments batch" "Sends payments once a night." {
            tags "System" "Retiring"
            properties {
                "c4studio.glyph" "-"
            }
        }
        scheme = softwareSystem "Card network" "Settles card payments." {
            tags "System" "Third party"
        }
        fraud = softwareSystem "Fraud scoring" "Scores each payment. The supplier is not chosen." {
            tags "System" "Not yet named" "AI"
            properties {
                "c4studio.badges" "OPN-002, OPN-007"
                "c4studio.type" "Supplier service"
            }
        }

        // Another project's: what relies on it carries the assumption.
        directory = softwareSystem "Scheme directory" "Which bank takes which scheme. Due in June." {
            tags "System" "planned"
        }

        clear = softwareSystem "Clear payments" "The capability this change serves." {
            tags "Function" "New function" "In scope"
        }
        receive = softwareSystem "Receive payment" "Take the instruction in." {
            tags "Function" "Process step"
        }
        check = softwareSystem "Check payment" "Score it and match it." {
            tags "Function" "Process step" "New function" "In scope"
        }
        matched = softwareSystem "Matched?" "Whether the payment matches an account." {
            tags "Function" "Decision"
        }
        settle = softwareSystem "Settle payment" "Send it and book it." {
            tags "Function" "Process step"
        }
        arrives = softwareSystem "Payment arrives" "A customer or a file sends an instruction." {
            tags "Function" "Event"
        }
        booked = softwareSystem "Payment booked" "The ledger has it." {
            tags "Function" "Event" "End event"
        }
        payment = softwareSystem "Payment" "One instruction to move money." {
            tags "Data" "Data concept" "New data"
        }
        contract = softwareSystem "Payment event contract" "Fields, owner and freshness of a payment event." {
            tags "Data" "Data contract" "New data"
            properties {
                "c4studio.proposed" "true"
            }
        }
        requirement = softwareSystem "Same-day clearing" "Every payment is cleared the day it arrives." {
            tags "Record" "Requirement"
            properties {
                "c4studio.label.id" "REQ-014"
            }
        }
        test = softwareSystem "Cut-off test" "A payment at 16:59 clears the same day." {
            tags "Record" "Test"
            properties {
                "c4studio.label.id" "TST-031"
            }
        }

        // What the bank does: L4 functions in their L3 processes
        group "BA-PRC-10 Take payments in" {
            accept = softwareSystem "Accept a file" "Take in a customer's file." {
                tags "Function" "Process step"
            }
            validate = softwareSystem "Validate format" "Refuse what cannot be read." {
                tags "Function" "Process step"
            }
            acknowledge = softwareSystem "Acknowledge" "Tell the sender it arrived." {
                tags "Function" "Process step"
            }
            schedule = softwareSystem "Schedule" "Hold a payment for its date." {
                tags "Function" "Process step"
            }
        }
        group "BA-PRC-20 Handle exceptions" {
            repair = softwareSystem "Repair" "Correct a payment by hand." {
                tags "Function" "Process step"
            }
            sendBack = softwareSystem "Return" "Send back what cannot be paid." {
                tags "Function" "Process step"
            }
        }
        group "BA-PRC-30 Report payments" {
            reconcile = softwareSystem "Reconcile" "Match the ledger to the schemes." {
                tags "Function" "Process step"
            }
            report = softwareSystem "Report" "Send the regulator its files." {
                tags "Function" "Process step"
            }
            bill = softwareSystem "Bill" "Charge for what was sent." {
                tags "Function" "Process step"
            }
        }
        group "BA-PRC-40 Keep the rules" {
            limits = softwareSystem "Set limits" "Say how much may be sent." {
                tags "Function" "Process step"
            }
        }

        // Flows
        analyst -> hub.console "Clears exceptions" "Browser" "Control flow, In scope line"
        hub.console -> hub.router "Releases payments" "gRPC" "Control flow, In scope line"
        hub.router -> hub.ledger "Books payments" "SQL" "Data flow, In scope line" {
            properties {
                "c4studio.ref" "1"
                "Volume" "4 million a day"
            }
        }
        hub.router -> hub.events "Publishes changes" "Avro" "Data flow, In scope line" {
            properties {
                "c4studio.ref" "2"
                "Retention" "7 days"
            }
        }
        hub.events -> hub.archive "Fills daily files" "Batch" "Data flow, Interim line"
        hub.router -> scheme "Sends card payments" "ISO 8583" "Data flow, In scope line" {
            properties {
                "c4studio.initiator" "source"
                "c4studio.badges" "RSK-011"
            }
        }
        core -> hub.router "Sends instructions" "MQ" "Data flow, In scope line" {
            properties {
                "c4studio.initiator" "target"
            }
        }
        hub.router -> fraud "Asks for a score" "HTTPS" "Control flow" {
            properties {
                "c4studio.badges" "OPN-002, OPN-007, ASM-008"
            }
        }
        hub.router -> directory "Looks up the bank" "HTTPS" "Control flow, In scope line" {
            properties {
                "c4studio.badges" "ASM-012"
            }
        }
        core -> batch "Queues payments" "Files" "Data flow, Retiring line"
        batch -> scheme "Sends a nightly file" "SFTP" "Data flow, Retiring line"

        // The process
        arrives -> receive "" "" "Sequence"
        receive -> check "" "" "Sequence"
        check -> matched "" "" "Sequence"
        matched -> settle "Yes" "" "Sequence"
        settle -> booked "" "" "Sequence"

        // Traceability
        hub -> clear "Realises" "" "Realises"
        clear -> requirement "Implements" "" "Realises"
        test -> requirement "Verifies" "" "Realises"
        hub -> payment "Produces" "" "Uses"
        contract -> payment "Describes" "" "Uses"

        production = deploymentEnvironment "Production" {
            region = deploymentNode "Payments account" "Everything the hub runs on." "Cloud account" {
                tags "Zone"
                cluster = deploymentNode "Application cluster" "Runs the services." "Kubernetes" {
                    tags "Machine"
                    containerInstance hub.router
                    containerInstance hub.console
                }
                database = deploymentNode "Database host" "Runs the ledger." "PostgreSQL 17" {
                    tags "Machine"
                    containerInstance hub.ledger
                }
            }
        }
    }

    views {
        properties {
            "scope" "Payments hub"
            "c4studio.panels.Transition" "Today, Interim, Target"
        }

        systemContext hub Context {
            title "${scope}: system context"
            include *
            exclude clear payment
            autoLayout lr 140 70
        }

        container hub Containers {
            title "${scope}: containers, by network"
            include *
            exclude clear payment
            autoLayout lr 140 70
        }

        deployment hub "Production" Deployment {
            title "${scope}: where it runs"
            include *
            autoLayout tb
            properties {
                // What changed is for the other views.
                "c4studio.glyphs.hide" "+, ~, -"
            }
        }

        systemLandscape Traceability {
            title "${scope}: from requirement to test"
            include hub clear requirement test payment contract
            autoLayout lr 140 70
        }

        systemLandscape Process {
            title "Clearing a payment"
            include arrives receive check matched settle booked
            autoLayout lr 60 60
        }

        // No relationships, so a grid.
        systemLandscape Functions {
            title "What payment operations do"
            include accept validate acknowledge schedule repair sendBack reconcile report bill limits
        }

        systemLandscape Today {
            title "${scope}: ${moment}"
            include core batch scheme
            autoLayout lr 140 70
            properties {
                "moment" "Today"
            }
        }

        systemLandscape Interim {
            title "${scope}: ${moment}"
            include core batch scheme hub
            autoLayout lr 140 70
            properties {
                "moment" "Both run, March to June"
            }
        }

        systemLandscape Target {
            title "${scope}: ${moment}"
            include core scheme hub fraud
            autoLayout lr 140 70
            properties {
                "moment" "From July"
            }
        }

        systemLandscape Retiring {
            title "${scope}: what goes when the hub is live"
            include core batch scheme hub
            autoLayout lr 140 70
            properties {
                "c4studio.highlight" "tag:Retiring, tag:Retiring line"
            }
        }

        theme "notation.theme.json"
    }
}
