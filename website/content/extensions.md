# Custom properties

c4studio reads the standard Structurizr DSL. This page covers what it adds on top: a handful of properties that change how diagrams are laid out and drawn, files that sit beside the workspace, and the few places where c4studio behaves differently from Structurizr's own tools.

**Nothing here changes the grammar.** Every addition is either an ordinary Structurizr `properties` entry, which other tools ignore, or a file beside the workspace. A workspace that uses them still opens in structurizr.com, Structurizr Lite or the Structurizr CLI.

## At a glance

| Addition | Kind | What it does |
| --- | --- | --- |
| `c4studio.autolayout` | Element property | Lays out the children of a boundary in their own direction. |
| `c4studio.autolayout.<group>` | View property | The same, for a group inside a view. |
| `c4studio.layout.engine` | View or workspace property | Picks the auto-layout engine: `elk` (default) or `dagre`. |
| `c4studio.legend` | Style property | Replaces the legend label for elements or relationships with that style. |
| `c4studio.badge` | Element style property | Colours the properties badge for elements with that tag. |
| `c4studio.iconTint` | Element style property | Draws a one-colour icon in the box's text colour, or a colour you name. |
| Theme files | `theme` with a path | Inlined at parse time, so they work offline. Icons become `data:` URIs. |
| `c4studio.lint.json` | File beside the workspace | Which built-in checks `c4 lint` runs. See [Linting and model rules](linting.html). |
| `c4studio.schema` | Workspace property | Names a model schema: your own rules, such as "every firewall rule has an id", checked by `c4 lint` and marked in the Studio. See [Linting and model rules](linting.html#your-own-rules-a-model-schema). |
| `c4studio.publish.template` | Workspace property | The template `c4 publish` builds the site with: which sections, in what order, in a sidebar or under tabs. |
| `c4studio.publish.dataFlow` | Dynamic view property | `"true"` gives the view a page in a published site's data-flow tab. |
| `<workspace>.layout.json` | File beside the workspace | Your arrangement of each view: per-user, never committed. |
| Dynamic perspectives | Behaviour | A perspective's `url` supplies its value live, when you allow it. |
| `c4studio.calm.mappingFile` | CALM architecture metadata | Draws a FINOS CALM architecture with your own C4 mapping file instead of FINOS's default. |
| `c4studio.calm.viewFamilies` | CALM architecture metadata | Which of the created views a CALM architecture gets. |
| `c4studio.calm.theme` | CALM architecture metadata | Styles a CALM architecture with Structurizr theme files, such as a house theme shared with your DSL workspaces. |

## Layout direction per boundary: `c4studio.autolayout`

A view's `autoLayout` sets one direction for the whole diagram. A software system or container drawn as a boundary can set its own direction for its children with this property: `tb` (top to bottom), `bt`, `lr` (left to right) or `rl`.

Groups have no properties of their own, so a group's direction goes in the **view's** `properties`, keyed by the group's name.

```dsl
workspace "Layout hints" {
    model {
        user = person "User"
        shop = softwareSystem "Shop" {
            properties {
                "c4studio.autolayout" "lr"
            }
            web = container "Web" "Storefront" "React"
            group "Backend" {
                api = container "API" "Orders" "Python"
                worker = container "Worker" "Fulfilment" "Python"
                db = container "Database" "Orders and stock" "PostgreSQL"
            }
        }
        user -> web "Shops using"
        web -> api "Calls"
        api -> db "Reads and writes"
        worker -> db "Polls"
    }
    views {
        container shop Containers {
            include *
            autoLayout tb
            properties {
                "c4studio.autolayout.Backend" "tb"
            }
        }
    }
}
```

The diagram as a whole runs top to bottom, the Shop boundary arranges its children left to right, and the Backend group stacks its three containers vertically.

## Layout engine: `c4studio.layout.engine`

When a view says `autoLayout`, or you have not arranged it yet, c4studio decides where every box and line goes. It can do that with either of two layout engines, both open-source libraries:

- **ELK** (the Eclipse Layout Kernel), the default, lays out the whole nesting in one pass. It routes each line around the boxes at right angles and places each label beside its line rather than on top of it, which keeps busy views readable, deployment views with deeply nested nodes and long labels such as firewall rules most of all.
- **dagre** lays out one boundary at a time. It is quick and gives compact diagrams for small context and container views. Earlier releases used it by default.

The quickest way to compare them is the Studio's **Reset layout** menu: **With dagre** and **With ELK** redraw the current view with that engine. To make the choice permanent, set the property.

Set the engine for every view in the workspace's `properties`, and override it in a view's own:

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
        }
    }
}
```

- `autoLayout` direction and spacing apply under either engine, and so do `c4studio.autolayout` hints.
- The engine only places what has no saved position. To see a view you have already arranged under the other engine, use **Reset layout → With dagre** (or **With ELK**) in the Studio, or `c4 render --no-layout --layout-engine dagre`.
- A value other than `dagre` or `elk` falls back to ELK, and `c4 lint` reports it.
- ELK's lines are saved with the layout, and `c4 render` draws them too. A line keeps ELK's route until you move or resize a box at either end of it; it then follows the toolbar's line style again. Choosing a line style hands every line back to that style. A route you drag into shape yourself is yours, and stays.
- A line into a boundary with its own `c4studio.autolayout` direction keeps the automatic line, because ELK lays that boundary out on its own and its route stops at the boundary.

## Legend labels: `c4studio.legend`

Every diagram c4studio draws carries a legend of the styles it actually uses. By default a row is labelled with the style's tag. `c4studio.legend` replaces that label with a sentence, which helps when a tag such as `Legacy` or `PCI` means something specific to your organisation.

```dsl
// in: views
styles {
    element "Container" {
        background #438dd5
        color #ffffff
        properties {
            "c4studio.legend" "Something we build and run"
        }
    }
    relationship "Relationship" {
        properties {
            "c4studio.legend" "Synchronous call"
        }
    }
}
```

## Badge colour: `c4studio.badge`

In the Studio, an element that has `properties` shows a small ⓘ badge in its corner. Click it to open the element's details. The badge takes the element's text colour by default. `c4studio.badge` on an **element style** sets it per tag, as `#rgb` or `#rrggbb`. The "i" is drawn black or white, whichever is readable on the colour you choose.

