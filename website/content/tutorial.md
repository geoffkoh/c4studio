# Structurizr tutorial

This page teaches the Structurizr DSL from nothing, one step at a time. By the end you will have modelled a small online shop at three levels of detail, styled it, and mapped it onto the servers that run it. No prior knowledge of Structurizr or C4 is assumed.

Keep the Studio open while you read: save each step into a file and watch the diagram change.

```bash
c4 new workspace.dsl     # a starting file, if you want one
c4 webapp workspace.dsl  # opens the Studio in your browser
```

## The idea in two minutes

**The C4 model** describes software at four levels of zoom, the way a map does:

| Level | Shows | Answers |
| --- | --- | --- |
| 1. System context | Your system as one box, the people who use it, and the other systems it talks to | What is this, and who and what does it depend on? |
| 2. Containers | The applications and data stores inside your system: a web app, an API, a database | What are the moving parts, and how do they talk? |
| 3. Components | The major building blocks inside one container | How is this one application organised? |
| 4. Code | Classes and functions | Usually left to the IDE |

A **deployment** diagram sits beside these and shows where each container runs: which servers, clusters and networks.

**Structurizr** is a way of writing a C4 model as text, in a small language called the **DSL**. You describe your architecture **once**, as a *model*, and then declare which *views* (diagrams) to draw from it. Change a name in the model and every diagram that shows it changes too. Because it is text, it lives in git next to your code and is reviewed like code.

c4studio reads this DSL. The same file also works in Structurizr's own tools.

## Step 1: a workspace, a person and a system

Every file is one `workspace`. Inside it, the `model` says what exists, and `views` says what to draw.

```dsl
workspace "Acme Shop" "How Acme sells online" {

    model {
        customer = person "Customer" "Someone buying from Acme"
        shop = softwareSystem "Acme Shop" "Lets customers browse and order products"
    }

    views {
        systemContext shop "Context" {
            include *
            autoLayout
        }
    }
}
```

Reading it line by line:

- `customer = person "Customer" "..."` declares a **person** named "Customer" with a description. `customer` is an **identifier**: a short name you use to refer to this element elsewhere in the file. Names in quotes are what the diagram shows.
- `softwareSystem` declares a **software system**: something that delivers value to its users, usually owned by one team.
- `systemContext shop "Context"` declares a **system context view** of `shop`, with the key `Context`. A view's key identifies it; give every view one.
- `include *` means "draw everything that is relevant to this view", here the system and anything connected to it.
- `autoLayout` arranges the boxes for you. Leave it in while you learn; in the Studio you can drag boxes afterwards and the positions are remembered.

## Step 2: relationships

A diagram of unconnected boxes says little. A **relationship** is an arrow, written `source -> destination "what it does" "how"`:

```dsl
workspace "Acme Shop" "How Acme sells online" {

    model {
        customer = person "Customer" "Someone buying from Acme"
        shop = softwareSystem "Acme Shop" "Lets customers browse and order products"
        payments = softwareSystem "Payment Provider" "Takes card payments" {
            tags "External"
        }
        email = softwareSystem "Email Service" "Sends order confirmations" {
            tags "External"
        }

        customer -> shop "Browses and orders using"
        shop -> payments "Takes payment through" "HTTPS"
        shop -> email "Sends confirmations through" "SMTP"
        email -> customer "Emails"
    }

    views {
        systemContext shop "Context" {
            include *
            autoLayout lr
        }
    }
}
```

- The text after the arrow is the label. Write it as a verb phrase, so the arrow reads as a sentence: *Customer browses and orders using Acme Shop*.
- The optional second string is the **technology**: a protocol, a product, a format.
- `tags "External"` labels an element. Tags do nothing by themselves; styles use them (step 5) to colour elements, and the legend lists them.
- `autoLayout lr` lays the diagram out left to right. The other directions are `tb` (the default), `bt` and `rl`.

## Step 3: containers

Zoom in. A **container** is something that runs or stores data on its own: a web application, an API, a database, a queue. Containers are declared *inside* their system, between braces:

```dsl
workspace "Acme Shop" "How Acme sells online" {

    model {
        customer = person "Customer" "Someone buying from Acme"
        payments = softwareSystem "Payment Provider" "Takes card payments" {
            tags "External"
        }

        shop = softwareSystem "Acme Shop" "Lets customers browse and order products" {
            web = container "Web App" "Product pages and checkout" "React"
            api = container "Orders API" "Takes and tracks orders" "Python"
            db = container "Orders Database" "Orders, customers and stock" "PostgreSQL" {
                tags "Database"
            }
        }

        customer -> web "Browses and orders using" "HTTPS"
        web -> api "Places orders through" "JSON over HTTPS"
        api -> db "Reads and writes" "SQL"
        api -> payments "Takes payment through" "HTTPS"
    }

    views {
        systemContext shop "Context" {
            include *
            autoLayout lr
        }

        container shop "Containers" {
            include *
            autoLayout lr
        }
    }
}
```

The third string of a container is its technology. Notice what happened to the context view: the customer now talks to `web`, not to `shop`, yet the context diagram still shows an arrow from Customer to Acme Shop. Structurizr **lifts** relationships to whatever is visible, so you describe each connection once, at the most detailed level you know, and every view above it stays correct.

In the Studio, double-click Acme Shop on the context diagram to drill into its containers.

## Step 4: components

Zoom in once more, into one container. A **component** is a major building block inside it: a controller, a service, a repository.

