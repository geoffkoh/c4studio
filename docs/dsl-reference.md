# Structurizr DSL, as c4studio speaks it

**This is the authoring reference: read it and you can write DSL for
c4studio.** It covers every construct c4studio accepts, what each one
does, the extensions c4studio adds, and the things it reads but ignores.
New to Structurizr? Start with the
[Structurizr tutorial](../website/content/tutorial.md).
[Keyword coverage](dsl-support.md) lists every keyword in Structurizr's
own language reference and what c4studio does with it.

Every example on this page is checked automatically against c4studio's
parser, so each one is known to work. An example that begins with
`workspace` is a whole file. One that starts with `// in: model` or
`// in: views` is a fragment to paste inside that block.

---

## 0. The model, in one picture

Everything below writes into one structure. Knowing its shape explains
why the keywords nest the way they do:

```
Workspace
├── model
│   ├── people, software systems, custom elements
│   │   └── containers
│   │       └── components
│   ├── relationships (between any two elements)
│   └── deployment environments
│       └── deployment nodes (nesting)
│           ├── infrastructure nodes
│           └── container / software system instances
└── views
    ├── one block per diagram
    └── configuration: styles, themes, terminology
```

The **model** is the truth; a **view** is a window onto part of it. An
element is declared once and appears in as many views as you like, which
is why views mostly say what to *include* rather than what to draw.

Python users can read the same model through the
[Python API](../website/content/python-api.md).

---

## 1. The shape of a file

```dsl
workspace "Name" "Description" {

    model {
        // people, software systems, containers, components,
        // relationships, deployment environments
    }

    views {
        // one block per diagram, then styles / themes / terminology
    }
}
```

- `workspace`, `model` and `views` are the only top-level blocks. Both
  arguments to `workspace` are optional: `workspace {` parses.
- **Layout is not syntax.** Positions are not written in the DSL; they live
  in a `*.layout.json` file beside the workspace, kept out of git (§11).

### Tokens and quoting

