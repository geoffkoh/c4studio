# Plan: templates for `c4 publish`, and an Architecture View template

Status: **decisions taken**, 20 December 2026; revised the same day for
YAML and four capability levels. **complete**: PP-306 to PP-312 merged, PP-311 last (PP-312 was a renderer fix found on the way).

`c4 publish` writes one fixed site (`publish.py`): a sidebar with
Overview, Elements, every view, Documentation and Decisions. This plan
lets a user choose the site's structure and look with a **template**,
and ships templates to start from. The first new template, **Architecture
View**, has a horizontal tab bar across the site: capability footprint,
logical data flow, data concept lineage, system context, components,
requirements and other records, and decisions.

## Decisions taken

| # | Question | Decision |
| --- | --- | --- |
| 1 | Template engine | **None.** A template is declarative: `template.yaml` picks from a fixed set of section kinds c4studio provides, and an optional `page.html` frame uses `string.Template` placeholders. No new dependency (rules out Jinja2), and a template from a cloned repo can run nothing, for the same reason the Studio's config file is never read from the workspace folder. Escaping stays with c4studio. |
| 2 | Tabs and links | **One page per tab and per item in a tab**, as today one page per view. A link must survive being pasted into a ticket, and the site has no script, so tabs are links styled by CSS. |
| 3 | Capabilities | A **capability map file** (`capabilities.yaml`) in the project folder, the hierarchy written as nesting, **one to four levels**. A level is how deep a capability sits, never written down; a fifth level is an error. `id` is optional, and a capability without one is referred to by its name. Elements claim capabilities by property. Not model elements: custom elements are not drawn in views, the business usually owns the map, and one map can serve several workspaces. |
| 4 | Data concepts | A relationship property names the concepts it carries; an element property names the concepts it is the system of record for; an optional glossary file describes them. |
| 5 | Records | **Markdown files with a YAML header** (`---` lines, as Jekyll, Hugo and Obsidian write them) first; **CSV** with the same columns next. |
| 8 | File format | **YAML** for every file this feature reads: `template.yaml`, `capabilities.yaml`, `data-concepts.yaml` and record headers. Nesting suits a hierarchy, record headers are YAML by convention, and the people who keep these files know it. Read with `yaml.safe_load` only. Every name and id must come out as text: YAML turns an unquoted `no` into false and `1.10` into a number, so anything that is not text is an error saying to quote it. The Studio's own config file stays TOML. |
| 9 | PyYAML | **A declared runtime dependency**, agreed 20 December 2026. It was already installed with every c4studio (through `uvicorn[standard]`) and used by the tests; declaring it adds nothing to an install. |
| 6 | Mistakes in a template or its files | A `TemplateError` naming its place (`tab[2].kind: unknown kind "data-flw"`), as `lint_schema.SchemaError` does. A site with a silently empty tab is worse than an error. |
| 7 | The existing site | Becomes the bundled `default` template, held **byte-identical** to today's output by a golden test while `publish.py` is restructured. |

## Design

### A template

A folder:

| File | Required | What it is |
| --- | --- | --- |
| `template.yaml` | yes | Name, layout (`sidebar` or `tabs`) and the list of sections. |
| `page.html` | no | The page frame. Placeholders `$title`, `$stylesheet`, `$nav`, `$subnav`, `$content`, filled by `string.Template.substitute`; an unknown placeholder is a `TemplateError`. Without it, the layout's built-in frame. |
| `site.css` | no | Replaces the built-in stylesheet. |

Chosen by, in order: `c4 publish --template <name-or-path>`, the
workspace property `c4studio.publish.template`, then `default`. A name is
a bundled template (`src/c4studio/publish/templates/<name>/`); anything
with a path separator, or an existing folder, is a path, resolved against
the workspace's folder. `c4 publish --list-templates` lists the bundled
ones; `c4 publish --copy-template <name> <dir>` writes one out to edit.

### Section kinds

Each entry under `sections:` has a `title` and a `kind`. The title heads a
navigation group in the `sidebar` layout and is a tab in `tabs`; entries
with the same title share one. The kinds are the vocabulary templates
compose:

