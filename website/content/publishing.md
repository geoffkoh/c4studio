# Publishing a site

`c4 publish` turns a workspace into a website: a page per view, documentation and decisions beside them, a page per element, and navigation between them. The site is plain HTML with every diagram inlined as SVG, so it works from a `file://` path, on a machine with no network, or on any static host. Nothing in it is script unless the template asks for interactive diagrams (below), and even then nothing is fetched from anywhere.

```bash
c4 publish shop.dsl -o site/
```

This page describes everything a site can have. To make one step by step, with documents, decisions and records, start with the [publishing tutorial](tutorial-publishing.html).

What the site holds, and how it is laid out, comes from a **template**. Without one, `c4 publish` uses `default`: a sidebar with an overview, every view, the documentation, the decisions and an index of elements. Three templates come with c4studio:

| Template | What it is |
| --- | --- |
| `default` | The sidebar site: overview, elements, views, documentation, decisions. |
| `architecture-view` | Tabs across the top, from what the business does to the decisions behind it: overview, capabilities, data flow, data lineage, context, containers, components, requirements, records, decisions and elements. It reads `capabilities.yaml`, `data-concepts.yaml` and a `requirements/` folder beside the workspace when they are there, and leaves a tab out when its file is missing. |
| `architecture-portal` | The same architecture as a product site, in the `corporate` theme, with interactive diagrams: a dashboard to open it, then capabilities, context, containers, components, flows, deployment, data flow, data lineage, requirements, records, decisions, documentation and elements. It reads the same files, and leaves out a tab with nothing to show. |

`c4 publish --list-templates` lists them. The repository's `samples/structurizr/complete/insurance-claims/` folder is a workspace with every file `architecture-view` and `architecture-portal` read; publish it to see each tab filled.

The [portal example](example-bank/index.html) on this site is `architecture-portal` at work: a fictional retail bank, published from `samples/structurizr/complete/meridian-bank/`, with a four-level capability map and its gaps and overlaps, data concepts, requirements at every status, decisions with one superseded by another, and documentation. Its workspace names the template in its properties, so `c4 publish workspace.dsl` is all it takes.

