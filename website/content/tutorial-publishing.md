# Publishing tutorial

This page turns a model into a website that people will read: pages of explanation, decisions, requirements and open risks beside the diagrams. Everything is a text file in git, next to the model.

It continues with the online shop from the [Structurizr tutorial](tutorial.html) or the [CALM tutorial](tutorial-calm.html). Either will do, and only two steps differ. To start from here instead, copy `samples/online-shop/` from the repository, which has the finished shop in both languages.

See the result first, published from each: [the shop in Structurizr DSL](example-shop/index.html) and [the shop in CALM](example-shop-calm/index.html).

## Step 1: publish what you have

```bash
c4 publish workspace.dsl -o site/
c4 publish shop.architecture.json -o site/     # or the CALM file
```

Open `site/index.html`. There is a page for each view and each element, and no server is needed. `c4 publish` draws with Node.js, so that must be installed.

## Step 2: choose the portal template

A **template** decides what tabs a site has. `architecture-portal` has a dashboard, tabs across the top, and diagrams you can zoom and click. Name it in the model, so everyone who publishes gets the same site.

In Structurizr DSL, inside `workspace { }`:

```dsl
workspace "Acme Shop" "How Acme sells online" {
    properties {
        "c4studio.publish.template" "architecture-portal"
    }
}
```

In CALM, in the `metadata` at the top of the file:

```json
{ "c4studio.publish.template": "architecture-portal" }
```

Publish again. A tab with nothing to show is left out, and the next steps fill more of them.

## Step 3: write the first document

Documentation is Markdown in a folder. Each file is a page, in order of file name, and its first heading is its title. Save this as `docs/01-overview.md`:

```markdown
# Overview

Acme sells to customers through one web shop. This page is for anyone who needs
to know how it works. The diagrams beside it show the same thing in boxes.

- **Customers** browse and pay in the web app.
- **The Orders API** owns every order from the basket to the receipt.
- **The payment provider** takes the money. Acme never sees a card number.

Next: [how a checkout works](02-checkout.md).
```

Then name the folder. In Structurizr DSL, at the top of the workspace:

```dsl
workspace "Acme Shop" "How Acme sells online" {
    !docs docs
}
```

In CALM, in the same `metadata`:

```json
{ "c4studio.calm.docs": "docs" }
```

What makes a good first page:

- **Say who it is for,** and what they will know at the end.
- **Do not describe the boxes.** The diagrams do that. Write what they cannot show: why, what happens when something fails, what is about to change.
- **Keep it short.** Several pages with clear titles are easier to find than one long page.

## Step 4: add a picture and links

Save this as `docs/02-checkout.md`:

```markdown
# How a checkout works

![Basket, payment, order saved, confirmation sent](images/checkout.svg)

1. The customer confirms the basket.
2. The Orders API takes the payment.
3. It saves the order only once the payment has gone through.
4. It sends the confirmation.

If the payment provider is down, no order is taken. We chose that on purpose:
see [take payment before saving an order](../decisions/0002-take-payment-before-saving-an-order.md).
```

Save any picture as `docs/images/checkout.svg`, or copy the one in the repository's sample.

- **A picture** is named by its path from the Markdown file. `c4 publish` copies it into the site.
- **A link to another Markdown file** goes to its page, in the site and in the Studio. It also works when somebody reads the files on GitHub.
- **A wrong path is reported.** `c4 publish` warns of a picture that is missing and a link that leads to no page.

The decision this page links to comes next.

## Step 5: record a decision

A **decision record** says what was decided and why, so nobody has to ask again. One file is one decision, numbered. Save this as `decisions/0001-save-orders-first.md`:

```markdown
# 1. Save orders first

Date: 2026-03-02

## Status

Superseded by [2. Take payment before saving an order](0002-take-payment-before-saving-an-order.md)

## Context

A customer who has filled a basket should not lose it when something fails.

## Decision

The Orders API saves the order, then takes the payment.

## Consequences

Orders that were never paid for have to be found and cancelled.
```

And the one that replaced it, as `decisions/0002-take-payment-before-saving-an-order.md`:

```markdown
# 2. Take payment before saving an order

Date: 2026-05-18

## Status

Accepted

Supersedes [1. Save orders first](0001-save-orders-first.md)

## Context

One order in forty was saved and never paid for. Staff cancelled them by hand.

## Decision

The Orders API takes the payment first, and saves the order when it succeeds.

## Consequences

Every saved order is paid for. When the payment provider is down, the shop
takes no orders.
```