| Kind | Reads | Writes |
| --- | --- | --- |
| `overview` | the workspace | today's overview page |
| `catalogue` | the model | today's element index and element pages |
| `views` | views, chosen by `select: { type, key }`: one or a list of view types, and of key patterns such as `Billing*` (either, both, or neither for every view). Views carry no tags in Structurizr, so there is no tag selector | today's view pages, one per view, listed in the tab's side list |
| `docs` | `!docs` | today's documentation pages |
| `decisions` | `!adrs` | today's decision pages |
| `records` | a folder of Markdown files with a YAML header, or a CSV | an index table and one page per record |
| `capability-map` | `capabilities.yaml` and the `capability` element property | a capability map as HTML boxes, one to four levels |
| `data-flow` | the `data` relationship property, and dynamic views with `c4studio.publish.dataFlow` | a generated diagram, plus one page per marked dynamic view |
| `data-lineage` | `data`, `data.owns`, and an optional glossary | one page per data concept |

Element pages always exist when a `catalogue` tab does, and gain
**Capabilities**, **Data** and **Records** sections when those tabs are in
the template, so traceability runs both ways.

### Architecture View: `template.yaml`

```yaml
name: Architecture View
layout: tabs
sections:
  - title: Capability footprint
    kind: capability-map
    source: capabilities.yaml
  - title: Logical data flow
    kind: data-flow
    level: container
  - title: Data lineage
    kind: data-lineage
    glossary: data-concepts.yaml
  - title: System context
    kind: views
    select: { type: SystemContext }
  - title: Components
    kind: views
    select: { type: Component }
  - title: Requirements
    kind: records
    source: requirements/
  - title: Decisions
    kind: decisions
```

Paths are relative to the workspace's folder. A tab whose source is
missing is a `TemplateError`, unless the tab says `optional: true`, in
which case it is left out of the site.

Page shape: the tab bar across the top; when a tab has several pages
(views, concepts, records), a side list of them; the content beside it.

```
┌───────────────────────────────────────────────────────────────────────────┐
│ ◆ Quantia Trading Platform                                                │
│ Capabilities │ Data flow │ Data lineage │ Context │ Components │ Reqs │ ADRs │
├───────────────┬───────────────────────────────────────────────────────────┤
│ CONCEPTS      │  Order · system of record: OMS · classification: internal │
│ ▸ Order       │  [lineage diagram: OMS → EMS → Risk → Data Lake]          │
│   Trade       │  Steps: from → to · technology                            │
│   Position    │  Read by: Risk Engine, Reporting                          │
└───────────────┴───────────────────────────────────────────────────────────┘
```

### Conventions in the model and the project folder

**Capability footprint.** `capabilities.yaml`:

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

- **Levels by nesting, one to four.** Branches may differ in depth. A
  fifth level is a `TemplateError` naming its place
  (`capabilities[0].children[0].children[0].children[0].children[0]`).