| Rule | Detail |
| --- | --- |
| Strings | Double quotes. A value containing a space **must** be quoted. `\"` is a quote inside a string and `\n` a line break. A string whose closing quote is missing ends with its line, and is reported. |
| Multi-line strings | A `"""` text block — see below. Its line breaks are kept; nothing in it is DSL. |
| Bare words | Unquoted words work where a value has no spaces: `tags Database`, `shape Cylinder`, `autoLayout lr`. So do web addresses: `url https://example.com`. |
| Comments | `//` to end of line, `#` to end of line **only when nothing but whitespace precedes it** (mid-line, `#` starts a colour), and `/* … */` blocks. |
| Colours | `#rrggbb` or `#rgb`. |
| Statements | One per line. A newline ends a statement; there are no semicolons. A `\` ending a line joins the next one on, without that line's indentation. |
| Keywords | Case-insensitive (`softwareSystem` = `softwaresystem`), and conventionally camelCase. |
| Identifiers | `alias = element …`, then referenced by that alias. Letters, digits, `_` and `-`, starting with a letter or `_`. Case-sensitive. Optional: an element with no alias simply cannot be referenced. Flat by default: every alias is one name for the whole file; `!identifiers hierarchical` scopes them under their parent — see below. |

### Multi-line values

A text block opens with `"""` at the end of a line and closes at the next
line that ends with `"""`. Each line loses as much leading whitespace as
the first line inside the block has, so it can be indented with the code
around it. Use one for a long `description` or a property holding
Markdown; the value is the text, line breaks and all — Markdown in it is
not rendered by the parser.

```dsl
// in: model
api = softwareSystem "Orders" {
    description """
        Takes orders from every channel.
        Owns the order lifecycle up to dispatch.
        """
    properties {
        "owner" "team-payments"
        "runbook" """
            ## Restart

            1. Drain traffic: `kubectl scale deploy/api --replicas=0`
            2. Check the **dead-letter** queue first
            """
        "notes" "One long line, wrapped in the source \
                 with a trailing backslash"
    }
}
```

- Text before the closing `"""` on its own line is dropped, as
  structurizr-java drops it — put the marker on a line by itself.
- `!const` and `!var` may use the names defined above them, and a `!var`
  given a new value further down keeps the old one up to that line.
- `!const` and `!var` accept a text block as their value too. A
  multi-line constant substituted into the middle of a file shifts the
  line numbers of diagnostics after that point by its extra lines.

### Elements without an alias

An element with no alias gets an id made from its name: `container "Web App"`
is `web_app`. When a name repeats, the first keeps that id and a later one
is prefixed by the id of what holds it, `billing.database`, or by its
environment's name for a deployment node, `Live.server`. The id names the
element's page in a published site and its place in a layout file, so give
an element an alias when either should outlive a rename.

### Hierarchical identifiers

By default every alias is global, so two systems cannot both have a
container called `api`. `!identifiers hierarchical`, in the workspace or
model block, registers each alias under its parent's, as Structurizr does:

```dsl
workspace "Shops" {
    !identifiers hierarchical

    model {
        user = person "User"
        shop = softwareSystem "Shop" {
            api = container "API" {
                repo = component "Repository"
            }
            db = container "Database"
            api -> db "Reads"
        }
        billing = softwareSystem "Billing" {
            api = container "API"
        }
        user -> shop.api "Uses"
        shop.api -> billing.api "Charges"

        live = deploymentEnvironment "Live" {
            web = deploymentNode "Web" {
                containerInstance shop.api
            }
        }
    }

    views {
        container shop {
            include *
        }
        component shop.api {
            include *
        }
    }
}
```

- Outside any element, refer to an element by its full name: `shop.api`,
  `shop.api.repo`. A top-level deployment node is named under its
  environment: `live.web`.
- Inside an element's block a short name is tried against that element and
  each one enclosing it first, so `api -> db` inside `shop` means
  `shop.api -> shop.db`; then against the top level.
- Relationship aliases (`rel = a -> b`) stay global.
- A relationship naming something that does not exist is reported as
  `unknown-identifier`; in hierarchical mode the warning suggests the
  full name when a bare one was meant (`did you mean shop.api?`).

### A minimal, complete file

```dsl
workspace "Bookshop" "Selling books online" {

    model {
        customer = person "Customer" "Buys books"
        shop = softwareSystem "Bookshop" "Sells books" {
            web = container "Web App" "Browsing and checkout" "TypeScript, React"
            api = container "API" "Catalogue and orders" "Python, FastAPI"
            db = container "Database" "Books, orders" "PostgreSQL" {
                tags "Datastore"
            }

            web -> api "Calls" "JSON/HTTPS"
            api -> db "Reads from and writes to" "SQL"
        }

        customer -> web "Browses and buys with"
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

        styles {
            element "Person" {
                shape Person
                background #08427b
                color #ffffff
            }
            element "Datastore" {
                shape Cylinder
            }
        }
    }
}
```

---

## 2. Elements

Every element takes positional arguments, then an optional `{ … }` body.
**Positional order is fixed** — to skip one and set a later one, pass an
empty string.

| Element | Grammar |
| --- | --- |
| Person | `person <name> [description] [tags]` |
| Software system | `softwareSystem <name> [description] [tags]` |
| Container | `container <name> [description] [technology] [tags]` |
| Component | `component <name> [description] [technology] [tags]` |
| Custom element | `element <name> [metadata] [description] [tags]` |

Containers live inside a `softwareSystem` body; components inside a
`container` body. Nothing else nests.

```dsl
// in: model
u = person "User" "Someone with an account" "External"

s = softwareSystem "Platform" "Does the work" {
    api = container "API" "HTTP surface" "Python, FastAPI" "Critical" {
        handler = component "Request Handler" "Routes requests" "FastAPI"
    }
    // Skip description, set technology:
    worker = container "Worker" "" "Python"
}

// A custom element: free metadata instead of a C4 type. Drawn in a
// `custom` view, and in any other view that names it: `include * note`.
note = element "Assumption" "Note" "Traffic doubles at peak"
```

### Element body vocabulary

Valid in the body of any element above (and of deployment nodes and
instances):

```dsl
// in: model
s = softwareSystem "Platform" {
    description "Set here instead of positionally"
    tags "Alpha" "Beta"            // repeatable; also "A,B" splits on commas
    url "https://wiki.example/platform"
    properties {
        "owner" "team-a"
        "repo" "github.com/acme/platform"
    }
    perspectives {
        "Security" "PII encrypted at rest" "High"
    }

    api = container "API" {
        // `technology` is valid on containers and components only; on a
        // software system it is skipped with `unexpected-token`.
        technology "Python, FastAPI"
    }
}
```

- `tags` accepts several arguments on one line, and splits comma-separated
  values, so `tags "A,B"` and `tags "A" "B"` are the same.
- `properties` keys and values are free text; `c4studio.*` keys are read by
  this application (§10). The rest are shown in the Explorer's details
  panel and on each published view page, for elements and relationships
  alike: a multi-line value (a text block, below) is rendered as
  Markdown, a one-line value as written, and a bare `http(s)` URL as a
  link.
- `perspectives` is covered in §9.

### Groups

`group <name> { … }` wraps elements in a named boundary. Groups nest by
writing a path, and appear in the diagram as a dashed boundary. Style it
with `element "Group"` or `element "Group:<name>"`, and the boundary of a
system, container or enterprise with `element "Boundary"`,
`"Boundary:SoftwareSystem"`, `"Boundary:Container"`,
`"Boundary:Enterprise"` or a tag written on the element itself.
`element "Group:<start>*"` is every group whose name or path starts so; that
is c4studio's own, and Structurizr ignores it. A deployment node's boundary
takes its own written tags. Rules for `Element`
and for a kind (`Container`…) do not reach boundaries.

```dsl
// in: model
group "Customer facing" {
    portal = softwareSystem "Portal"
}

s = softwareSystem "Platform" {
    group "Core" {
        api = container "API"
    }
    group "Support/Batch" {          // nested: Support > Batch
        reports = container "Reports"
    }
}
```

> **Gotcha.** A group cannot be given an alias. `g = group "X" { … }` is
> skipped whole with an `unsupported-block` diagnostic, taking its contents
> with it. Write `group "X" { … }`.

### Enterprise

`enterprise <name> { … }` marks the elements inside as internal. It is
deprecated in Structurizr but parses here.

```dsl
// in: model
enterprise "Acme" {
    internal = softwareSystem "Internal System"
}
external = softwareSystem "Partner API"
```

---

## 3. Relationships

```
<source> -> <destination> [description] [technology] [tags]
```

```dsl
// in: model
a = softwareSystem "A"
b = softwareSystem "B"

a -> b "Sends orders to" "JSON/HTTPS" "Async,Critical"

// Inside an element body, `this` is that element:
c = softwareSystem "C" {
    this -> a "Depends on"
}

// An alias lets a directive find it later:
r = a -> b "Also notifies"
```

A relationship may take a body, which accepts **exactly four** keywords —
`tags`, `url`, `properties`, `perspectives`:

```dsl
// in: model
a = softwareSystem "A"
b = softwareSystem "B"
a -> b "Publishes events to" "Kafka" {
    tags "Async"
    url "https://wiki.example/events"
    properties {
        "topic" "orders.v2"
    }
    perspectives {
        "Reliability" "At-least-once delivery" "Medium"
    }
}
```

> **Gotcha.** `description` and `technology` are **not** valid in that body
> — they are positional on the `->` line. Writing them there produces an
> `unknown-relationship-property` diagnostic and is ignored.

### Implied relationships

`!impliedRelationships true` (inside `model`) makes a relationship between
two nested elements imply one between their parents.

```dsl
// in: model
!impliedRelationships true
a = softwareSystem "A" {
    ac = container "AC"
}
b = softwareSystem "B" {
    bc = container "BC"
}
ac -> bc "Calls"
```

Even with it off, a view lifts a relationship to the nearest visible
ancestor, so a `container -> container` link still draws between systems on
a context view.

---

## 4. Deployment

```dsl
// in: model
s = softwareSystem "Platform" {
    api = container "API"
    db = container "Database"
}

deploymentEnvironment "Live" {

    // deploymentNode <name> [description] [technology] [tags] [instances]
    aws = deploymentNode "AWS" "Production account" "Amazon Web Services" "Cloud" {

        region = deploymentNode "eu-west-1" {

            // Infrastructure that is not a container instance:
            lb = infrastructureNode "Load Balancer" "Routes traffic" "ALB"

            ecs = deploymentNode "ECS" "" "Fargate" "" "3" {
                // An instance of a container declared in the model:
                apiInstance = containerInstance api {
                    healthCheck "liveness" "https://api.example/health" 60 5
                }
            }

            rds = deploymentNode "RDS" "" "PostgreSQL 16" {
                containerInstance db
            }
        }
    }

    // A whole system, rather than one container:
    partner = deploymentNode "Partner DC" {
        softwareSystemInstance s
    }
}
```

- **`instances` is the sixth positional argument and a string**, so ranges
  work: `"3"`, `"0..N"`, `"1..*"`.
- `deploymentGroup <name>` declares a group instances can be assigned to:
  `containerInstance api <groupAlias>`.
- `healthCheck <name> <url> [interval] [timeout]` is valid **only inside a
  container or software system instance** — as in Structurizr, which gates it on
  instances too. On a `deploymentNode` or `infrastructureNode` it is
  skipped with `unexpected-token`.
- Health checks are recorded and exported. **Nothing here calls them** —
  see §9 for the one feature that does make HTTP requests.
- Relationships between deployment elements are written the same way;
  model-level relationships are replicated between the instances
  automatically.

### What a deployment view shows

`include *` brings in, as Structurizr does: every infrastructure node, every
container instance of the system in scope, every **other** system's
software-system instance (never the scoped system's own), and the
deployment nodes that hold them. `include`/`exclude` then narrow it:

```dsl
workspace "Network" {
    model {
        s = softwareSystem "Shop" {
            web = container "Web"
            api = container "API"
        }
        web -> api "Calls" "HTTPS"

        live = deploymentEnvironment "Live" {
            dmz = deploymentNode "DMZ" {
                fw = infrastructureNode "Firewall"
                webInstance = containerInstance web
            }
            app = deploymentNode "App" {
                apiInstance = containerInstance api
            }
            webInstance -> fw "Calls the API through" "HTTPS"
            fw -> apiInstance "Allows HTTPS" "TCP/443"
        }
    }
    views {
        deployment s live "ThroughTheFirewall" {
            include *
            // `web -> api` is copied onto the instances; hide the copy
            // so the drawn path is the one through the firewall.
            exclude "webInstance->apiInstance"
        }
    }
}
```

- A replicated relationship is a relationship **between the instances**,
  so select it by its instances: `"a->b"`, `relationship.source==a`,
  `relationship.destination==b`.
- It carries **no tags**, as Structurizr's copies do not: a tag on the
  container relationship (`relationship.tag==…`) does not reach it.
- Naming a deployment node in `include` or `exclude` takes its whole
  subtree; naming an instance in `include` brings its parent nodes along.

---

## 5. Views

One block per diagram. The key is optional — c4studio generates one — but a
stable key is worth writing, because saved layout is keyed by it.

| View | Grammar |
| --- | --- |
| System landscape | `systemLandscape [key] [title] { … }` |
| System context | `systemContext <software system> [key] [title] { … }` |
| Container | `container <software system> [key] [title] { … }` |
| Component | `component <container> [key] [title] { … }` |
| Dynamic | `dynamic <scope\|*> [key] [title] { … }` |
| Deployment | `deployment <scope\|*> <environment> [key] [title] { … }` |
| Filtered | `filtered <baseKey> <include\|exclude> <tags> [key] [title]` |
| Custom | `custom [key] [title] [description] { … }` holds custom elements only |
| Image | `image <scope\|*> [key] { … }` is read and exported, but not drawn |

```dsl
workspace "Views" {
    model {
        u = person "User"
        s = softwareSystem "Platform" {
            web = container "Web"
            api = container "API"
        }
        u -> web "Uses"
        web -> api "Calls"
    }

    views {
        systemLandscape "Landscape" "Everything at a glance" {
            include *
            autoLayout tb
        }

        systemContext s "Context" {
            include *
            description "How the platform sits in its world"
        }

        container s "Containers" {
            include *
            exclude u
            autoLayout lr 200 100      // direction, rank sep, node sep
            default                    // the view that opens first
        }

        dynamic s "Signup" "How a user signs up" {
            u -> web "Opens the signup page"
            web -> api "Creates the account"
        }

        deployment s "Live" "Production" {
            include *
        }

        filtered "Containers" exclude "Deprecated" "CurrentContainers"
    }
}
```

### Inside a view body

| Keyword | Meaning |
| --- | --- |
| `include <expr>` | Add elements or relationships. Repeatable. |
| `exclude <expr>` | Remove them. Repeatable. |
| `autoLayout [tb\|bt\|lr\|rl] [rankSep] [nodeSep]` | Direction and spacing. Honoured by the viewer and by `c4 render`. |
| `title` / `description` | Free text. `title` is drawn; `description` is parsed but not drawn. |
| `properties { … }` | Per-view properties, including `c4studio.autolayout.<group>` (§10). |
| `animation { … }` | Steps, each listing element identifiers. |
| `default` | Open this view first. |

Expressions accepted by `include` / `exclude`:

```dsl
// in: views
container s "Expressions" {
    include *                              // everything in scope
    include u                              // one identifier
    include "element.tag==Datastore"
    include "element.type==Container"
    include "element.parent==s"
    include "relationship.tag==Async"
    exclude "web->api"                     // a specific relationship
    exclude "element.tag==Deprecated"
}
```

A **dynamic view** lists ordered steps rather than includes. Each step is a
relationship, numbered in the order written; the viewer animates them and
`c4 render` draws them numbered.

`parallel { … }` gives every step inside it the **same** step number, so
they read as one moment in the sequence:

```dsl
// in: views
dynamic * "Signup" {
    u -> web "Opens the signup page"
    parallel {
        web -> api "Creates the account"
        web -> api "Sends the welcome email"
    }
    web -> api "Redirects to the dashboard"
}
```

That is steps 1, 2, 2, 3.

An **image view** carries a reference instead of a graph. The content is
parsed and exported; nothing here renders it.

```dsl
// in: views
image s "Sequence" {
    plantuml "https://example.com/sequence.puml"
}
```

`mermaid`, `kroki` and `image` are accepted in the same position.

---

## 6. Styles

Styles match on **tags**. Every element implicitly carries `Element` plus a
tag for its C4 type (`Person`, `Software System`, `Container`, `Component`,
`Infrastructure Node`, `Container Instance`, `Software System Instance`);
every relationship implicitly carries `Relationship`.

Which rule wins goes by the element's **tags, in order**, as Structurizr
resolves it: `Element`, then its type, then its own tags as written; for
each tag, every rule for it applies, and a property set later overrides
one set earlier. So a `Database` style beats `Container` wherever the two
rules sit in the file, and of two tags the author wrote, the later one
wins. A relationship goes `Relationship`, then its own tags. Two rules for
the same tag apply in the order they are declared, a theme's before the
workspace's.

An instance in a deployment view is styled by its element's tags first,
then its own: a container tagged `Database` draws as a database wherever
it is deployed, and a tag on the instance can still override it.
`Container Instance` and `Software System Instance` (c4studio's own;
Structurizr has neither) apply after the type and before any written
tag.

```dsl
// in: views
styles {
    element "Element" {
        // Applies to everything unless overridden below.
        metadata true
        description true
    }

    element "Datastore" {
        shape Cylinder
        background #6b48a8
        color #ffffff
        stroke #4a3276
        strokeWidth 2
        border Solid
        opacity 90
        icon "https://example.com/icon.png"
    }

    element "Deprecated" {
        border Dotted
        background #9e9e9e
        properties {
            "c4studio.legend" "Being retired this quarter"
        }
    }

    relationship "Async" {
        style Dotted
        color #7b1fa2
        thickness 3
    }

    element "Software System" {
        background #1168bd
        dark {
            background #0b3c6e
        }
    }
}
```

**Element style properties.** Painted: `background`, `color`, `shape`,
`icon`, `border`, `stroke`, `strokeWidth`, `opacity`, `metadata`,
`description`, `fontSize`, `width`, `height` and `iconPosition`.

Sizes are in proportion to Structurizr's defaults, because a diagram here is
drawn smaller than one of Structurizr's: `fontSize` to 24, `width` to 450. So
`fontSize 24` and `width 450` change nothing, `fontSize 36` is text half as
large again, and `width 900` a box twice as wide. `height 300` is two thirds of
the usual box's width. `width` and `height` are the **least** a box is: it still
grows to hold its text, and is never narrower than usual. Resizing a box in
the Studio wins over both.

```dsl
// in: views
styles {
    element "Gateway" {
        width 700
        fontSize 30
    }
    relationship "Main flow" {
        fontSize 30
        width 300
    }
}
```

A `Circle`, an `Ellipse` and a `Diamond` (56 by 56 without them), and any shape
with `c4studio.label.position` `below`, are drawn at exactly their `width` and
`height`, in pixels. An
unrecognised name warns with `unknown-style-property`.

**`icon` takes a URL or a file**. A path that is not a URL is
relative to the file the style is written in — an `!include`-d fragment
resolves against itself — and the image is embedded in the model as a
`data:` URI when the DSL is read, as Structurizr does. So an icon downloaded
into the repo draws in the Studio, `c4 render`, `c4 publish` and the VS
Code preview with no network, and a JSON export carries the image rather
than a path. PNG, JPEG, GIF, SVG and WebP up to 256 KB are read; a file
that is missing or unusable warns with `icon-not-found`, and the box draws
without it. An icon pack
(AWS Architecture Icons, Font Awesome Free, Simple Icons) is just files,
so the usual layout is a folder beside the workspace, committed with it:

```text
workspace.dsl
icons/aws/Arch_AWS-Lambda_48.svg
```

```text
element "AWS Lambda" {
    icon "icons/aws/Arch_AWS-Lambda_48.svg"
}
```

`iconPosition` says where the icon goes: `Top`, over the name; `Bottom`, under
the description; or `Left`, beside the text, which then has a narrower column.
Without it the icon is at the `Top`, where Structurizr puts it at the `Bottom`.
In a shape whose text is below it, the icon is always in the middle.

```dsl
// in: views
styles {
    element "Serverless" {
        icon "https://example.com/lambda.png"
        iconPosition Left
    }
}
```

Editing an icon file does not reload the diagram by itself; save the DSL
to pick up the change.

**The workspace logo is a style too**: `Workspace:Icon`, a tag
no element carries, read only for its `icon`. This is how upstream
replaced `branding { logo }` in 2026. The logo is drawn before every
diagram's title, 28 px tall at its own proportions, in the Studio, exports,
`c4 render`, `c4 publish` (beside the site's name too) and the VS Code
preview, and before the workspace's name in the Studio's top bar. A
`dark { icon … }` variant parses but is not drawn, as for every style.
`c4 lint` does not report the style as unused. The Studio's logo picker
, in the details card with nothing selected, writes this rule.

```text
element "Workspace:Icon" {
    icon "brand/logo.svg"
}
```

**Relationship style properties.** Painted: `color`, `style`
(`Solid`/`Dashed`/`Dotted`), `thickness`, `opacity`, `metadata`,
`description`, `routing Orthogonal`, and for the label `fontSize` (24 is usual)
and `width` (200 is usual), how wide it grows before it wraps. Parsed but not
drawn, with an `ignored-style-property` warning: `position`, `jump`.

**Shapes:** `Box`, `RoundedBox`, `Circle`, `Ellipse`, `Hexagon`, `Diamond`,
`Cylinder`, `Bucket`, `Pipe`, `Person`, `Robot`, `Folder`, `WebBrowser`,
`Window`, `Terminal`, `Shell`, `MobileDevicePortrait`,
`MobileDeviceLandscape`, `Component`.
**Borders:** `Solid`, `Dashed`, `Dotted`. **Line styles:** `Solid`,
`Dashed`, `Dotted`. **Routing:** `Direct`, `Curved`, `Orthogonal`.

> **Default relationship line:** dashed, 2px, `#707070`. So `style Dashed`
> distinguishes nothing — mark a special relationship with `style Solid`, a
> colour, or a thickness.

### What the Studio writes when you recolour

The Studio's details card edits these rules for you. Recolouring
every element with a tag sets a property in that tag's last rule. Recolouring
**one** element gives it a tag of its own, named after it, in a `tags`
statement in its body; that adds to the tags on its definition line rather
than replacing them. A rule for that tag goes after every other rule, so it
wins:

```dsl
// in: model
platform = softwareSystem "Delivery Platform" {
    db = container "Shipment Database" "System of record" "PostgreSQL" "Database" {
        tags "Shipment Database"
    }
}
```

```dsl
// in: views
styles {
    element "Database" {
        shape Cylinder
    }
    element "Shipment Database" {
        background #2e7d32
    }
}
```

### The legend follows the styles

The legend is generated, never written: one row per element style actually
used, one per relationship style used, plus a `Boundary` row where the view
draws one. **The tag is the wording**, so `element "Datastore"` produces a
row saying "Datastore"; `c4studio.legend` overrides that with a sentence
(§10). A style no element uses produces no row.

---

## 7. Themes, terminology

```dsl
// in: views
theme default
themes "https://static.structurizr.com/themes/amazon-web-services-2023.01.31/theme.json"

terminology {
    person "Actor"
    softwareSystem "Service"
    container "Module"
    component "Part"
    deploymentNode "Host"
    infrastructureNode "Appliance"
    relationship "Link"
}
```

Themes are fetched, cached, and merged — workspace styles win over theme
styles. Theme icons are inlined as `data:` URIs when rendering, so an
exported diagram has no external references.

**A theme can also be a file**: `theme "themes/corporate.json"`,
resolved against the workspace file, as upstream resolves it. Its styles
are inlined at parse time and every relative `icon` — relative to the
*theme* file, so a theme folder can be copied around whole — becomes a
`data:` URI. Nothing is fetched, so a file theme works offline in the
Studio, `c4 render`, `c4 publish` and the VS Code preview alike. It is
applied exactly like a fetched theme: before the workspace's own styles,
which always win, whatever order the lines are in. `c4 lint` does not
report a theme's tags that match nothing — a theme is a library.
A file that is missing or is not theme JSON is a warning
(`theme-not-found`, `invalid-theme`), and the diagram renders without it.

> **Not yet applied:** `terminology` is parsed and exported faithfully, but
> nothing in the viewer or the renderer reads it. Element metadata lines
> still say `[Container]`.

> **Deprecated:** `branding { logo … font … }` is still read and exported, but
> not drawn, and warns with `deprecated`. It will be removed in 1.0;
> Structurizr removed it in 6.0.0. For a logo, use a style for the tag
> `Workspace:Icon` (§6). Nothing replaces the font.

---

## 8. Documentation and decisions

```dsl
workspace "Docs" {
    !docs docs
    !adrs adrs

    model {
        a = softwareSystem "A"
    }
    views {
        systemLandscape L {
            include *
        }
    }
}
```

- Paths are relative to the DSL file. `!docs` reads Markdown files in
  order; `!adrs` reads architecture decision records in the adr-tools
  format. As Structurizr does, a record's mention of another record's
  file (`Superseded by [3. Use events](0003-use-events.md)`) becomes a
  link to that record, `#3`, and a published site links it to the
  record's page. The status is kept as written.
- An image is named by its path from the Markdown file that shows it
  (`![Stages](images/cut-over.svg)`). The Studio shows it, and
  `c4 publish` copies it into the site. A link to another Markdown file
  of the documentation or the decisions opens that one, in both.
- Both need a **file** — parsing a string containing them raises
  `!docs '<path>' requires a file context`.
- `!decisions` is Structurizr's newer name for `!adrs`; they behave the
  same.

### Decision formats

`!adrs` and `!decisions` take an optional second argument naming the
format of the records, as Structurizr's importers do:

| Importer | Files | Read from each record |
| --- | --- | --- |
| `adrtools` (default) | every `.md` | `# N. Title`, a `Date:` line, the first line under `## Status` |
| `madr` | `NNNN-title.md` | the first `# ` heading; `status:` and `date:` from the YAML front matter (status `accepted` when absent), which is left out of the page |
| `log4brains` | `YYYYMMDD-title.md` | the first line's `# ` heading; `- Status:` and `- Date:` lines (the file name's date when absent); links from the status line and a `## Links` section |

A Java class name in that slot is not run: the directive reads nothing
and reports `unsupported-importer`. The class names of the three
importers above are accepted as their short names.

A block after the path leaves files out, by name or by a regular
expression matching the whole name. It works on `!docs` too:

```dsl
workspace "Decisions" {
    !decisions decisions madr {
        exclude 0000-template.md
        exclude .*-draft\.md
    }
    !docs docs {
        exclude README.md
    }

    model {
        a = softwareSystem "A"
    }
}
```

Both are scoped to where they are written: at workspace level they
document the workspace, and inside an element body they document that
element.

```dsl
// in: model
s = softwareSystem "Platform" {
    !docs api-docs
    api = container "API"
}
```

---

## 9. Perspectives

A perspective is a named annotation on an element or a relationship. Two
forms, both upstream:

```dsl
// in: model
s = softwareSystem "Platform" {
    perspectives {
        // <name> <description> [value]
        "Security" "TLS 1.3 everywhere, mTLS internally" "High"

        // the block form, which also allows a url
        perspective "Ownership" {
            description "Owned by Team Payments"
            value "payments"
            url "https://wiki.example/teams/payments"
        }
    }
}
```

- The **value** is what the viewer badges the element with, and what the
  legend lists while that perspective is shown.
- A name may appear once per item; a duplicate is reported
  (`duplicate-perspective`) and skipped.
- Container and software system instances inherit the perspectives of what
  they instantiate.

**Showing one.** The Studio's diagram toolbar has a *Perspective* picker
when the model has any: choosing one fades everything without it and badges
what has it. `c4 render --perspective "Security"` draws the same thing into
an SVG.

**Colouring by value.** `Perspective:` style tags are resolved the way
upstream resolves them:

```dsl
// in: views
styles {
    element "Perspective:Security" {
        background #ffcc00
    }
    element "Perspective:Security[value==High]" {
        background #d32f2f
        color #ffffff
    }
    relationship "Perspective:Security[value==High]" {
        color #d32f2f
    }
}
```

**Dynamic perspectives.** A perspective carrying a `url` has its value read
from that URL rather than written in the DSL. This is **off by default**:
the server only fetches when started as `c4 webapp <file>
--dynamic-perspectives`, because the addresses come from the workspace
file. Only `http`/`https` are followed, at most 50 distinct URLs per
refresh, 10s timeout, refreshed every 60s. An empty body or a failed
request shows the HTTP status, so a badge reads `503` rather than going
stale. `c4 render` never fetches.

---

## 10. c4studio's own extensions

All of these are ordinary Structurizr `properties`, so a workspace using
them still parses in any other Structurizr tool, which ignores keys it does
not know. Nothing here changes the grammar.

| Property | Where | Effect |
| --- | --- | --- |
| `c4studio.autolayout` | On an element with children (a system or container drawn as a boundary) | Lays that boundary's children out in its own direction: `tb`, `bt`, `lr`, `rl`. |
| `c4studio.autolayout.<group name>` | In a **view's** `properties` | The same, for a group — groups have no properties of their own, so the hint lives on the view. |
| `c4studio.schema` | In the **workspace's** `properties` | A path, relative to the workspace file, to a model schema: JSON rules such as "every infrastructure node tagged Firewall has `fw.defaultPolicy`", checked by `c4 lint`. `c4 lint --schema` overrides it. Each finding is coded `schema:<rule id>`, and a rule with `"severity": "error"` fails `c4 lint` even under `--exit-zero`. A schema that cannot be read, or has a mistake in it, stops `c4 lint` with the place it is wrong. |
| `c4studio.layout.engine` | In a **view's** `properties`, or the **workspace's** for every view | The auto-layout engine: `elk` (the default) or `dagre`. A view's value beats the workspace's; a filtered view uses its base view's. It only places what has no saved position. Anything else falls back to ELK and is reported by `c4 lint` (`invalid-layout-engine`). |
| `c4studio.publish.template` | In the **workspace's** `properties` | The template `c4 publish` builds the site with: a folder relative to the workspace's file, or the name of a bundled template (`c4 publish --list-templates`). `c4 publish --template` overrides it. A template is declarative YAML (sections, their titles and order, `sidebar` or `tabs` layout); a mistake in one stops the run with the file and place named. |
| `c4studio.publish.dataFlow` | In a **dynamic view's** `properties` | `"true"` gives the view a page of its own in every `data-flow` section of a published site, drawn as declared. The section's own diagram reads the `data` relationship property and `data.owns` element property instead (see the site's templates page). |
| `c4studio.legend` | In a style's `properties` | Replaces that style's legend row label with a sentence. Looks that share it and differ only in shape, dash pattern or arrowhead share a row. |
| `c4studio.badge` | In an **element** style's `properties` | Colours the Studio's properties badge (the ⓘ on an element that has properties) for elements with that tag: `#rgb` or `#rrggbb`. Without it the badge is the element's text colour. The "i" is drawn black or white, whichever reads on it. Anything but hex is ignored and reported by `c4 lint` (`invalid-badge-colour`). |
| `c4studio.iconTint` | In an **element** style's `properties` | Draws the style's icon in one colour, keeping its shape: `true` for the element's text colour, `#rgb`/`#rrggbb` for that colour, `false` to turn off a broader style's tint. For one-colour glyphs; a multi-colour icon would become a silhouette, so it is never applied unasked, except to an SVG that paints only in `currentColor` (Tabler, Lucide, Feather), which is tinted to the text colour unless the property says `false`. Anything else is ignored and reported by `c4 lint` (`invalid-icon-tint`). |
| `c4studio.strokeWidth` | In an **element** style's `properties` | The outline's width, which may be a fraction (`1.5`). Wins over the same rule's `strokeWidth`, the whole number Structurizr draws. |
| `c4studio.thickness` | In a **relationship** style's `properties` | The line's width, likewise. |
| `c4studio.fill.pattern` | In an **element** style's `properties` | `hatch`: 45-degree lines over the fill, clipped to the shape, the text at full strength. `none` undoes an earlier rule's. |
| `c4studio.shape` | In an **element** style's `properties` | Overrides `shape` with one Structurizr has no keyword for: `Pill` (round ends, wider for a long name), `Chevron` (points right, notched on the left), `Document` (a page with a folded corner), `Parallelogram` (leans right), `Card` (a line down its left side) or `Node` (a box with a top and side face, on a deployment node with children too). Write a plain `shape` as well, for Structurizr. |
| `c4studio.arrowhead` | In a **relationship** style's `properties` | How the line ends: `filled`, `open` (a V), `hollow` (a white triangle, as UML realisation) or `none`. |
| `c4studio.fill.opacity` | In an **element** style's `properties` | How strong the fill is, `0` to `1`; the text keeps its full strength. A styled boundary's fill is `0.16` without it. |
| `c4studio.boundary.label` | In an **element** style's `properties` | Where a boundary's label sits: `bottom-left` (the default) or `top-left`, which adds the description. |
| `c4studio.boundary.style` | In an **element** style's `properties` | `zone` draws a boundary as a place: a thin line, and the name in capitals on a tab. `outline` is the ordinary one. |
| `c4studio.boundary.tab` | In an **element** style's `properties` | The colour of a zone's tab, as `#rrggbb`. Without it, the outline's. |
| `c4studio.boundary.type` | In an **element** style's `properties` | `false` leaves the type, such as `[Group]` or `[Deployment Node: Pod]`, off a boundary's label; `true` puts it back. |
| `c4studio.tags.show` | On an element | One or two short texts drawn as small outlined pills under the type line, comma separated. They need not be the element's tags. |
| `c4studio.tags.protected` | On the workspace | Tags, such as `AI, EUC, Secret`, that every element carrying one shows, before what its `c4studio.tags.show` asks for and without counting towards its limit of two. |
| `c4studio.type` | On an element, or in an element style's `properties` | The words for the type line: `L4 function` is drawn as `[L4 function]`, in place of the kind and technology. An element's own wins. |
| `c4studio.label.id` | On an element | A small fixed-width line above the name: `true` prints the element's identifier (its `unique-id` in CALM), any other text prints as written, `false` prints none. |
| `c4studio.proposed` | On an element | `true`: a small ring after the last word of the name, for something not agreed yet. |
| `c4studio.color.secondary` | In an **element** style's `properties` | The colour of the type, description and identifier lines. Without it they take the name's colour, a little fainter. |
| `c4studio.initiator` | On a relationship | `source` or `target`: a dot on the line near that end, in the line's colour with a white ring. |
| `c4studio.label.color` | In a **relationship** style's `properties` | The colour of the label's words: `line` for the line's own colour, or a `#rrggbb`. |
| `c4studio.ref` | On a relationship | A whole number from 1 to 99 in a disc on the line. The key lists it with the relationship's description, technology and properties. |
| `c4studio.legend.mode` | On a view, or on the workspace for every view | `cues`: one key row for each style rule in use that has a `c4studio.legend` text, its swatch showing only what that rule sets. `styles`, the default: one row per look. |
| `c4studio.glyphs.hide` | On a view, or on the workspace for every view | The `c4studio.glyph` signs to leave out, such as `+, ~, -`; `none` on a view shows them all again. |
| `c4studio.highlight` | On a view, or on the workspace for every view | What the view is about: `tag:<tag>`, `group:<name>`, or elements by identifier or name, comma-separated. Everything else is drawn faint. `none` on a view undoes the workspace's. |
| `${name}` in a view's `title` | On a view, in the `views` block or on the workspace, as a property called `name` | The property's value, in the title everywhere it is drawn. The view's own wins, then the `views` block's, then the workspace's; a `!const` of that name wins over all three. A name nothing sets stays as written and is reported by `c4 lint`. |
| `c4studio.panels.<name>` | On the workspace, or in the `views` block | The keys of the views to show side by side, comma separated. `c4 render --panels <name>` draws them as one SVG, and `c4 publish` gives the set a page. |
| `c4studio.timeline.view` | In a CALM **timeline's** `metadata` | The key of the view `c4 render` and `c4 publish` draw of every moment. Without it, each architecture's first. |
| `c4studio.badges` | On an element or a relationship | Short texts, comma separated, drawn as pills on the box's top right edge or after the line's label. Three or more show as `FIRST +n`. |
| `c4studio.glyph` | On an element or a relationship, or in a style's `properties` | A sign in a top corner: `?`, `hourglass` or `cross` in a disc on the right, `+`, `~` or `-` in a square on the left, or one of each, comma separated. An element's own wins over its style's, corner by corner; `none` removes both. |
| `c4studio.label.position` | In an **element** style's `properties` | `below`: the text goes under the shape, which takes the style's `width` and `height` (72 by 48 without them). `inside` keeps it in a `Circle`, `Ellipse` or `Diamond` that has a size; without either, it goes below when it does not fit. |
| `c4studio.badges.color` | In an element or relationship style's `properties` | Their colour; `#b3261e` without it. `ASM: #e8741c` colours the badges starting `ASM`, alone or after the colour for the rest. Badges in the plain colour come first. |
| `c4studio.badges.style` | In an element or relationship style's `properties` | `solid` (the default), `outline` or `dashed`, for all of them or by prefix: `ASM: outline, OPN: dashed`. |

```dsl
workspace "Extensions" {
    model {
        s = softwareSystem "Platform" {
            properties {
                "c4studio.autolayout" "lr"
            }
            group "Backend" {
                api = container "API"
                worker = container "Worker"
            }
            web = container "Web"
        }
    }

    views {
        container s "Containers" {
            include *
            properties {
                "c4studio.autolayout.Backend" "tb"
            }
        }

        styles {
            element "Element" {
                properties {
                    "c4studio.legend" "Everything on this diagram"
                }
            }
            element "Database" {
                background #000000
                properties {
                    "c4studio.badge" "#ffcc00"
                }
            }
        }
    }
}
```

**Choosing the layout engine.** ELK, the default, lays out the whole
nesting in one pass and leaves room between ranks for line labels, which
keeps busy views readable, deployment views with many nested nodes and
long labels most of all. dagre lays a diagram out one boundary at a time,
which can be more compact for a small view; it was the default before
ELK. Set the engine for every view in the workspace's `properties` and
override it per view:

```dsl
workspace "Engines" {
    properties {
        "c4studio.layout.engine" "dagre"
    }
    model {
        u = person "User"
        s = softwareSystem "Shop" {
            web = container "Web"
            api = container "API"
        }
        u -> web "Browses"
        web -> api "Calls"
    }
    views {
        systemContext s "Context" {
            include *
            properties {
                "c4studio.layout.engine" "elk"
            }
        }
        container s "Containers" {
            include *
            autoLayout lr
        }
    }
}
```

`autoLayout`'s direction and spacing apply under either engine, as do
`c4studio.autolayout` hints: a hinted boundary, and everything inside it,
is laid out level by level as dagre would. `c4 render --layout-engine
elk|dagre` overrides the property for one render, and the Studio's
**Reset layout** menu re-runs the layout with either engine.

ELK also routes the lines: right-angled, around the boxes, each label
placed beside its line. The Studio saves those routes with the layout,
so `c4 render` draws them, and keeps each one until a box at either end
is moved or resized, or a line style is chosen from the toolbar; the line
then follows the line style. A line into a boundary that has its own
`c4studio.autolayout` direction keeps the automatic line, since ELK's
route for it stops at the boundary.

### Model schema: your own rules

`c4studio.schema` names a JSON file of rules the model must keep, such as
"every firewall states its default policy" or "every line leaving a
firewall carries a rule id". `c4 lint` checks them, and the Studio lists
the findings and marks each element that fails. A rule *matches* elements
or relationships by kind, tags, properties, environment or what they are
nested in, and *requires* properties (present, an exact value, one of a
list, a regular expression or a format), tags, a description, a
technology, or relationships in or out:

```json
{
  "$schema": "https://geoffkoh.github.io/c4studio/model-schema.json",
  "namespaces": {
    "fw": ["defaultPolicy", "ruleset", "ruleId", "action"],
    "net": { "keys": ["cidr", "port"], "severity": "error" }
  },
  "rules": [
    {
      "id": "firewall-policy",
      "description": "a firewall states its default policy",
      "severity": "error",
      "match": { "kind": "infrastructureNode", "tags": ["Firewall"] },
      "require": {
        "technology": true,
        "properties": { "fw.defaultPolicy": { "enum": ["deny", "allow"] } }
      }
    },
    {
      "id": "firewall-rule",
      "match": { "relationship": { "from": { "tags": ["Firewall"] } } },
      "require": {
        "tags": ["Firewall rule"],
        "properties": { "fw.ruleId": { "pattern": "^[A-Z]+-\\d{3}$" } }
      }
    },
    {
      "id": "zone-cidr",
      "match": { "kind": "deploymentNode", "inside": { "environment": "Production" } },
      "require": { "properties": { "net.cidr": { "format": "cidr" } } }
    },
    {
      "id": "api-reached",
      "match": { "kind": "containerInstance", "tags": ["API"] },
      "require": {
        "incoming": [
          { "from": { "kind": "infrastructureNode", "tags": ["Proxy"] } },
          { "from": { "tags": ["Firewall"] }, "tags": ["Firewall rule"], "min": 1 }
        ]
      }
    }
  ]
}
```

A rule marked `"severity": "error"` fails `c4 lint` even under
`--exit-zero`; a mistake in the file itself stops `c4 lint` and names the
place it is wrong. [Linting and model rules](../website/content/linting.md)
explains every key step by step.

---

## 11. What is *not* in the DSL

**Layout.** Positions, sizes, edge waypoints, dragged labels, collapsed
groups and a moved title/legend live in `<workspace>.layout.json` beside
the file. It is per-user UI state, gitignored, and written by the Studio
when you arrange a diagram. `c4 render` honours it, so a rendered SVG
matches what you arranged; `c4 render --no-layout` ignores it, which is
what makes output identical on a machine that has no layout file.

**Notes and captions.** Structurizr has no note, annotation or caption
keyword. The nearest options are a view `title`, an element `description`,
a custom `element` used as a callout (`include * note` in the view), or
`!docs` prose.

---

## 12. Constructs that are accepted and ignored

Nothing below stops a parse. Each is skipped whole, recorded in
`workspace.diagnostics`, and printed to stderr by `c4 check`.

| Construct | What happens |
| --- | --- |
| `!script`, `!plugin`, `!components` | Skipped with `unsupported-directive` — never executed. |
| Any unknown `!directive` | Skipped with `unsupported-directive`. |
| `!docs`/`!adrs`/`!decisions` naming a Java importer | Reads nothing, with `unsupported-importer`. |
| `archetypes { … }` | Skipped with `unsupported-block`. |
| `paperSize <size>` | Stored and exported; nothing here draws to a page size. An unrecognised value warns with `unknown-paper-size`. |
| `terminology` | Parsed and exported, but nothing reads it (§7). |
| `branding` | Deprecated: parsed and exported, not drawn, with `deprecated` (§7). |
| Any unrecognised block | Skipped brace-balanced with `unsupported-block`, so its contents cannot leak into the enclosing scope. |

### Diagnostic codes

`c4 check <file>` prints these; the API returns them; every one carries a
file, line and column.

| Code | Meaning |
| --- | --- |
| `unsupported-directive` | A `!directive` this parser does not implement. |
| `unsupported-importer` | `!docs`, `!adrs` or `!decisions` naming an importer class that is not run. |
| `unsupported-block` | An unrecognised block, skipped whole. |
| `unexpected-token` / `unexpected-keyword` | A keyword in a place it is not valid. |
| `unexpected-element` | A child element type its parent cannot hold. |
| `missing-name` / `missing-destination` | A required argument was absent. |
| `unknown-identifier` | A relationship end that names no element; kept, but drawn nowhere. |
| `duplicate-identifier` | An alias given to a second element; references then mean the later one. |
| `unclosed-block` | A `{` with no matching `}`. |
| `unknown-style-property` / `ignored-style-property` | Unknown, or known but not drawn: `jump` and `position` on a relationship. |
| `deprecated` | Something still read that a later release will not; the message names what to use. |
| `unknown-relationship-property` | Something other than tags/url/properties/perspectives in a relationship body. |
| `unknown-relationship-alias` / `no-relationships-matched` | A `!relationship(s)` target that resolved to nothing. |
| `invalid-perspective` / `duplicate-perspective` | A malformed or repeated perspective. |
| `unknown-theme` | A bare theme name other than `default`. |
| `theme-not-found` / `invalid-theme` | A theme file that is missing, or is not theme JSON. |

---

## 13. Splitting a workspace across files

```dsl
workspace "Split" {
    model {
        !include model/people.dsl
        !include model/systems.dsl
    }
    views {
        !include views/context.dsl
    }
}
```

Paths are relative to the including file, and nest. Diagnostics are
reported against the fragment that contains the problem, not the file that
included it. `samples/structurizr/complete/c4studio/` is a worked example.

### Extending a whole workspace

A team can build on a shared model without copying it. `workspace extends`
names another workspace file; everything it declares — identifiers,
`!const` values, the model and its views — is in scope, and the extending
file adds to it:

```dsl
workspace extends shared/base.dsl {
    model {
        shop = softwareSystem "Shop" {
            api = container "API" "Takes orders" "Python"
        }
        customer -> api "Places orders"
    }
    views {
        container shop ShopContainers {
            include *
        }
    }
}
```

Declaring an element the base already has, by kind and name, means that
element: `softwareSystem "Shop" { … }` above adds a container to the base's
Shop rather than a second system. An argument left out keeps the base's
value. The base's own `!docs`, `!adrs` and theme paths resolve from its
directory, and editing it reloads the Studio. Only a local DSL file can be
extended: a URL is not fetched and a JSON base is not read; both are
reported and the file is parsed without them.

---

## 14. Working with the result

| Command | What it does |
| --- | --- |
| `c4 check <file>` | Parse and print problems. Exit code is non-zero on errors. |
| `c4 diff <file> [--from REV] [--to REV]` | What changed between two revisions: elements and relationships added, removed, changed, and the views to look at again. `--json` for a PR comment. |
| `c4 publish <file> -o site/` | A self-contained HTML site: every view as a page, plus `!docs` prose and ADRs. No network, no server. `--perspective`, `--no-layout`, `--clean`. |
| `c4 impact <file> <identifier>` | What else is involved when an element changes: what depends on it, what it depends on, and which views draw it. `--json`, `--depth N`. |
| `c4 lint <file>` | Check the model against standards — orphans, missing descriptions and technologies, duplicate relationships, styles that match nothing, badge colours that are not hex. Exits 1 on any finding, so it gates CI; `--exit-zero` reports without failing. |
| `c4 webapp <file-or-dir>` | The Studio on `127.0.0.1:8090`; add `--viewer` for read-only, `--dynamic-perspectives` to allow perspective URL fetches. Defaults can come from a configuration file (`c4 config init`). |
| `c4 render <file> -o out/` | Standalone SVGs. `--view <key>`, `--panels <keys or set>` (side by side), `--perspective <name>`, `--no-layout`, `--layout-engine dagre\|elk`, `--no-title`, `--no-legend`. Needs Node. |
| `c4 generate <file>` | Mermaid C4 diagrams. |
| `c4 export <file>` | Structurizr workspace JSON, which round-trips with structurizr.com and Lite. |
| `c4 list-views <file> --json` | The views, default first — the shape `/api/views` returns. |
| `c4 list-perspectives <file> --json` | Every perspective name in the model, sorted — what `--perspective` accepts. |
| `c4 new <file> --template …` | A starter workspace: `minimal`, `system-context`, `full-c4`, `deployment`. |

---

## 15. Checklist before you hand over a file

Most of this is `c4 lint`, which is the point of it. Run that first.

1. `c4 check` is clean — diagnostics mean something was **skipped**, and a
   skipped block is usually not what was intended.
2. Every view has a stable `key`, because layout is saved against it.
3. Tags used by styles exist on elements, and styles exist for the tags
   used — an unused style is invisible, and an unstyled tag is silent.
4. `description` and `technology` on relationships are positional, not body
   keywords.
5. Groups are unaliased.
6. `healthCheck` sits inside an instance.
7. One view is marked `default`, so the Studio opens on something useful.
