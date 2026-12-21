# Publishing a site

`c4 publish` turns a workspace into a website: a page per view, documentation and decisions beside them, a page per element, and navigation between them. The site is plain HTML with every diagram inlined as SVG, so it works from a `file://` path, on a machine with no network, or on any static host. Nothing in it is script unless the template asks for interactive diagrams (below), and even then nothing is fetched from anywhere.

```bash
c4 publish shop.dsl -o site/
```

What the site holds, and how it is laid out, comes from a **template**. Without one, `c4 publish` uses `default`: a sidebar with an overview, every view, the documentation, the decisions and an index of elements. Three templates come with c4studio:

| Template | What it is |
| --- | --- |
| `default` | The sidebar site: overview, elements, views, documentation, decisions. |
| `architecture-view` | Tabs across the top, from what the business does to the decisions behind it: overview, capabilities, data flow, data lineage, context, containers, components, requirements, decisions and elements. It reads `capabilities.yaml`, `data-concepts.yaml` and a `requirements/` folder beside the workspace when they are there, and leaves a tab out when its file is missing. |
| `architecture-portal` | The same architecture as a product site, in the `corporate` theme, with interactive diagrams: a dashboard to open it, then capabilities, context, containers, components, flows, deployment, data flow, data lineage, requirements, decisions, documentation and elements. It reads the same files, and leaves out a tab with nothing to show. |

`c4 publish --list-templates` lists them. The repository's `samples/structurizr/architecture_view/` folder is a workspace with every file `architecture-view` and `architecture-portal` read; publish it to see each tab filled.

The [portal example](example-bank/index.html) on this site is `architecture-portal` at work: a fictional retail bank, published from `samples/structurizr/meridian_bank/`, with a four-level capability map and its gaps and overlaps, data concepts, requirements at every status, decisions with one superseded by another, and documentation. Its workspace names the template in its properties, so `c4 publish workspace.dsl` is all it takes.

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

## Records: requirements and the like

A `records` section publishes records kept in the project folder, such as requirements, risks or constraints: a table of them all, and a page each. Its `source`, relative to the workspace's folder, is either a folder of Markdown files or a CSV file:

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
- **Traceability.** `elements` names elements by identifier: the DSL identifier, or a CALM node's `unique-id`. A record links to their pages, and each element's page lists the records that name it, under the section's title. An identifier that names no element is a warning, and the publish goes on.
- **Mistakes stop the run.** A Markdown file without a header, an id YAML did not read as text, two records with one id, or a missing source (unless `optional: true`) is an error naming the file and the place, raised before anything is written.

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