Name the folder, beside the documentation:

```dsl
workspace "Acme Shop" "How Acme sells online" {
    !docs docs
    !adrs decisions
}
```

```json
{ "c4studio.calm.adrs": "decisions" }
```

- **Never rewrite an accepted decision.** Write a new one, and mark the old one `Superseded by`. The site shows each status, and links the two.
- **Consequences are the useful part.** Put the bad ones in too.
- This is the format the `adr-tools` command writes. MADR and Log4brains files are read as well.

## Step 6: write a requirement

The portal reads a folder called `requirements` beside the model. Each file opens with a few fields. Save this as `requirements/REQ-001.md`:

```markdown
---
id: REQ-001
title: A checkout takes under three seconds
status: Accepted
elements: [web, api]
owner: Shop team
---

From confirming the basket to seeing the order number, for 95 of every 100
customers. The payment provider's own time is included.
```

`elements` names what must meet it: the identifiers in the DSL, or each node's `unique-id` in CALM. The requirement's page links to them, and each of their pages lists the requirement.

## Step 7: explain your badges

Some things are not settled: a risk, an assumption, an open question. Mark them on the diagram with a **badge**, and keep what the badge means in one file. Save this as `records.json`:

```json
{
  "records": [
    {
      "unique-id": "ASM-001",
      "record-type": "assumption",
      "name": "One region is enough",
      "description": "All customers are in one country, so the shop runs in one region.",
      "status": "Assumed",
      "metadata": { "owner": "Shop team", "checked by": "Yearly review" }
    },
    {
      "unique-id": "RSK-001",
      "record-type": "risk",
      "name": "There is one payment provider",
      "description": "When it is down, the shop takes no orders.",
      "status": "Open",
      "metadata": { "owner": "Finance", "impact": "High" }
    }
  ]
}
```

Put the ids on the diagram. In Structurizr DSL, on an element or a relationship:

```dsl
// in: model
shop = softwareSystem "Acme Shop" {
    api = container "Orders API" "Takes and tracks orders" "Python" {
        properties {
            "c4studio.badges" "ASM-001"
        }
    }
}
payments = softwareSystem "Payment Provider"
api -> payments "Takes payment through" "HTTPS" {
    properties {
        "c4studio.badges" "RSK-001"
    }
}
```

In CALM, in the `metadata` of a node or a relationship:

```json
{ "c4studio.badges": ["RSK-001"] }
```

Publish, open the Containers tab and click a badge. The record opens at the side. The Records tab lists them all, and a badge with no record is a warning.

![The shop's containers with the badge RSK-001 clicked: the relationship it is on stands out, and a panel at the side shows the risk, its status, its owner and where it applies](assets/images/publish-record.jpg)

## Step 8: read it before you share it

The Studio shows the documents and decisions too, and reloads as you save:

```bash
c4 webapp .
```

Then check the model, and publish once more. Read what `c4 publish` prints: a warning names each picture, link or badge that leads nowhere.

```bash
c4 lint workspace.dsl
c4 publish workspace.dsl -o site/ --clean
```

`--clean` empties the folder first, so a page you renamed does not stay behind.

## Step 9: make it look like yours

A **theme** changes colours and type, and nothing else. Try one:

```bash
c4 publish workspace.dsl -o site/ --theme midnight
c4 publish --copy-theme corporate our-theme      # a folder to change
```

To change the tabs, copy the template and edit its list of sections. [Writing your own template](publishing.html#writing-your-own-template) goes through it.

## Step 10: put it on the web

The site is a folder of files, so any web server or file share will do. To publish it on GitHub Pages each time `main` changes, add the workflow in [Publish the model to GitHub Pages](ci.html#publish-the-model-to-github-pages). The examples on this site are published that way.

Commit the model, `docs/`, `decisions/`, `requirements/` and `records.json`. Do not commit `site/`: it is made from them.

## Where next

- [Publishing a site](publishing.html): every section a template can have, capability maps and data lineage among them.
- [Your own notation](notation.html): badges by kind, boundaries, shapes and signs.
- [Portal example](example-bank/index.html): a larger site, for a fictional bank.
