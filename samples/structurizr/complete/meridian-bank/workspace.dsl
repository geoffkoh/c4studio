workspace "Meridian Bank" "A retail bank's estate, from opening an account to reporting to the regulator" {
    !docs docs
    !adrs adrs

    // The showcase for the architecture-portal publish template: a
    // fictional retail bank with a four-level capability map, data
    // concepts, requirements, decisions and documentation.
    // `c4 publish workspace.dsl` picks the template up from the property
    // below; capabilities.yaml, data-concepts.yaml, requirements/, adrs/
    // and docs/ sit beside this file.
    properties {
        "c4studio.publish.template" "architecture-portal"
    }

    model {
        customer = person "Retail Customer" "Banks with Meridian in the app, online and in branch"
        colleague = person "Branch Colleague" "Opens accounts and helps customers in branch"
        agent = person "Contact Centre Agent" "Helps customers by phone and chat"
        analyst = person "Fraud Analyst" "Investigates fraud alerts and sanctions hits"

        group "Meridian Bank" {
            digital = softwareSystem "Digital Banking" "The mobile app and online banking" {
                perspectives {
                    Resilience "Back within 2 hours: branches and the contact centre carry customers meanwhile" "Tier 2"
                }
                mobile = container "Mobile App" "Everyday banking on iOS and Android" "Swift, Kotlin" "Mobile" {
                    properties {
                        "capability" "Self-service banking, Channel payments"
                    }
                }
                web = container "Online Banking" "Everyday banking in the browser" "React, TypeScript" "Web" {
                    properties {
                        "capability" "Self-service banking, Channel payments"
                    }
                }
                digitalApi = container "Digital API" "One API for the app and the web: sessions, consent and orchestration" "Kotlin, Spring Boot"
                notify = container "Notification Service" "Push, SMS and email alerts" "Go" {
                    properties {
                        "capability" "Customer notifications"
                    }
                }
            }

            onboarding = softwareSystem "Customer Onboarding" "Turns applicants into customers" {
                perspectives {
                    Resilience "Back within 4 hours: applications wait, nothing is lost" "Tier 2"
                }
                onboardingApi = container "Onboarding API" "Takes applications to open an account" "Java, Quarkus" {
                    properties {
                        "capability" "Account opening"
                    }
                }
                kyc = container "KYC Orchestrator" "Runs identity, address and sanctions checks" "Java, Camunda" {
                    properties {
                        "capability" "kyc"
                    }
                }
                applications = container "Applications Store" "In-flight applications and their evidence" "PostgreSQL" "Database"
            }

            core = softwareSystem "Core Banking" "Accounts, balances and the bank's ledger" {
                perspectives {
                    Resilience "Back within 15 minutes: the book of record, an important business service" "Tier 1"
                }
                accountsApi = container "Accounts API" "Accounts, balances and transaction history" "Java, Spring Boot" {
                    properties {
                        "capability" "Current accounts, Savings accounts"
                    }
                }
                ledger = container "Ledger" "Posts every movement of money as it happens" "Java, Kafka Streams" {
                    properties {
                        "capability" "Real-time posting"
                    }
                }
                ledgerDb = container "Ledger Database" "Accounts, postings and balances" "Oracle 19c" "Database" {
                    properties {
                        "data.owns" "Account, Transaction"
                    }
                }
                endOfDay = container "End-of-Day Batch" "Interest, fees and statements" "Java, Spring Batch" {
                    properties {
                        "capability" "Interest and fees, Statements"
                    }
                }
            }

            payments = softwareSystem "Payments Hub" "Sends and receives every payment" {
                perspectives {
                    Resilience "Back within 15 minutes: payments are an important business service" "Tier 1"
                }
                paymentsApi = container "Payments API" "Takes payment instructions from every channel" "Kotlin, Spring Boot" {
                    properties {
                        "capability" "pay.validate"
                    }
                }
                orchestrator = container "Payment Orchestrator" "Validates, screens and routes each payment" "Kotlin, Axon" {
                    validation = component "Payment Validation" "Checks format, limits and available funds" "Kotlin" {
                        properties {
                            "capability" "pay.validate"
                        }
                    }
                    screening = component "Screening Client" "Asks for fraud and sanctions checks before money leaves" "Kotlin" {
                        properties {
                            "capability" "Payment screening"
                        }
                    }
                    router = component "Payment Router" "Chooses the scheme for each payment" "Kotlin" {
                        properties {
                            "capability" "Payment routing"
                        }
                    }
                    instantAdapter = component "Instant Payments Adapter" "Speaks the instant scheme's ISO 20022 messages" "Kotlin" {
                        properties {
                            "capability" "Instant payments"
                        }
                    }
                    validation -> screening "Hands valid payments to" "In-process" {
                        properties {
                            "data" "Payment"
                        }
                    }
                    screening -> router "Passes cleared payments to" "In-process" {
                        properties {
                            "data" "Payment"
                        }
                    }
                    router -> instantAdapter "Routes instant payments to" "In-process" {
                        properties {
                            "data" "Payment"
                        }
                    }
                }
                paymentsDb = container "Payments Database" "Every payment and its state" "PostgreSQL" "Database" {
                    properties {
                        "data.owns" "Payment"
                    }
                }
            }

            cards = softwareSystem "Card Platform" "Issues debit cards and authorises card payments" {
                perspectives {
                    Resilience "Back within 15 minutes: a card authorisation cannot wait" "Tier 1"
                }
                cardAuth = container "Authorisation Service" "Approves or declines each card payment in milliseconds" "Java, Vert.x" {
                    properties {
                        "capability" "Card authorisation"
                    }
                }
                cardManagement = container "Card Management" "Issues, freezes and replaces cards" "Java, Spring Boot" {
                    properties {
                        "capability" "Card lifecycle"
                    }
                }
                tokenVault = container "Token Vault" "Card numbers, tokenised, behind a hardware security module" "Thales HSM" "Database" {
                    properties {
                        "capability" "Card data protection"
                        "data.owns" "Card"
                    }
                }
            }

            lending = softwareSystem "Lending" "Personal loans, from application to the last repayment" {
                perspectives {
                    Resilience "Back within a day: no customer is stranded without it" "Tier 3"
                }
                origination = container "Loan Origination" "Takes loan applications and offers loans" "Python, FastAPI" {
                    properties {
                        "capability" "Loan applications"
                        "data.owns" "Loan Application"
                    }
                }
                decisioning = container "Credit Decision Engine" "Scores applications and checks affordability" "Python, scikit-learn" {
                    properties {
                        "capability" "Credit scoring, Affordability assessment"
                    }
                }
                servicing = container "Loan Servicing" "Schedules and collects repayments" "Java, Spring Boot" {
                    properties {
                        "capability" "Repayments"
                        "data.owns" "Loan"
                    }
                }
            }

            fincrime = softwareSystem "Financial Crime" "Fraud detection, sanctions screening and investigations" {
                perspectives {
                    Resilience "Back within 15 minutes: payments stop without screening" "Tier 1"
                }
                fraudEngine = container "Fraud Engine" "Scores payments and card transactions in real time" "Python, Apache Flink" {
                    properties {
                        "capability" "Payment fraud scoring, Card fraud scoring"
                    }
                }
                sanctions = container "Sanctions Screening" "Screens names against sanctions lists" "Java" {
                    properties {
                        "capability" "Sanctions screening"
                    }
                }
                cases = container "Case Manager" "Where analysts work alerts through to a decision" "React, Node.js" {
                    properties {
                        "capability" "Investigations"
                        "data.owns" "Fraud Alert, Sanctions Hit"
                    }
                }
            }

            hub = softwareSystem "Customer Hub" "One view of each customer, for colleagues" {
                perspectives {
                    Resilience "Back within 2 hours: colleagues fall back to the core systems' own screens" "Tier 2"
                }
                desktop = container "Colleague Desktop" "What branch and contact-centre colleagues work in" "React, TypeScript" "Web" {
                    properties {
                        "capability" "Assisted service"
                    }
                }
                customer360 = container "Customer 360" "The golden record of each customer" "Java, Spring Boot" {
                    properties {
                        "capability" "Customer records"
                        "data.owns" "Customer"
                    }
                }
            }

            dataPlatform = softwareSystem "Data Platform" "Analytics and regulatory reporting" {
                perspectives {
                    Resilience "Back within a day: regulatory returns have days of slack" "Tier 3"
                }
                lakehouse = container "Lakehouse" "Every system's data, with its history" "Databricks, Delta Lake" "Database" {
                    properties {
                        "capability" "Analytics platform"
                    }
                }
                regReporting = container "Regulatory Reporting" "Builds and files returns" "Python, dbt" {
                    properties {
                        "capability" "Prudential reporting"
                        "data.owns" "Regulatory Return"
                    }
                }
            }

            openBanking = softwareSystem "Open Banking Gateway" "Accounts and payments for licensed third parties, with the customer's consent" {
                perspectives {
                    Resilience "Back within 2 hours: the regulator allows short outages, reported" "Tier 2"
                }
                properties {
                    "capability" "Open banking payments"
                }
            }
        }

        scheme = softwareSystem "Instant Payments Scheme" "The national real-time payment scheme" "External"
        cardScheme = softwareSystem "Card Scheme" "The card network that routes card payments" "External"
        bureau = softwareSystem "Credit Bureau" "Credit histories and scores" "External" {
            properties {
                "data.owns" "Credit Report"
            }
        }
        idv = softwareSystem "Identity Verification" "Document and biometric checks, as a service" "External" {
            properties {
                "capability" "Document verification, Biometric matching"
            }
        }
        tpp = softwareSystem "Third-Party Providers" "Licensed fintechs using open banking" "External"
        regulator = softwareSystem "Regulator Gateway" "Where the bank files its returns" "External"

        # Channels
        customer -> mobile "Banks with" "iOS, Android"
        customer -> web "Banks with" "HTTPS"
        mobile -> digitalApi "Makes API calls to" "JSON/HTTPS" {
            properties {
                "data" "Account, Transaction, Payment"
            }
        }
        web -> digitalApi "Makes API calls to" "JSON/HTTPS" {
            properties {
                "data" "Account, Transaction, Payment"
            }
        }
        digitalApi -> accountsApi "Reads accounts and balances from" "JSON/HTTPS" {
            properties {
                "data" "Account, Transaction"
            }
        }
        digitalApi -> paymentsApi "Sends payment instructions to" "JSON/HTTPS" {
            properties {
                "data" "Payment"
            }
        }
        digitalApi -> onboardingApi "Submits account applications to" "JSON/HTTPS" {
            properties {
                "data" "Customer"
            }
        }
        digitalApi -> origination "Submits loan applications to" "JSON/HTTPS" {
            properties {
                "data" "Loan Application"
            }
        }
        digitalApi -> cardManagement "Freezes and replaces cards through" "JSON/HTTPS" {
            properties {
                "data" "Card"
            }
        }
        notify -> customer "Sends alerts to" "APNs, FCM, SMS"

        # Onboarding
        onboardingApi -> kyc "Starts checks with" "Kafka" {
            properties {
                "data" "Customer"
            }
        }
        onboardingApi -> applications "Stores applications in" "JDBC" {
            properties {
                "data" "Customer"
            }
        }
        kyc -> idv "Verifies identity with" "JSON/HTTPS" {
            properties {
                "data" "Customer"
            }
        }
        kyc -> sanctions "Screens new customers with" "gRPC" {
            properties {
                "data" "Customer"
            }
        }
        onboardingApi -> customer360 "Registers new customers with" "Kafka" {
            properties {
                "data" "Customer"
            }
        }
        onboardingApi -> accountsApi "Opens the first account through" "JSON/HTTPS" {
            properties {
                "data" "Account"
            }
        }

        # Core banking
        accountsApi -> ledgerDb "Reads and updates accounts in" "JDBC" {
            properties {
                "data" "Account, Transaction"
            }
        }
        ledger -> ledgerDb "Posts to" "JDBC" {
            properties {
                "data" "Transaction"
            }
        }
        ledger -> notify "Publishes postings to" "Kafka" {
            properties {
                "data" "Transaction"
            }
        }
        endOfDay -> ledgerDb "Applies interest and fees to" "JDBC" {
            properties {
                "data" "Account, Transaction"
            }
        }

        # Payments
        paymentsApi -> validation "Passes instructions to" "Kafka" {
            properties {
                "data" "Payment"
            }
        }
        validation -> accountsApi "Checks available funds with" "JSON/HTTPS" {
            properties {
                "data" "Account"
            }
        }
        screening -> fraudEngine "Asks for a fraud score from" "gRPC" {
            properties {
                "data" "Payment"
            }
        }
        screening -> sanctions "Screens payees with" "gRPC" {
            properties {
                "data" "Payment"
            }
        }
        router -> paymentsDb "Records payment states in" "JDBC" {
            properties {
                "data" "Payment"
            }
        }
        router -> ledger "Posts payments to" "Kafka" {
            properties {
                "data" "Transaction"
            }
        }
        instantAdapter -> scheme "Sends and receives payments through" "ISO 20022" {
            properties {
                "data" "Payment"
            }
        }

        # Cards
        cardScheme -> cardAuth "Asks for authorisation from" "ISO 8583" {
            properties {
                "data" "Card, Transaction"
            }
        }
        cardAuth -> tokenVault "Detokenises card numbers with" "PKCS#11" {
            properties {
                "data" "Card"
            }
        }
        cardAuth -> fraudEngine "Asks for a fraud score from" "gRPC" {
            properties {
                "data" "Transaction"
            }
        }
        cardAuth -> ledger "Posts card payments to" "Kafka" {
            properties {
                "data" "Transaction"
            }
        }
        cardManagement -> tokenVault "Stores card numbers in" "PKCS#11" {
            properties {
                "data" "Card"
            }
        }

        # Lending
        origination -> decisioning "Asks for a decision from" "JSON/HTTPS" {
            properties {
                "data" "Loan Application"
            }
        }
        decisioning -> bureau "Requests credit reports from" "JSON/HTTPS" {
            properties {
                "data" "Credit Report"
            }
        }
        origination -> servicing "Hands approved loans to" "Kafka" {
            properties {
                "data" "Loan"
            }
        }
        servicing -> ledger "Posts drawdowns and repayments to" "Kafka" {
            properties {
                "data" "Transaction"
            }
        }

        # Financial crime
        fraudEngine -> cases "Raises alerts in" "Kafka" {
            properties {
                "data" "Fraud Alert"
            }
        }
        sanctions -> cases "Raises hits in" "Kafka" {
            properties {
                "data" "Sanctions Hit"
            }
        }
        analyst -> cases "Investigates alerts in" "HTTPS"

        # Colleagues
        colleague -> desktop "Serves customers with" "HTTPS"
        agent -> desktop "Serves customers with" "HTTPS"
        desktop -> customer360 "Reads customers from" "JSON/HTTPS" {
            properties {
                "data" "Customer"
            }
        }
        desktop -> accountsApi "Reads accounts and transactions from" "JSON/HTTPS" {
            properties {
                "data" "Account, Transaction"
            }
        }

        # Open banking
        tpp -> openBanking "Reads accounts and starts payments through" "Open Banking API, OAuth 2"
        openBanking -> accountsApi "Reads accounts from" "JSON/HTTPS" {
            properties {
                "data" "Account, Transaction"
            }
        }
        openBanking -> paymentsApi "Starts payments with" "JSON/HTTPS" {
            properties {
                "data" "Payment"
            }
        }

        # Data
        ledgerDb -> lakehouse "Is copied to" "CDC, Kafka" {
            properties {
                "data" "Account, Transaction"
            }
        }
        paymentsDb -> lakehouse "Is copied to" "CDC, Kafka" {
            properties {
                "data" "Payment"
            }
        }
        customer360 -> lakehouse "Is copied to" "CDC, Kafka" {
            properties {
                "data" "Customer"
            }
        }
        servicing -> lakehouse "Is copied to" "CDC, Kafka" {
            properties {
                "data" "Loan"
            }
        }
        lakehouse -> regReporting "Feeds" "Spark SQL" {
            properties {
                "data" "Account, Transaction, Loan"
            }
        }
        lakehouse -> fraudEngine "Feeds training data to" "Parquet" {
            properties {
                "data" "Transaction"
            }
        }
        regReporting -> regulator "Files returns with" "XBRL over HTTPS" {
            properties {
                "data" "Regulatory Return"
            }
        }

        production = deploymentEnvironment "Production" {
            deploymentNode "Customer device" "A customer's phone" "iOS, Android" {
                containerInstance mobile
            }
            deploymentNode "Meridian Cloud" "The bank's cloud estate" "AWS eu-west-2" {
                deploymentNode "Application cluster" "Stateless services" "Amazon EKS, Kubernetes 1.31" {
                    containerInstance digitalApi
                    containerInstance paymentsApi
                    containerInstance orchestrator
                    containerInstance cardAuth
                    containerInstance fraudEngine
                    containerInstance sanctions
                }
                deploymentNode "Managed databases" "Payments state" "Amazon RDS, PostgreSQL 16" {
                    containerInstance paymentsDb
                }
            }
            deploymentNode "Meridian Data Centre" "The bank's own data centre" "On premises" {
                deploymentNode "Core cluster" "The ledger and its API" "Red Hat Enterprise Linux 9" {
                    containerInstance ledger
                    containerInstance accountsApi
                }
                deploymentNode "Database machine" "The ledger's database" "Oracle Exadata" {
                    containerInstance ledgerDb
                }
                deploymentNode "Hardware security modules" "Card keys and card numbers" "Thales payShield" {
                    containerInstance tokenVault
                }
            }
        }
    }

    views {
        systemLandscape "Landscape" "Meridian Bank's estate" {
            include *
        }
        systemContext payments "PaymentsContext" "The Payments Hub and what it talks to" {
            include *
        }
        systemContext cards "CardsContext" "The Card Platform and what it talks to" {
            include *
        }
        container digital "DigitalContainers" "Inside Digital Banking" {
            include *
        }
        container core "CoreContainers" "Inside Core Banking" {
            include *
        }
        container payments "PaymentsContainers" "Inside the Payments Hub" {
            include *
        }
        container cards "CardContainers" "Inside the Card Platform" {
            include *
        }
        container lending "LendingContainers" "Inside Lending" {
            include *
        }
        container fincrime "FinancialCrimeContainers" "Inside Financial Crime" {
            include *
        }
        component orchestrator "OrchestratorComponents" "Inside the Payment Orchestrator" {
            include *
        }
        dynamic payments "InstantPayment" "An instant payment, from tap to scheme" {
            customer -> mobile "Pays a friend"
            mobile -> digitalApi "Sends the payment"
            digitalApi -> paymentsApi "Submits the instruction"
            paymentsApi -> validation "Passes it on"
            validation -> accountsApi "Checks available funds"
            validation -> screening "Hands over the valid payment"
            screening -> fraudEngine "Asks for a fraud score"
            screening -> sanctions "Screens the payee"
            screening -> router "Passes the cleared payment"
            router -> instantAdapter "Routes it to the instant scheme"
            instantAdapter -> scheme "Sends the payment"
            router -> ledger "Posts the debit"
            properties {
                "c4studio.publish.dataFlow" "true"
            }
        }
        dynamic cards "CardPayment" "A card payment, from tap to notification" {
            cardScheme -> cardAuth "Asks to authorise a tap"
            cardAuth -> tokenVault "Detokenises the card number"
            cardAuth -> fraudEngine "Scores the transaction"
            cardAuth -> ledger "Posts the payment"
            ledger -> notify "Publishes the posting"
            notify -> customer "Sends a push notification"
            properties {
                "c4studio.publish.dataFlow" "true"
            }
        }
        dynamic lending "LoanApplication" "Applying for a personal loan" {
            customer -> mobile "Applies for a loan"
            mobile -> digitalApi "Sends the application"
            digitalApi -> origination "Submits the application"
            origination -> decisioning "Asks for a decision"
            decisioning -> bureau "Requests a credit report"
            origination -> servicing "Hands over the approved loan"
            servicing -> ledger "Posts the drawdown"
        }
        deployment * production "Production" "Where the payment, card and ledger paths run" {
            include *
        }
        styles {
            element "Person" {
                shape Person
            }
            element "Database" {
                shape Cylinder
            }
            element "Mobile" {
                shape MobileDevicePortrait
            }
            element "Web" {
                shape WebBrowser
            }
            element "External" {
                background #8a8f98
            }
            // Shown when the Resilience perspective is: how soon each
            // system must be back after an outage.
            element "Perspective:Resilience[value==Tier 1]" {
                background #b91c1c
                color #ffffff
            }
            element "Perspective:Resilience[value==Tier 2]" {
                background #d97706
                color #ffffff
            }
            element "Perspective:Resilience[value==Tier 3]" {
                background #15803d
                color #ffffff
            }
        }
    }
}