```dsl
// in: views
styles {
    element "Database" {
        shape Cylinder
        properties {
            "c4studio.badge" "#ffcc00"
        }
    }
}
```

A value that is not a hex colour is ignored on the diagram, and `c4 lint` reports it as `invalid-badge-colour`.

## Icon tint: `c4studio.iconTint`

A one-colour glyph, the kind in Tabler or Font Awesome, is drawn black whatever the box, which disappears on a dark fill. `c4studio.iconTint` paints the icon in one colour and keeps its shape:

- `true` uses the element's text colour, so the glyph matches the label;
- a hex colour, such as a brand colour, uses that colour;
- `false` turns off a tint a broader style set.

```dsl
// in: views
styles {
    element "Message Bus" {
        icon "icons/outline/Queue.svg"
        properties {
            "c4studio.iconTint" "true"
        }
    }
}
```

It is opt-in because a multi-colour icon, such as a cloud vendor's, would flatten to a silhouette. The exception is an SVG that paints only in `currentColor`, as Tabler, Lucide and Feather icons do: that colour means "the colour around me", which an image cannot otherwise get, so such an icon is tinted to the text colour without being asked. `false` still turns it off. Exports, `c4 render` and the VS Code preview draw it the same way. Upstream Structurizr ignores the property and draws the icon as it is. Any other value is ignored on the diagram, and `c4 lint` reports it as `invalid-icon-tint`.

## Theme files that work offline

Structurizr themes are usually URLs. c4studio fetches and caches those, and also accepts a **path to a theme file**, resolved against the workspace file:

