# Samples

Example architectures to open, copy from and compare. The first folder is the
language, the second is what the sample is for. `notation/` and `online-shop/` are
in both languages.

| Folder | Language | Files |
| --- | --- | --- |
| [`structurizr/`](structurizr/) | [Structurizr](https://structurizr.com/) DSL | one `workspace.dsl` per sample |
| [`calm/`](calm/) | [FINOS CALM](https://calm.finos.org/) | JSON, one `<name>.architecture.json` or similar |
| [`online-shop/`](online-shop/) | both | what the tutorials build, finished |
| [`notation/`](notation/) | both | the same model in each, with one theme file |

Open one, or a whole folder:

```bash
c4 webapp samples/structurizr/start-here/internet-banking/workspace.dsl
c4 webapp samples/
```

## I want to…

| | Structurizr DSL | FINOS CALM |
| --- | --- | --- |
| see a small, complete model | [internet banking](structurizr/start-here/internet-banking/) | [the same model](calm/start-here/internet-banking/) |
| compare the two languages | open the two above side by side | |
| follow the tutorials | [online shop](online-shop/workspace.dsl) | [the same shop](online-shop/shop.architecture.json) |
| give diagrams a house style | [notation](notation/workspace.dsl) | [the same theme](notation/payments-hub.architecture.json) |
| show what is new or going away | [marking change](structurizr/features/marking-change/) | |
| describe firewalls and proxies, and check the rules | [network security](structurizr/features/network-security/) | |
| publish a site with documentation and decisions | [Meridian Bank](structurizr/complete/meridian-bank/) | [payments hub](notation/payments-hub.architecture.json) |
| see flows, controls and patterns | | [FINOS's own examples](calm/finos/) |

## Structurizr DSL

### Start here

| Sample | What it shows | Elements | Views |
| --- | --- | --- | --- |
| [internet-banking](structurizr/start-here/internet-banking/) | The classic C4 example: one system, its context and its containers | 13 | 2 |
| [saas-monitoring](structurizr/start-here/saas-monitoring/) | Agents, ingestion and dashboards, coloured with styles | 17 | 2 |
| [ecommerce-platform](structurizr/start-here/ecommerce-platform/) | A shop built from microservices | 19 | 2 |

### Features

| Sample | What it shows | Elements | Views |
| --- | --- | --- | --- |
| [marking-change](structurizr/features/marking-change/) | Marking what is new, existing and being retired. Left unfinished on purpose, so `c4 lint` has remarks | 8 | 2 |
| [network-security](structurizr/features/network-security/) | Firewall rules and proxy routes on a deployment diagram, checked by a model schema | 27 | 3 |
| [full-dsl-tour](structurizr/features/full-dsl-tour/) | The wide end of the language: groups, deployment groups, health checks, animation, perspectives, branding, a custom view | 35 | 9 |

### Complete

| Sample | What it shows | Elements | Views |
| --- | --- | --- | --- |
| [insurance-claims](structurizr/complete/insurance-claims/) | Capabilities, data concepts, requirements and decisions, for the `architecture-view` publish template | 16 | 5 |
| [meridian-bank](structurizr/complete/meridian-bank/) | A retail bank, published with the `architecture-portal` template | 71 | 14 |
| [hedge-fund](structurizr/complete/hedge-fund/) | A trading platform split over included files, with documentation, decisions and deployment | 73 | 13 |
| [c4studio](structurizr/complete/c4studio/) | c4studio described in its own terms, down to components | 86 | 13 |

### Rendering checks

For people working on c4studio itself. Each holds one kind of drawing, to
compare `c4 render` with the Studio; they are not models to copy.

| Sample | What it draws | Elements | Views |
| --- | --- | --- | --- |
| [shapes](structurizr/rendering-checks/shapes/) | Every shape, border and text size | 34 | 4 |
| [line-styles](structurizr/rendering-checks/line-styles/) | Colours, dashes, thickness, routing, parallel lines, long labels | 11 | 3 |
| [icons-and-groups](structurizr/rendering-checks/icons-and-groups/) | Icons, a logo, nested groups, a perspective | 10 | 2 |
| [icon-positions](structurizr/rendering-checks/icon-positions/) | `iconPosition`: icons over, under and beside the text, on most shapes | 13 | 1 |
| [sizes](structurizr/rendering-checks/sizes/) | Styles that set `fontSize`, `width` and `height`, beside the usual size | 7 | 1 |
| [deployment-flow](structurizr/rendering-checks/deployment-flow/) | Nested deployment nodes, instances and a dynamic view | 30 | 3 |

## The tutorials' shop

What the tutorials on [the project site](https://geoffkoh.github.io/c4studio/)
build, with documentation, decisions, a requirement and records. See
[its notes](online-shop/README.md).

| Sample | What it shows | Elements | Views |
| --- | --- | --- | --- |
| [workspace.dsl](online-shop/workspace.dsl) | The finished shop in Structurizr DSL | 12 | 4 |
| [shop.architecture.json](online-shop/shop.architecture.json) | The same shop in FINOS CALM, with views of its own | 12 | 5 |

## A house notation

One theme file, used by a model in each language. See
[its notes](notation/README.md).

| Sample | What it shows | Elements | Views |
| --- | --- | --- | --- |
| [workspace.dsl](notation/workspace.dsl) | Every `c4studio.*` drawing setting, from tags and properties | 39 | 10 |
| [payments-hub.architecture.json](notation/payments-hub.architecture.json) | The same from CALM metadata, with zones and views of its own | 30 | 8 |

## FINOS CALM

A CALM file names no views; c4studio works them out from the model.

| Sample | What it shows | Elements | Views |
| --- | --- | --- | --- |
| [start-here/internet-banking](calm/start-here/internet-banking/) | The same model as the Structurizr sample | 13 | 5 |
| [finos](calm/finos/) | Unmodified copies of FINOS's own examples: five steps of CALM's architecture, a larger platform, and the CALM tutorial. See [the CALM notes](calm/README.md) | 6 to 21 | 2 to 16 |

Arranging a view in the Studio writes a `<name>.layout.json` beside the file.
Those are yours alone, and git ignores them.
