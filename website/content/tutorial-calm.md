# CALM tutorial

This page builds a FINOS CALM architecture from nothing, one step at a time, and draws it as C4 diagrams. By the end you have a small online shop with its containers, a checkout flow, a control and the servers it runs on. No prior knowledge of CALM is assumed.

The finished file is `samples/online-shop/shop.architecture.json` in the repository, and [here it is published](example-shop-calm/index.html). The [Structurizr tutorial](tutorial.html) builds the same shop, so you can compare the two languages.

Make an empty folder for the shop, and keep the Studio open on it while you read. It redraws each time you save:

```bash
c4 webapp shop/
```

## The idea in two minutes

A CALM architecture is one JSON file with four lists:

| List | Holds |
| --- | --- |
| `nodes` | What exists: people, systems, services, databases, networks |
| `relationships` | How nodes connect, contain each other and are deployed |
| `flows` | A journey across relationships, step by step |
| `controls` | A rule something must meet, on a node, a relationship or the whole file |

CALM has no views, so c4studio creates the usual C4 diagrams from what is in the file. [Step 9](#step-9-choose-your-views) shows how to choose your own.

## Step 1: a person and a system

In the Studio, click **+ New**, choose **FINOS CALM**, and name the file `shop.architecture.json`. Replace what is in it with this, and save. Or use your own editor, and save this as `shop/shop.architecture.json`:

```json
{
  "$schema": "https://calm.finos.org/release/1.4/meta/calm.json",
  "metadata": {
    "name": "Acme Shop",
    "description": "How Acme sells online"
  },
  "nodes": [
    {
      "unique-id": "customer",
      "node-type": "actor",
      "name": "Customer",
      "description": "Someone buying from Acme"
    },
    {
      "unique-id": "shop",
      "node-type": "system",
      "name": "Acme Shop",
      "description": "Lets customers browse and order products"
    }
  ],
  "relationships": []
}
```

- **`$schema`** says which release of CALM the file follows. The Studio's completion uses it.
- **`unique-id`** is how the rest of the file refers to a node. Keep it short, and do not change it later: saved arrangements and links go by it.
- **`node-type`** decides how the node is drawn. An `actor` is a person and a `system` is a software system. [C4 mapping](calm-mapping.html) lists the rest.
- **`metadata`** on the file is its title. It is also where c4studio's own settings go, as you will see.

## Step 2: what is inside the shop

Add three nodes to `nodes`. Technology goes in a node's `metadata`, because CALM has no field for it:

```json
{
  "unique-id": "web",
  "node-type": "webclient",
  "name": "Web App",
  "description": "Product pages and checkout",
  "metadata": { "technology": "React" }
}
```

```json
{
  "unique-id": "api",
  "node-type": "service",
  "name": "Orders API",
  "description": "Takes and tracks orders",
  "metadata": { "technology": "Python" }
}
```

```json
{
  "unique-id": "db",
  "node-type": "database",
  "name": "Orders Database",
  "description": "Orders, customers and stock",
  "metadata": { "technology": "PostgreSQL" }
}
```

If you save now, the diagram shows **two** shops, and the new parts are in the wrong one. A node does not say which system it belongs to, so c4studio puts parts without one in a stand-in system. That takes the file's name, which here is Acme Shop too. Your own `shop` node is still empty.

A `composed-of` relationship says where the parts belong. Add it to `relationships`:

```json
{
  "unique-id": "shop-is-made-of",
  "relationship-type": {
    "composed-of": { "container": "shop", "nodes": ["web", "api", "db"] }
  }
}
```

Save. The stand-in goes, the parts are inside your own shop, and it has a container view.

## Step 3: connect them

A person `interacts` with a node. Two nodes are joined by `connects`:

```json
{
  "unique-id": "customer-uses-web",
  "description": "Browses and orders using",
  "relationship-type": {
    "interacts": { "actor": "customer", "nodes": ["web"] }
  }
}
```

```json
{
  "unique-id": "web-calls-api",
  "description": "Places orders through",
  "protocol": "HTTPS",
  "relationship-type": {
    "connects": { "source": { "node": "web" }, "destination": { "node": "api" } }
  }
}
```

```json
{
  "unique-id": "api-uses-db",
  "description": "Reads and writes",
  "protocol": "JDBC",
  "relationship-type": {
    "connects": { "source": { "node": "api" }, "destination": { "node": "db" } }
  }
}
```

- **`description`** is the text on the line. Write a verb phrase, so that it reads as a sentence.
- **`protocol`** is one of CALM's own values, such as `HTTPS`, `JDBC` or `AMQP`. The Studio offers them as you type.
- The customer now talks to the web app, and the context view still shows a line from the customer to the shop. Describe a connection once, at the most detailed level you know, and the views above stay right.

## Step 4: systems you do not own

The shop needs somebody to take payments and to send email. Add both to `nodes`:

```json
{
  "unique-id": "payments",
  "node-type": "system",
  "name": "Payment Provider",
  "description": "Takes card payments",
  "metadata": { "c4studio.tags": ["External"] }
}
```

```json
{
  "unique-id": "email",
  "node-type": "system",
  "name": "Email Service",
  "description": "Sends order confirmations",
  "metadata": { "c4studio.tags": ["External"] }
}
```

And connect them:

```json
{
  "unique-id": "api-takes-payment",
  "description": "Takes payment through",
  "protocol": "HTTPS",
  "relationship-type": {
    "connects": { "source": { "node": "api" }, "destination": { "node": "payments" } }
  }
}
```

```json
{
  "unique-id": "api-sends-email",
  "description": "Sends confirmations through",
  "relationship-type": {
    "connects": { "source": { "node": "api" }, "destination": { "node": "email" } }
  }
}
```

CALM has no tags. `c4studio.tags` in `metadata` adds some, and the next step uses them for colour.

## Step 5: colours

Colours live in a theme file, not in the architecture, so many architectures can share them. To make one in the Studio, right-click `shop.architecture.json` in the file list, choose **New file…** and name it `shop.theme.json`. Paste this in and save, or use your own editor and save it as `shop/shop.theme.json`:

```json
{
  "name": "Acme",
  "elements": [
    { "tag": "Person", "shape": "Person", "background": "#08427b", "color": "#ffffff" },
    { "tag": "Software System", "background": "#1168bd", "color": "#ffffff" },
    { "tag": "Container", "background": "#438dd5", "color": "#ffffff" },
    { "tag": "CALM:database", "shape": "Cylinder", "properties": { "c4studio.legend": "Data store" } },
    { "tag": "External", "background": "#6b7280" }
  ]
}
```

Then open the architecture again, and name the theme in the `metadata` at the top:

```json
{ "c4studio.calm.theme": "shop.theme.json" }
```

Every node has a tag for its type, such as `CALM:database`. A later rule wins, so an external system is grey and the shop is blue. `c4studio.legend` is what the diagram's key says. A theme can do much more: see [Your own notation](notation.html).

To change a colour later, click a box, then **Details**, then **Edit style**. That edits the same theme, for every node of that type. With no theme yet, it makes one and names it for you.

## Step 6: a flow

A flow walks across relationships you already have. Add a `flows` list beside `nodes`:

```json
"flows": [
  {
    "unique-id": "checkout",
    "name": "Checkout",
    "description": "From the basket to a paid order",
    "transitions": [
      {
        "relationship-unique-id": "customer-uses-web",
        "sequence-number": 1,
        "description": "Confirms the basket"
      },
      {
        "relationship-unique-id": "web-calls-api",
        "sequence-number": 2,
        "description": "Places the order"
      },
      {
        "relationship-unique-id": "api-takes-payment",
        "sequence-number": 3,
        "description": "Takes the payment"
      },
      {
        "relationship-unique-id": "api-uses-db",
        "sequence-number": 4,
        "description": "Saves the paid order"
      },
      {
        "relationship-unique-id": "api-sends-email",
        "sequence-number": 5,
        "description": "Sends the confirmation"
      }
    ]
  }
]
```

It becomes a dynamic view with numbered steps. On a published site, a player steps through them.

## Step 7: a control

A control says what something must meet, and where the requirement is written. Add one to the `db` node, after its `metadata`:

```json
"controls": {
  "personal-data": {
    "description": "Customer names and addresses are encrypted at rest",
    "requirements": [
      {
        "requirement-url": "https://acme.example/controls/encryption-at-rest.json",
        "config": { "algorithm": "AES-256" }
      }
    ]
  }
}
```

In the Studio, choose the control from the **Perspective** list. What it covers stays bright and the rest fades.

The address names a JSON Schema for `config`, which says what an acceptable answer is. c4studio never opens it, but FINOS's own `calm validate` does. To use that too, keep the requirement beside the architecture as `shop/controls/encryption-at-rest.requirement.json`:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "Encryption at rest",
  "description": "Stored personal data is encrypted.",
  "type": "object",
  "properties": {
    "algorithm": { "enum": ["AES-256"] }
  },
  "required": ["algorithm"]
}
```

And say which address it stands for, as `shop/url-to-local-file-mapping.json`:

```json
{
  "https://acme.example/controls/encryption-at-rest.json": "controls/encryption-at-rest.requirement.json"
}
```

## Step 8: where it runs

A `network` node that holds others is a deployment node. Add two to `nodes`:

```json
{
  "unique-id": "cluster",
  "node-type": "network",
  "name": "Cluster",
  "description": "Runs the shop's applications",
  "metadata": { "technology": "Kubernetes" }
}
```

```json
{
  "unique-id": "database-server",
  "node-type": "network",
  "name": "Database server",
  "description": "Keeps the shop's data",
  "metadata": { "technology": "Amazon RDS" }
}
```

Then say what runs on each, in `relationships`:

```json
{
  "unique-id": "cluster-runs",
  "relationship-type": {
    "deployed-in": { "container": "cluster", "nodes": ["web", "api"] }
  }
}
```

```json
{
  "unique-id": "database-server-runs",
  "relationship-type": {
    "deployed-in": { "container": "database-server", "nodes": ["db"] }
  }
}
```

A deployment view appears.

## Step 9: choose your views

c4studio has made a view for everything, including a context view for each system you do not own. Keep the ones you want with two settings in the `metadata` at the top of the file:

```json
"c4studio.calm.viewFamilies": ["deployment", "flows"],
"c4studio.calm.views": [
  {
    "key": "overview",
    "type": "context",
    "scope": "shop",
    "title": "The shop and what it depends on"
  },
  {
    "key": "inside",
    "type": "containers",
    "scope": "shop",
    "title": "Inside the shop"
  },
  {
    "key": "payment",
    "type": "containers",
    "scope": "shop",
    "title": "Taking a payment",
    "include": ["web", "api", "payments"],
    "direction": "lr"
  }
]
```

- **`c4studio.calm.viewFamilies`** says which automatic views to keep: any of `landscape`, `context`, `containers`, `components`, `deployment` and `flows`. An empty list, `[]`, keeps none.
- **`c4studio.calm.views`** adds views of your own. `key` is a short name for links and file names, and `scope` is the node the view is about.
- **`include`** says what to show. Leave it out for everything a view of that type normally shows.
- **A flow is not written here.** It gets its view from the `flows` list, so keep `flows` in the first setting.

Save. The shop has five views now: your three, the checkout and the deployment. [Views of your own](calm-mapping.html#views-of-your-own-c4studiocalmviews) has every option.

## Step 10: check it

```bash
c4 check shop/shop.architecture.json     # is it well formed? Each problem at its line
c4 lint shop/shop.architecture.json      # is it a good model?
```

With the [CALM CLI](https://calm.finos.org/) installed, check it against the standard as well, from inside the folder. It opens the requirement from step 7, and would refuse a weaker algorithm:

```bash
cd shop
calm validate -a shop.architecture.json -u url-to-local-file-mapping.json
```

Try it: change `"node": "db"` to `"node": "database"` in `api-uses-db`, and run `c4 check` again. Change it back afterwards.

## Mistakes everyone makes once

- **A missing comma.** JSON needs one between items and none after the last. The Studio marks the place as you type.
- **A second system named after the file.** It holds the nodes that no system does. Add them to a `composed-of` relationship.
- **One id used twice.** Every node, relationship and flow needs its own.
- **Colours in the architecture.** They belong in the theme.

## Where next

- [Publishing tutorial](tutorial-publishing.html): add documents, decisions and records to this shop, and publish it as a website.
- [C4 mapping and views](calm-mapping.html): your own node types, and views of your own.
- [Checking and validating](calm-checks.html): fit an architecture to a pattern.