```dsl
// in: views
theme "themes/corporate.json"
```

A theme file is inlined when the workspace is parsed, and every relative `icon` in it becomes a `data:` URI. Icon paths are relative to the *theme* file, so a theme folder can be copied around whole. Nothing is fetched, so a file theme works offline in the Studio, `c4 render`, `c4 publish` and the VS Code preview.

As with fetched themes, the workspace's own styles always win, whatever order the lines are in. A missing or malformed theme file is a warning (`theme-not-found` or `invalid-theme`) and the diagram renders without it. `c4 lint` does not report a theme's unused tags, because a theme is a library.

## Lint configuration and model rules: `c4studio.lint.json` and `c4studio.schema`

Two files beside the workspace control `c4 lint`:

- **`c4studio.lint.json`** switches the built-in checks on and off, and sets naming conventions.
- **A model schema**, named by the workspace property `c4studio.schema`, holds your own rules: properties, tags and relationships that kinds of element must have, such as "every container names its owning team".

```dsl
workspace "Acme Shop" {
    properties {
        "c4studio.schema" "shop.schema.json"
    }
    model {
        shop = softwareSystem "Acme Shop"
    }
}
```

Both are covered step by step in [Linting and model rules](linting.html).

## Site templates: `c4studio.publish.template`

`c4 publish` builds its site from a **template**: which sections the site has, in what order and under which titles, and whether the navigation runs down the side or across the top as tabs. Without one it uses `default`, the site it has always written. `c4 publish --list-templates` lists the templates that come with c4studio.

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
- `page.html`, the frame every page is written in, with `$title`, `$stylesheet`, `$nav`, `$subnav` and `$content` where c4studio fills them in (optional);
- `site.css`, which replaces the stylesheet (optional).

`c4 publish --copy-template default site-template` writes all three into a new folder to start from. A `template.yaml`:

