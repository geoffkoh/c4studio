workspace "Acme Shop" "How Acme sells online" {

    !docs docs
    !adrs decisions

    properties {
        "c4studio.publish.template" "architecture-portal"
    }

    model {
        customer = person "Customer" "Someone buying from Acme"
        payments = softwareSystem "Payment Provider" "Takes card payments" {
            tags "External"
        }
        email = softwareSystem "Email Service" "Sends order confirmations" {
            tags "External"
        }

        shop = softwareSystem "Acme Shop" "Lets customers browse and order products" {
            web = container "Web App" "Product pages and checkout" "React"
            api = container "Orders API" "Takes and tracks orders" "Python" {
                properties {
                    "c4studio.badges" "ASM-001"
                }
            }
            db = container "Orders Database" "Orders, customers and stock" "PostgreSQL" {
                tags "Database"
            }
        }

        customer -> web "Browses and orders using" "HTTPS"
        web -> api "Places orders through" "JSON over HTTPS"
        api -> db "Reads and writes" "SQL"
        api -> payments "Takes payment through" "HTTPS" {
            properties {
                "c4studio.badges" "RSK-001"
            }
        }
        api -> email "Sends confirmations through" "SMTP"

        live = deploymentEnvironment "Live" {
            deploymentNode "Cluster" "Runs the shop's applications" "Kubernetes" {
                webInstance = containerInstance web
                apiInstance = containerInstance api
            }
            deploymentNode "Database server" "Keeps the shop's data" "Amazon RDS" {
                dbInstance = containerInstance db
            }
        }
    }

    views {
        systemContext shop "Context" "The shop and what it depends on" {
            include *
            autoLayout lr
        }

        container shop "Containers" "What runs inside the shop" {
            include *
            autoLayout lr
        }

        dynamic shop "Checkout" "From the basket to a paid order" {
            customer -> web "Confirms the basket"
            web -> api "Places the order"
            api -> payments "Takes the payment"
            api -> db "Saves the paid order"
            api -> email "Sends the confirmation"
            autoLayout lr
        }

        deployment shop live "Deployment" "Where the shop runs" {
            include *
            autoLayout lr
        }

        styles {
            element "Person" {
                shape Person
                background #08427b
                color #ffffff
            }
            element "Software System" {
                background #1168bd
                color #ffffff
            }
            element "Container" {
                background #438dd5
                color #ffffff
            }
            element "Database" {
                shape Cylinder
            }
            element "External" {
                background #6b7280
            }
        }
    }
}