```dsl
// in: model
shop = softwareSystem "Acme Shop" {
    web = container "Web App" "Product pages and checkout" "React"
    api = container "Orders API" "Takes and tracks orders" "Python" {
        orders = component "Orders Controller" "The HTTP endpoints for orders" "FastAPI"
        pricing = component "Pricing" "Works out totals, tax and discounts" "Python"
        store = component "Order Store" "Saves and loads orders" "SQLAlchemy"
    }
    db = container "Orders Database" "Orders and stock" "PostgreSQL"
}
web -> orders "Places orders through" "JSON over HTTPS"
orders -> pricing "Prices the basket with"
orders -> store "Saves orders with"
store -> db "Reads and writes" "SQL"
```

Add a component view for the API inside `views`:

```dsl
// in: views
component api "Components" {
    include *
    autoLayout lr
}
```

Most teams stop at containers, and draw components only for the containers that are hard to understand. That is fine: model only the detail that someone will read.

## Step 5: styles

By default every box is grey. **Styles** colour elements by tag. Every element automatically carries a tag for its type (`Person`, `Software System`, `Container`, `Component`), and you add your own with `tags`.

```dsl
// in: views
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
        background #999999
    }
    relationship "Relationship" {
        dashed false
    }
}
```

When several styles match an element, they apply in the order of its tags: `Element`, then its type, then the tags you gave it. For any property two of them set, the later tag wins, so the `Database` container above is blue (from `Container`) and a cylinder (from `Database`), and a background set on `Database` would beat the blue. Shapes include `Box`, `RoundedBox`, `Cylinder`, `Person`, `Hexagon`, `Folder`, `WebBrowser` and `MobileDevicePortrait`; the [DSL reference](dsl-reference.html#6-styles) lists them all.

A one-line shortcut gives you the standard C4 colours instead: `theme default` inside `views`.

## Step 6: deployment

The views so far describe *what* the software is. A **deployment** view shows *where* it runs. You describe an environment as nested **deployment nodes** (a cloud region, a cluster, a server) and place **instances** of your containers in them:

```dsl
workspace "Acme Shop" {

    model {
        shop = softwareSystem "Acme Shop" {
            web = container "Web App" "" "React"
            api = container "Orders API" "" "Python"
            db = container "Orders Database" "" "PostgreSQL"
        }
        web -> api "Places orders through" "HTTPS"
        api -> db "Reads and writes" "SQL"

        live = deploymentEnvironment "Live" {
            deploymentNode "Cloud" "" "AWS" {
                deploymentNode "eu-west-1" "" "AWS region" {
                    cdn = infrastructureNode "CDN" "Serves the web app" "CloudFront"
                    deploymentNode "Cluster" "" "Kubernetes" {
                        webInstance = containerInstance web
                        apiInstance = containerInstance api
                    }
                    deploymentNode "Database server" "" "Amazon RDS" {
                        dbInstance = containerInstance db
                    }
                }
            }
            cdn -> webInstance "Forwards requests to"
        }
    }

    views {
        deployment shop live "Deployment" {
            include *
            autoLayout lr
        }
    }
}
```

- `deploymentEnvironment "Live"` groups everything that runs in one environment. Declare `Staging` the same way to draw it separately.
- `deploymentNode` nests as deep as your infrastructure does.
- `containerInstance web` says "a copy of the Web App container runs here". Relationships between containers are copied onto their instances, so you do not write them again.
- `infrastructureNode` is something in the environment that is not one of your containers: a load balancer, a firewall, a DNS zone.

Deployment diagrams with many nested nodes and long labels often read better with c4studio's second layout engine, ELK. See [Layout engine](extensions.html#layout-engine-c4studiolayoutengine).

## Step 7: a flow

A **dynamic view** tells one story across the boxes you already have, as numbered steps:

```dsl
// in: views
dynamic s "Checkout" "From the basket to a paid order" {
    u -> web "Confirms the basket"
    web -> api "Places the order"
    autoLayout lr
}
```

In your shop, write `shop` and `customer` where this has `s` and `u`. Each step needs a relationship between the same two elements in the model. On a published site, a player steps through the numbers.

## Step 8: check it, and share it

```bash
c4 check workspace.dsl     # does the file parse? Points at the line if not
c4 lint workspace.dsl      # is it a good model? Missing descriptions, orphans, ...
c4 render workspace.dsl -o diagrams/     # one SVG per view
c4 publish workspace.dsl -o site/        # a small website of every view
```

`c4 lint` is how you keep a model honest over time, and it can check your own house rules too, such as "every database has an owner". See [Linting and model rules](linting.html).

## Mistakes everyone makes once

- **Forgetting the view.** An element in the model appears on no diagram until a view includes it. `include *` is the easy answer.
- **Reusing an identifier.** Each identifier must name one element. Structurizr's own tools reject a file with two `api = ...` lines, and a relationship to `api` cannot know which you meant, so keep them unique.
- **Arrows in both directions.** Draw the direction the request goes, not the direction the data flows back. One arrow per interaction keeps diagrams readable.
- **Too much on one view.** If a diagram needs a scroll bar, split it: one container view per system, a component view only where it helps.
- **Labels that are nouns.** "Orders" says less than "Places orders through".

## Where next

- [Publishing tutorial](tutorial-publishing.html): add documents, decisions and records to this shop, and publish it as a website. [Here it is, finished](example-shop/index.html).
- [CALM tutorial](tutorial-calm.html): the same shop in FINOS CALM.
- [Your own notation](notation.html): badges, zones, shapes and signs beyond the standard styles.
- [DSL reference](dsl-reference.html): every construct in the language, with examples.
- [Custom properties](extensions.html): what c4studio adds, such as per-boundary layout and the ELK layout engine.
- [Linting and model rules](linting.html): checking a model against your standards.
- [The Studio](studio.html): arranging, exploring and editing diagrams.