```yaml
name: Architecture site
layout: tabs              # or sidebar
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

- **Section kinds.** `overview` (the front page), `catalogue` (a page per element, and their index), `views` (a page per view), `docs` (the workspace's documentation), `decisions` (its decision records), `records` (requirements and other records kept beside the workspace), `capability-map` (which elements cover which business capabilities), `data-flow` (what data moves between what) and `data-lineage` (where each kind of data comes from). The last four are described below.
- **Choosing views.** A `views` section takes every view unless it has a `select`: `type` (one or a list) and `key` (one or a list of patterns such as `Billing*`). A box in a diagram links only to pages the site has: without a `catalogue` section, elements get no pages and nothing links to one.
- **Titles.** In the `sidebar` layout a title heads a group in the navigation; in `tabs` it is a tab. Sections with the same title share one. A tab with several pages lists them down the side.
- **Mistakes stop the run.** An unknown key or kind, a title that YAML did not read as text (an unquoted `no` reads as false), or a `page.html` placeholder c4studio does not fill is an error naming the file and the place, such as `template.yaml: sections[2].kind: unknown kind`, and nothing is written.
- **Nothing runs.** A template only arranges what c4studio provides, so a template from someone else's repository is as safe to publish with as your own.

### Records: requirements and the like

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

### Capability map: which elements cover which capabilities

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
- **Unknown claims.** A name or id in a `capability` property that is not in the map, or that names two capabilities, is a warning, and the publish goes on.

### Data flow and data lineage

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

## Layout files: `<workspace>.layout.json`

The DSL describes the model. It does not describe where you dragged each box. When you arrange a view in the Studio, the positions go in a file beside the workspace, `shop.layout.json` for `shop.dsl`, together with the size of any box you resized, each view's line style, line routes, label offsets, collapsed and expanded elements, moved titles and legends, and named layouts.

- The file is **per-user UI state**, so add `*.layout.json` to `.gitignore`.
- `c4 render`, `c4 publish` and the VS Code preview honour it, so your exports match what you arranged. `--no-layout` ignores it, which gives the same output on any machine.
- It is keyed by view key, so give every view an explicit key.

Structurizr keeps layout inside workspace JSON instead. c4studio keeps your DSL free of coordinates, which keeps diffs readable.

A workspace `.json` file that Structurizr has laid out is drawn the way Structurizr drew it, in the Studio, `c4 render` and `c4 publish`. That covers element positions, line bend points, and box sizes, which are 450×300 unless an element style sets `width` or `height`. Text in those boxes is Structurizr's size too: 24px descriptions unless a style sets `fontSize`, with the name larger and the metadata smaller, centred in the box. Boundaries are fitted around their contents, because Structurizr stores no position for them. A view with `automaticLayout`, or with every element at 0,0, which is what Structurizr writes for a view nobody arranged, is laid out afresh, as Structurizr itself does. A `.layout.json` file beside the JSON still wins over the layout inside it. `c4 export` writes element positions and bend points back out.

## Dynamic perspectives

A [perspective](dsl-reference.html#9-perspectives) can carry a `url`. In c4studio, a perspective with a `url` has its value **read from that URL**, so a badge can show live data such as an on-call team or a security rating.

```dsl
// in: model
api = softwareSystem "Payments API" {
    perspectives {
        perspective "On call" {
            description "The team paged for this service"
            url "https://status.example.com/oncall/payments"
        }
    }
}
```

This is **off by default**. Start the Studio with `c4 webapp <path> --dynamic-perspectives` to allow it. Only `http` and `https` are followed, at most 50 distinct URLs per refresh, with a 10-second timeout, refreshed every 60 seconds. A failed request shows its HTTP status, so a badge reads `503` rather than going stale. `c4 render` and `c4 publish` never fetch.

## FINOS CALM architectures: `c4studio.calm.mappingFile` and `c4studio.calm.viewFamilies`

Three keys in a CALM architecture's top-level `metadata` change how it is drawn. CALM tools ignore metadata they do not know, so the file stays valid CALM.

| Key | What it does |
| --- | --- |
| `c4studio.calm.mappingFile` | Names a C4 mapping file, in FINOS's own format, that maps node types your own way. |
| `c4studio.calm.viewFamilies` | Lists the views to create, from `landscape`, `context`, `containers`, `components`, `deployment` and `flows`. |
| `c4studio.calm.theme` | Names a Structurizr theme file, or a list of them, whose styles match the `CALM:<node-type>` and `CALM:control:<id>` tags. |

All three are described, with examples, in [C4 mapping and views](calm-mapping.html).

## Where c4studio differs from Structurizr

| Construct | Structurizr | c4studio |
| --- | --- | --- |
| `!script`, `!plugin`, `!components` | Executed | **Never executed.** Skipped whole and reported as `unsupported-directive`. |
| Unknown blocks and directives | A parse error | Skipped, brace-balanced, and reported, so the rest of the file still loads. |
| `workspace extends` | Local file or URL; an argument left out resets the value | **Local DSL file only.** An argument left out keeps the base's value. |
| `!identifiers hierarchical` | Hierarchical identifiers | Accepted, but identifiers always resolve flat. |
| `archetypes { … }` | Supported | Skipped with `unsupported-block`. |
| `!decisions` | An alias for `!adrs` | Not supported; use `!adrs`. |
| `branding`, `terminology` | Applied to diagrams | Parsed and exported, but not drawn. |
| `routing Orthogonal` | Orthogonal lines | Drawn with c4studio's own step router. `Direct` and `Curved` are not painted. |
| Layout | Stored in workspace JSON | Stored in a per-user `.layout.json` file beside the workspace. A layout inside workspace JSON is drawn too. |

Every skipped construct is recorded as a diagnostic with a file, line and column. `c4 check` prints them, the Studio and VS Code show them as problems, and the rest of the model still renders. The full list of codes is in [Diagnostic codes](dsl-reference.html#diagnostic-codes), and [Keyword coverage](dsl-support.html) maps every keyword in the Structurizr language reference to what c4studio does with it.