- **`id` is optional.** Without one, a capability is referred to by its
  name. Two capabilities that would be referred to the same way (the
  same name, or a name equal to another's id) are an error asking for an
  `id`, never a guess. Names and ids are matched ignoring case and
  surrounding spaces.
- **Claims.** Elements claim capabilities with the property
  `"capability" "trade.exec, Venue selection"` (ids or names, separated
  by commas). A claim at any level **rolls up**: claiming *Venue
  selection* also counts toward its three ancestors, shown lighter as
  "through a child".
- **Drawing four levels.** The tab's first page draws levels 1 and 2 as
  nested boxes (HTML and CSS, not a diagram), each shaded by how many
  elements claim it, directly or through a child. Each level-1
  capability has a page in the side list with levels 2 to 4: level 3 as
  boxes, level 4 as labels inside them. Every box links to its page and
  lists the elements that claim it; a capability claimed by nothing is a
  **gap**, one claimed directly by several elements an **overlap**.
- **Unknown claims.** A name or id in a `capability` property that is not
  in the map is a warning at publish time, and later a `c4 lint` rule.

**Logical data flow.** The relationship property `"data" "Order, Fill"`
names the data concepts a relationship carries. The tab draws a view
built in memory at `level` (`system` or `container`): every element at
that level with a data-carrying relationship, every such relationship,
each labelled with its concepts instead of its description. Built as a
`View` (`included_ids`, `excluded_relationship_ids`, `relationship_views`
for the labels) and drawn by the existing `render_view`, so no new
drawing code. Dynamic views with the property
`c4studio.publish.dataFlow true` get a page each in the tab; CALM flows
already arrive as dynamic views.

**Data concept lineage.** One page per concept named in any `data`
property. `"data.owns" "Order"` on an element marks the system of record.
The page draws the concept's relationships traced from the owner (a view
built in memory, as above), lists each step (from, to, technology) and
who reads it, and flags a concept with no owner, with two owners, or
read from a copy rather than from the owner. An optional
`data-concepts.yaml` adds definitions and a classification (such as PII)
shown on the page and in the glossary at the top of the tab.

**Records.** A folder of Markdown files, each opening with a YAML header
between `---` lines:

```markdown
---
id: REQ-012
title: Pre-trade risk check under 5 ms
status: Accepted
elements: [riskEngine, oms]
---

The pre-trade check must answer within 5 ms at the 99th percentile...
```

The tab lists them in a table (id, title, status, elements) with a page
each. `elements` links the record to element pages and back. A CSV with
the columns `id,title,status,elements,description` (elements separated by
`;`) gives the same pages, for exports from Jira or DOORS. Any other
header keys are shown on the record's page as a properties table. An
unknown element id is a warning.

### Code shape

`publish.py` today builds pages and writes them in one function. It
becomes:

- `publish/site.py`: the site model: `Site` (pages, nav tree, files to
  write) and `Page`, built by section kinds and rendered by a layout.
- `publish/sections/`: one module per kind; each returns its pages and
  any additions to element pages.
- `publish/layouts.py`: the `sidebar` and `tabs` frames, and `page.html`
  substitution.
- `publish/template.py`: loading and checking `template.yaml`, and
  resolving names and paths.
- `publish/__init__.py`: `publish()` keeps its signature (plus
  `template`), so callers and tests keep working.

## Tickets, in order

1. **PP-306** Restructure `publish.py` into a site model, section kinds
   and a layout, with today's site byte-identical (golden test over
   several samples). No user-visible change.
2. **PP-307** Templates: `template.yaml`, `page.html`, `site.css`,
   `--template`, `c4studio.publish.template`, `--list-templates`,
   `--copy-template`, the `tabs` layout, the `views` selector, and
   `TemplateError`. Bundled `default`. Declares PyYAML, and the one YAML
   reader every later ticket uses (`safe_load`, text checks, places in
   errors).
3. **PP-308** The `records` kind (Markdown with a YAML header, then CSV)
   and traceability on element pages.
4. **PP-309** The `capability-map` kind and `capabilities.yaml`, up to
   four levels.
5. **PP-310** Views built in memory; the `data-flow` and `data-lineage`
   kinds. The riskiest step: check that an in-memory view lays out and
   renders like a declared one, layout file aside.
6. **PP-311** The bundled `architecture-view` template, a sample that
   fills every tab, a site page documenting templates and conventions,
   and `MIGRATION.md`.

Each ticket documents its own options and keys, because
`tests/test_website.py` fails on an undocumented `c4studio.*` key or CLI
option.

## Risks

- **The golden test is only as good as its samples.** Run it over a
  sample with docs and ADRs (`hedge_fund`), one with deployment
  (`network_security`) and the CALM samples.
- **In-memory views and layout files.** A view with no key in the
  workspace must not read or write a layout file. Pass
  `layout_source=None` and give it a key that cannot collide.
- **Large tab bars.** Seven tabs fit at desktop widths; below that the
  bar wraps. Check the site at 500 px, as the Studio's layout spec does.