![The portal example's front page: counts of elements, views, relationships, capabilities, requirements and decisions; cards showing capability coverage and the status of requirements and decisions as coloured bars; and the key views to open](assets/images/publish-dashboard.jpg)

## Choosing a template

Name a template for a workspace with this property, or for one run with `c4 publish --template`, which wins:

```dsl
workspace "Shop" {
    properties {
        "c4studio.publish.template" "site-template"
    }
}
```

The value is a folder, relative to the workspace's folder, or the name of a template that comes with c4studio. A template folder holds:

- `template.yaml`, the site's structure (required);
- `page.html`, the frame every page is written in, with `$title`, `$stylesheet`, `$head`, `$nav`, `$subnav`, `$breadcrumbs`, `$content`, `$footer` and `$scripts` where c4studio fills them in (optional). `$head` belongs at the end of `<head>` and `$scripts` just before `</body>`; both are empty unless the template is interactive or has a theme. `$breadcrumbs` (home, the tab, the page) and `$footer` are filled in every layout, and only the `portal` frame places them;
- `site.css`, which replaces the stylesheet (optional).

`c4 publish --copy-template default site-template` writes all three into a new folder to start from. A `template.yaml`:

```yaml
name: Architecture site
layout: tabs              # or sidebar, or portal
sections:
  - title: Overview
    kind: overview
  - title: Context
    kind: views
    select: { type: [systemLandscape, systemContext] }
  - title: Containers
    kind: views
    select: { type: container }
  - title: Elements
    kind: catalogue
  - title: Documentation
    kind: docs
  - title: Decisions
    kind: decisions
```

- **Section kinds.** `overview` (the front page), `dashboard` (the front page as a dashboard, described below), `catalogue` (a page per element, and their index), `views` (a page per view), `docs` (the workspace's documentation), `decisions` (its decision records), `records` (requirements and other records kept beside the workspace), `capability-map` (which elements cover which business capabilities), `data-flow` (what data moves between what) and `data-lineage` (where each kind of data comes from). The last four are described below.
- **Choosing views.** A `views` section takes every view unless it has a `select`: `type` (one or a list) and `key` (one or a list of patterns such as `Billing*`). A box in a diagram links only to pages the site has: without a `catalogue` section, elements get no pages and nothing links to one.
- **Titles.** In the `sidebar` layout a title heads a group in the navigation; in `tabs` and `portal` it is a tab. Sections with the same title share one. A tab with several pages lists them down the side.
- **Mistakes stop the run.** An unknown key or kind, a title that YAML did not read as text (an unquoted `no` reads as false), or a `page.html` placeholder c4studio does not fill is an error naming the file and the place, such as `template.yaml: sections[2].kind: unknown kind`, and nothing is written.
- **Nothing runs.** A template only arranges what c4studio provides, so a template from someone else's repository is as safe to publish with as your own.

[Writing your own template](#writing-your-own-template), next, builds one step by step.

## Writing your own template

The bundled templates suit most workspaces. Write your own when a team wants its site arranged its way: the tabs it uses, the views it cares about, the records it keeps, its own notice at the top of every page. A template is a folder of plain files, and nothing in it runs, so it can live in the repository beside the workspace and be reviewed like any other change.

This walk-through builds a site for a payments team. The repository's `samples/structurizr/complete/meridian-bank/` workspace fills it, if you want to follow along.

### 1. Start from a copy

Copy the bundled template closest to what you want into a new folder beside your workspace:

```bash
c4 publish --copy-template architecture-portal site-template
```

You get `template.yaml`, `page.html` and `site.css`. **Delete `page.html` and `site.css` unless you mean to change them.** A template without them uses its layout's built-in frame and stylesheet, and those improve with each c4studio release; a copy stays as it was the day you made it. Most templates are only a `template.yaml`.

### 2. Lay out the sections

`template.yaml` names the template, picks a layout and lists the sections in the order they appear. In `tabs` and `portal`, each title is a tab:

```yaml
name: Payments team
layout: portal
interactive: true
theme: corporate
sections:
  - title: Overview
    kind: dashboard
  - title: Our systems
    kind: views
    select: { type: [systemContext, container], key: "Payments*" }
  - title: Flows
    kind: views
    select: { type: dynamic }
  - title: Requirements
    kind: records
    source: requirements
    optional: true
  - title: Risks
    kind: records
    source: risks.csv
    optional: true
  - title: Decisions
    kind: decisions
  - title: Elements
    kind: catalogue
```

- **The front page.** The first section is usually `overview` or `dashboard`, which writes the site's `index.html`. Use one or the other: a `dashboard` cannot sit beside another front page. Without either, the site opens at its first page.
- **Choose the views.** `select` narrows a `views` section by view `type` and by `key` pattern, and a view must match both. Patterns use `*` and `?` and are case-sensitive, so `Payments*` matches `PaymentsContext` and not `paymentsContext`. Leave `select` out to take every view. A view gets one page, so let each view match one section.
- **Keep the element pages.** Without a `catalogue` section, elements get no pages, so the boxes in a diagram link only to other views.
- **Several sections, one tab.** Sections with the same title share a tab, whose pages are listed down the side.

### 3. Point it at your project's files

A `records` or `capability-map` section reads a file or folder named by `source`, relative to the workspace's folder: [records](#records-requirements-and-the-like) from Markdown files or a CSV, a [capability map](#capability-map-which-elements-cover-which-capabilities) from `capabilities.yaml`. A `data-lineage` section may name a `glossary`. Each is described in its own section below.

Mark a section `optional: true` when not every workspace that uses the template has its file: the tab is left out instead of the run failing. In the example, a workspace with no `risks.csv` simply has no Risks tab. The data sections take `optional` too, and are then left out when the model names no data.

### 4. Choose the look

- **`interactive: true`** adds zoom, the details drawer, search and dynamic-view playback to every diagram, described under [Interactive diagrams](#interactive-diagrams). Leave it out for a site with no script at all.
- **`theme:`** names a bundled theme or a theme folder. A theme is the right place for colours, type and a logo, and works with any template; see [Themes](#themes).
- **`layout:`** is `sidebar` (navigation down the left), `tabs` (tabs across the top) or `portal` (tabs in an app bar, with breadcrumbs, cards and a footer).

### 5. Change the frame, if you need to

Keep `page.html` only to change what is around every page, such as a notice at the top. Start from the copy, which is the layout's built-in frame, and change it around the placeholders:

```html
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>$title</title>
<link rel="stylesheet" href="$stylesheet">
<style>.notice { background: #fef3c7; color: #78350f; padding: 6px 16px; }</style>
$head</head>
<body class="portal">
<div class="notice">Internal: Payments team. Ask in #payments-architecture.</div>
$nav
<div class="portal-body">$subnav<main>$breadcrumbs<div class="page">$content</div></main></div>
$footer
$scripts</body>
</html>
```

Keep `$head` last in `<head>` and `$scripts` last in `<body>`: an interactive or themed site puts its stylesheets and scripts there. Put any styles in the page, as here, or in `site.css`, and nothing outside the site's folder: a published site works offline, and a frame that loads a font or script from the web would break that. A `site.css` replaces the built-in stylesheet entirely, so keep one only to restyle the whole site; for colours, a theme is less to maintain.

### 6. Try it

Name the folder for one run, or in the workspace's properties for every run:

```bash
c4 publish workspace.dsl --template site-template -o site/
```

```dsl
workspace "Payments" {
    properties {
        "c4studio.publish.template" "site-template"
    }
}
```

A mistake stops the run before anything is written, naming the file and the place:

```text
Error: site-template/template.yaml: sections[5].kind: unknown kind "decision" (kinds: overview, dashboard, catalogue, views, docs, decisions, records, capability-map, data-flow, data-lineage)
```

Things worth fixing that need not stop the run, such as a record naming an element the model does not have, are printed as warnings and the site is written.

### 7. Share it

Commit the template folder beside the workspace. Anyone who publishes the workspace then gets the same site, and a CI job can publish it on every merge, as [CI and automation](ci.html) shows. To use one template for several workspaces, keep it in one place and give each workspace a relative path to it, such as `../site-template`.

## Documentation and decisions

A site has a page for each Markdown file and decision record the workspace names. In Structurizr DSL that is `!docs docs` and `!adrs decisions`, inside `workspace { }`; in CALM it is [two settings in `metadata`](calm.html#documentation-and-decisions). Pages follow the order of the file names, and each takes its title from its first heading.

**Images** are copied into the site. Name one by its path from the Markdown file, such as `![Stages](images/cut-over.svg)`: a PNG, JPEG, GIF, WebP or SVG file in the workspace's folder or beside the text. One that is missing, or outside both, is a warning. An image on the web is left as a link to the web, so it does not show offline.

**Links** to another of these files, such as `[the decision](../decisions/0001-use-one-hub.md)`, go to its page. This works between documentation, decisions and records kept as Markdown files. A link to a Markdown file the site makes no page of is a warning.

## Records: requirements and the like

A `records` section publishes records kept in the project folder, such as requirements, risks or constraints: a table of them all, and a page each. Its `source`, relative to the workspace's folder, is a folder of Markdown files, a CSV file, or a JSON or YAML file:

```yaml
  - title: Requirements
    kind: records
    source: requirements/     # or requirements.csv
    optional: true            # leave the tab out when the source is missing
```

Each Markdown file opens with a YAML header between `---` lines, as Jekyll, Hugo and Obsidian write them, and the text after it is the record's body:

```markdown
---
id: REQ-012
title: Pre-trade risk check under 5 ms
status: Accepted
elements: [riskEngine, oms]
owner: Risk
---

The pre-trade check must answer within 5 ms at the 99th percentile.
```

- **Fields.** `id` (the file's name when left out), `title`, `status`, `elements` and `description`. Any other field, such as `owner`, is shown on the record's page. Records from a folder are listed by id, with numbers in order: `REQ-2` before `REQ-10`. Subfolders are read too, except ones whose names start with a dot.
- **CSV.** The columns `id,title,status,elements,description`, with `elements` separated by `;`, as Jira or DOORS export them. Any other column is shown on the record's page. Rows keep the file's order.
- **JSON or YAML.** One file with a list of `records`, in the words FINOS CALM uses for a node. CALM has no such file of its own, so its tools do not check this one.

  ```json
  {
    "records": [
      {
        "unique-id": "ASM-008",
        "record-type": "assumption",
        "name": "Instructions arrive within a second",
        "description": "The router is sized for it. Load tests in April will say.",
        "status": "Assumed",
        "metadata": { "owner": "Platform" }
      }
    ]
  }
  ```

  Only `unique-id` is required. `elements` is a list of identifiers, as above. Everything in `metadata` is shown on the record's page. Any other key is an error, so a misspelt one is found. Records keep the file's order.
- **Traceability.** `elements` names elements by identifier: the DSL identifier, or a CALM node's `unique-id`. A record links to their pages, and each element's page lists the records that name it, under the section's title. An identifier that names no element is a warning, and the publish goes on.
- **Mistakes stop the run.** A Markdown file without a header, an id YAML did not read as text, two records with one id, or a missing source (unless `optional: true`) is an error naming the file and the place, raised before anything is written.

### What a badge stands for

A record explains the [badges](notation.html#badges-c4studiobadges) that have its id. Put `"c4studio.badges" "ASM-008"` on an element or a relationship, and the record `ASM-008` is linked to it without listing it under `elements`:

- **A click on the badge** opens the record at the side of the diagram: its title, status, description, details and where it applies. A click on one that stands for several, such as `OPN-002 +2`, opens them all. This needs an [interactive](#interactive-diagrams) template.
- **The record's page** lists every element and relationship with the badge.
- **The element's page** lists its badges, each a link to its record, in any template with a `records` section.
- **A badge with no record** is a warning, in a site that has records.

The bundled `architecture-portal` and `architecture-view` templates read `records.json` beside the workspace, when there is one, as a **Records** tab. [An example](example-calm/index.html), published from the FINOS CALM file in `samples/notation/`, has six records.

![A record open beside a diagram: a risk, its status, its owner and impact, and the relationship it applies to](assets/images/publish-record.jpg)

## Capability map: which elements cover which capabilities

A `capability-map` section draws the business's capabilities and the elements that provide them, so gaps and overlaps show at a glance. The capabilities live in a YAML file beside the workspace, written as nesting, one to four levels deep:

```yaml
  - title: Capability footprint
    kind: capability-map
    source: capabilities.yaml
```

```yaml
capabilities:
  - name: Trading
    children:
      - name: Order execution
        id: trade.exec            # optional
        description: Routing and filling client and house orders.
        children:
          - name: Smart order routing
            children:
              - name: Venue selection     # level 4
  - name: Risk                    # one level is fine
```

Elements claim capabilities with the `capability` property, naming them by id or by name, separated by commas:

```dsl
workspace "Fund" {
    model {
        ems = softwareSystem "Execution Management System" {
            properties {
                "capability" "trade.exec, Venue selection"
            }
        }
    }
}
```

- **Levels.** How deep a capability sits is its level; you never write it down. Branches may differ in depth. A fifth level is an error naming its place.
- **Names and ids.** Names and ids are matched ignoring case and surrounding spaces. An `id` is optional. Two capabilities without ids may not share a name, since a claim could not say which; give one an `id`. Capabilities that share a name and both have ids are fine, but a claim must use the id.
- **Claims roll up.** Claiming *Venue selection* also counts toward the three capabilities above it.
- **The pages.** The tab opens on the top two levels as nested boxes, each shaded by how many elements claim it, directly or through a capability under it. Every capability has a page showing the three levels below it, the elements that claim it directly, and those that claim something under it. The level-1 capabilities are listed down the side. A capability nothing claims is a **gap**, drawn dashed; one that several elements claim directly is an **overlap**, marked on its left edge. Each element's page lists the capabilities it claims.
- **Where a capability lives.** Every capability that something claims also gets a diagram: the elements that realise it, drawn in full, and what they work with, faded. A claim inside a box is drawn as that box, and something in another system is drawn as that system, as a view would draw it. The diagram is built for the site, so it has no layout file.
- **Unknown claims.** A name or id in a `capability` property that is not in the map, or that names two capabilities, is a warning, and the publish goes on.

## Data flow and data lineage

Two sections read what data your relationships carry. Name the data concepts a relationship carries with its `data` property, written in the direction the data moves, and mark the element that is the system of record for a concept with `data.owns`:

```dsl
workspace "Fund" {
    model {
        oms = softwareSystem "OMS" {
            properties {
                "data.owns" "Order"
            }
        }
        ems = softwareSystem "EMS"
        lake = softwareSystem "Data Lake"
        oms -> ems "Releases orders" "FIX" {
            properties {
                "data" "Order"
            }
        }
        ems -> lake "Archives" "S3" {
            properties {
                "data" "Order, Fill"
            }
        }
    }
}
```

```yaml
  - title: Data flow
    kind: data-flow
    level: container          # or system
  - title: Data lineage
    kind: data-lineage
    glossary: data-concepts.yaml   # optional
```

- **Data flow.** One diagram of every element at the section's `level` that has a relationship carrying data, and every such relationship, each line labelled with what it carries rather than its description. Relationships inside a container are lifted to it, as views lift them, and lines between the same two boxes are merged. Two boxes with the same name are told apart by what holds them, such as "OMS: API". A table of the flows follows. A dynamic view with `"c4studio.publish.dataFlow" "true"` in its `properties` gets a page of its own in the tab, drawn as declared.
- **Data lineage.** A glossary of every concept, then a page each: its system of record, a diagram of what carries it, and each step traced from the system of record (into it, inside it, read from it, or from a copy some steps away), then who reads it. It flags a concept with no system of record or with more than one, elements that read it from a copy rather than from the system of record, and a concept nothing carries. Anything inside a system of record counts as it, so a container reading its own system's data reads from the system of record.
- **The glossary.** An optional YAML file describing concepts: `concepts:`, each with a `name` and optionally a `description` and a `classification`, such as `PII`. Concepts are matched ignoring case and extra spaces, and are spelled as the glossary spells them. Without `optional: true`, a glossary that is named but missing stops the run.
- **Element pages.** Each element lists the concepts it keeps, sends or receives, under the section's title.
- **Drawn fresh.** These diagrams are built for the site, so they have no layout file; the dynamic views keep theirs.
- **Nothing to show.** With `optional: true`, a `data-flow` section is left out when no relationship carries data, and a `data-lineage` section when the model names no data at all. Without it, the tab says how to add some.

## Interactive diagrams

Add `interactive: true` to a `template.yaml` and every diagram in the site can be zoomed and clicked:

```yaml
name: Architecture site
layout: tabs
interactive: true
sections:
  - title: Containers
    kind: views
```

- **Zoom and pan.** The buttons above a diagram zoom in and out, fit it to its frame and fill the window. ⌘ or Ctrl with the scroll wheel, or a trackpad pinch, zooms where the pointer is; a plain scroll still scrolls the page. Drag to pan. With the diagram focused, `+`, `-` and `0` zoom and fit, and the arrow keys pan.
- **Details.** A click on a box opens a panel at the side with what the site knows about the element: its description, the capabilities it realises (with those of anything inside it), what it uses and what uses it, the data it keeps, sends and receives, the records that name it, its properties and the views that draw it. A click on a line shows the relationship and the data it carries. ⌘ or Ctrl and a click still follows the box's link.
- **Hover.** Pointing at a box lights it, its lines and what they lead to, and sets its lines moving in the direction they run.
- **Capabilities.** When the template has a `capability-map` section, the layers button colours every box by the top-level capability it serves, or lights the boxes that realise one capability and fades the rest. A capability's own page opens with that capability lit.
- **Steps and flows.** A dynamic view gets a player that steps through its numbered interactions, each step's text as a caption. On data-flow and data-lineage pages the lines move the way the data goes.
- **Search.** `/` or ⌘/Ctrl + K searches elements, capabilities and pages. An element the page draws is selected in place.
![A capability page in the portal example. The diagram shows the systems that realise Payments, ringed, with the systems they work with faded around them. The Payments Hub is selected, so it and its neighbours stand out, and the panel at the side lists its description, links to zoom in, the capabilities it realises and the views that draw it](assets/images/publish-capability.jpg)

![A dynamic view of a card payment, three steps in: the steps so far are drawn, the third highlighted, the rest faded, and the player under the diagram reads "Step 3 of 6: Scores the transaction"](assets/images/publish-flow.jpg)

- **Still self-contained.** The viewer is c4studio's own, copied into the site as `assets/viewer.js` and `assets/viewer.css` with the model it reads, `model.js`. It loads nothing and works from a `file://` path. A template cannot bring script of its own. Without script, every page is the same drawing with every box a link, and nothing moves for a reader whose system asks for reduced motion.

## The portal layout and the dashboard

`layout: portal` dresses the tabs layout as a product site: an app bar with the workspace's logo and name and, on an interactive site, the search box; the tabs beneath it; a tab's pages listed in a card down the side; breadcrumbs above the page; the page itself in a card; and a footer. Its colours, type, corners and shadows are a theme's tokens, so it takes any theme, and reads well without one. `architecture-portal` is this layout with every section and the `corporate` theme; the [portal example](example-bank/index.html) shows it.

```yaml
name: Architecture portal
layout: portal
interactive: true
theme: corporate
sections:
  - title: Overview
    kind: dashboard
  - title: Capabilities
    kind: capability-map
    source: capabilities.yaml
    optional: true
  - title: Containers
    kind: views
    select: { type: container }
```

A `dashboard` section writes the front page as a dashboard:

- **Counts.** The elements by kind, the views and how many elements they draw, the relationships, and one count for each section that reports one.
- **Cards.** A card for each section with a state to show. A capability map shows how many capabilities are realised, its gaps and overlaps, and a bar for each top-level capability. Records and decisions show their statuses as a bar, coloured by what the status says: accepted, approved, implemented, done and met read as settled; proposed, draft, open and in progress as pending; rejected, superseded, deprecated and not met as closed. The heading counts the settled ones, such as "3 of 4 accepted".
- **Key views.** Up to six views to open, the widest first: landscape, context, container, dynamic, deployment, component.
- **One front page.** A site has one: a template with a `dashboard` section has no `overview` section, and the other way round.

## Themes

A theme sets how a site looks: its colours, its type, the corners and shadows of its panels. It changes nothing about what the site holds, so one template can be published in a house style. Three come with c4studio:

| Theme | What it is |
| --- | --- |
| `corporate` | Light, with a navy header and Inter. |
| `slate` | Neutral greys with a teal accent and Inter. |
| `midnight` | Dark, with diagrams on light paper and Inter. |

![The portal example published with the midnight theme: a dark page with the capability map's boxes in deep blue and the same tabs, side list and breadcrumbs](assets/images/publish-midnight.jpg)

Choose one with `c4 publish --theme`, the workspace property `c4studio.publish.theme`, or a `theme:` line in the template's `template.yaml`, in that order of precedence. Without any, the site keeps its template's own look. `c4 publish --list-themes` lists them, and `c4 publish --copy-theme corporate my-theme` writes one into a new folder to change.

A theme folder holds:

- `theme.yaml`: its `name`, a one-line `description`, its `mode` (`light` or `dark`) and the `fonts` it uses that come with c4studio (`inter`);
- `theme.css`: design tokens, and any rules of its own;
- any file `theme.css` refers to, such as a logo, which is copied into the site beside it.

```yaml
name: House style
description: Our colours.
mode: light
fonts: [inter]
```

```css
:root {
  --c4-font: "Inter Variable", system-ui, sans-serif;
  --c4-accent: #6d28d9;
  --c4-header-bg: #1e1b4b;
  --c4-header-text: #ede9fe;
  --c4-header-accent: #ffffff;
}
```

- **Tokens.** `--c4-font`, `--c4-bg` (the page), `--c4-surface` (panels and tables), `--c4-subtle` (table headings, code, chips), `--c4-canvas` (behind a diagram), `--c4-text`, `--c4-muted`, `--c4-border`, `--c4-accent` and `--c4-on-accent` (text on it), `--c4-nav-bg`, `--c4-header-bg`, `--c4-header-text`, `--c4-header-muted`, `--c4-header-accent`, `--c4-header-border`, `--c4-radius`, `--c4-shadow`, `--c4-cap-1` to `--c4-cap-8`, the colours of the capability lens, and `--c4-good`, `--c4-warn`, `--c4-bad` and `--c4-neutral`, the dashboard's status colours. Set the ones you care about; the rest keep the site's own.
- **Diagrams keep their colours.** A box's colour comes from the model's styles and means something there, so a theme frames diagrams rather than recolouring them. `midnight` draws them on light paper.
- **Inter.** The fonts a theme names are copied into the site with their licence (Inter is under the SIL Open Font License), so the site never reaches a font host.
- **Self-contained, checked.** `theme.css` may refer only to files in its own folder and to `data:` URIs. An `@import`, or any address with a scheme or a host, stops the run with an error naming the file, and so does a `url()` naming a file the folder does not have.
