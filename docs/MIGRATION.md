# Upgrade guide

What changes from one c4studio release to the next, and whether you need
to do anything about it. Most releases need nothing: new features are
opt-in, and existing `.dsl` files and layout files keep working. Where a
diagram will look different, or a command will behave differently, it is
listed here.

What is promised to keep working, and how something is retired, is in
[Compatibility](compatibility.md).

To upgrade:

```bash
pipx upgrade c4studio        # or: pip install --upgrade c4studio
```

---

## Unreleased: custom views are drawn

**Look again at any view that names a custom element** (`element "…"`). Its box is
now drawn; before, the box was missing and a line could be left pointing at
nothing. Custom views, which were left out of every output, are drawn too, so
`c4 render` and `c4 publish` write files for them.

An `image` view is still not drawn, and now says so (`view-not-drawn`). If your CI
runs `c4 check --strict` on a workspace that has one, it fails until the view
is removed.

---

## Unreleased: sizes in styles are drawn

**Look again at any diagram whose styles set `fontSize`, `width` or `height`** on an
element, or `fontSize` or `width` on a relationship. They were ignored, with a
warning for the element ones, and are now drawn.

They are in proportion to Structurizr's defaults. `fontSize 24`, `width 450` and,
on a relationship, `width 200` change nothing. `fontSize 22` is text slightly
smaller than usual, and `width 600` a box a third wider. `width` and `height` are
the least a box is, so text is never cut off and no box is narrower than before.
`height 300` makes a short box taller. To go back, remove the property.

A `Circle`, `Ellipse` or `Diamond`, and a shape with its text below it, keep the
`width` and `height` they had, in pixels. A workspace JSON file that
Structurizr laid out keeps its boxes too; its relationship labels do change.

`position` and `jump` in a relationship style are still not drawn, and now say so
(`ignored-style-property`), so `c4 check --strict` fails on a workspace that has
them.

---

## Unreleased: `branding` is deprecated

`branding { logo … font … }` still loads and is still exported, in DSL and in
workspace JSON, but now gives a warning (`deprecated`). **It will be removed in
1.0.** It has not been drawn since c4studio took the logo from a style, and
Structurizr removed it in 6.0.0. Replace the logo with a style:

```dsl
// in: views
styles {
    element "Workspace:Icon" {
        icon "https://example.com/logo.png"
    }
}
```

Nothing replaces the font. If your CI runs `c4 check --strict`, it fails until
the block is gone.

---

## Unreleased: `iconPosition` is drawn

**Look again at any diagram whose styles set `iconPosition` to `Bottom` or
`Left`.** It was ignored, with a warning, and every icon was over the name. The
icon is now where the style says. A style without it keeps its icon at the top,
which is not Structurizr's default: that is `Bottom`.

---

## 0.9.5: a CALM view can leave out relationships

**Check any view in `c4studio.calm.views` whose `exclude` has a `tag:Name`.** It
now leaves out the relationships with that tag as well as the nodes, so if
relationships in your architecture have the tag, their lines go from that view.
To keep them, name the nodes by their `unique-id` in place of the tag.

Published documentation: a table cell with `\|` in it shows a pipe, where it
split into two cells.

---

## 0.9.4: new files in FINOS CALM

Nothing needs action. `c4 new` with a file name ending in `.json` writes a FINOS
CALM architecture. It used to write Structurizr DSL into that file, which
nothing could open.

---

## 0.9.3: more notation, and records behind badges

The new settings are opt-in. These things look or report differently without
being asked for.

### Some diagrams are drawn differently

- **A view with no relationships** is laid out as a grid, where it was one
  long line. A layout you have arranged and saved is kept.
- **`Diamond`** is a diamond, where it was a rounded box, and is 56 pixels
  across unless its style gives a `width` and `height`, with its text under it
  when there is no room inside.
- **`Circle` and `Ellipse`** take the `width` and `height` of their style, which
  were ignored.
- **Dotted lines and borders** are round dots, where they were short dashes.

### `c4 lint` has a new check

`unbacked-dependency` reports something tagged `In scope` that relies on
something tagged `planned`, unless a badge starting `ASM-` or `RSK-` says it is
known. Only models with both tags are affected. Turn it off under `ignore` in
`c4studio.lint.json`, or name other tags there.

### A collapsed group is the size of a box

It was drawn at the size of the open group when that had been saved.

---

## 0.9.2: a house notation

New drawing settings, all opt-in (see [House notation](../website/content/notation.md)).
Three things can look or read differently without being asked for.

### Styles now apply to boundaries

A style for a tag on a software system, container or deployment node, or for
`Boundary` or `Group`, was ignored when that element was drawn as a boundary
round others. It is now drawn, so its fill and border colours appear on the
boundary. **Only workspaces that style such a tag are affected.** To style
only the boxes, give them a tag of their own.

### Browser and window shapes are redrawn

`WebBrowser` and `Window` have one outline round the title bar and the box,
and a bar in the element's own colour. They are the same size, so no layout
moves.

### Fractional widths are ignored, and reported

`strokeWidth 3.5` was drawn as 3 without a word, and so was `thickness 3.5`.
Structurizr takes only whole numbers there, so such a value is now ignored
with a warning, and the default width is drawn. Write a whole number, or set
the `c4studio.strokeWidth` or `c4studio.thickness` property, which take
fractions.

### Modules moved inside the Python package

Everything the [Python API](../website/content/python-api.md) page shows is
imported from where it was. Code that imported other modules needs the new
path: `c4studio.calm` is now `c4studio.languages.calm`,
`c4studio.generators.calm_export` is `c4studio.languages.calm.writer`, and
`c4studio.style_edit` and `c4studio.parser.locations` are in
`c4studio.languages.structurizr`. `c4studio.lint` still has `lint`,
`LintConfig` and `load_config`; its rule classes are in `c4studio.lint.rules`,
`c4studio.lint_schema` is `c4studio.lint.schema` and `c4studio.lint_model` is
`c4studio.lint.model`. `c4studio.icons` is a package: what it held is in
`c4studio.icons.images`, with `icon_library`, `bundled_icons` and
`logo_library` beside it as `library`, `bundled` and `logos`. **The CLI and the Studio are unaffected.**

---

## 0.9.1: fixes

### Repeated names no longer share an id

Two elements with the same name and no alias (a `container "Database"` in
each of two systems, or a `deploymentNode "Server"` in each of two
environments) used to share one id, and what the second held was drawn
inside the first. The first keeps its id; the second is now
`billing.database` or `Live.server`. **Only models that repeat an unaliased
name are affected**, and their diagrams change because they were wrong. A
layout saved for such an element applies to the first of them.

An alias used for two elements is reported as `duplicate-identifier`.

### `include *` keeps everything when other elements are named

`include *` followed by `include payments` showed only `payments`. It now
shows both, as in Structurizr. A view that relied on this to narrow itself
should drop the `include *`.

### Text is read as Structurizr reads it

- `\"` in a string is a quote and `\n` a line break; the backslash used to
  show in diagrams.
- `web-app` is one identifier. It was read as `web` and `app`.
- A string without its closing quote ends with its line and is reported. It
  used to run on to the next quote, so a string cannot span lines unless
  each ends in `\`; use a `"""` text block.
- A `!var` given a second value has the first one up to that line. It had
  the last one everywhere.

### `c4 publish --clean` refuses the project's own folder

`--clean` on a folder that holds the workspace, or on the current folder,
is an error. Publish into a folder of its own, such as `site/`.

---

## 0.9.0: hierarchical identifiers, decisions, tag-order styles, and Windows

### `!identifiers hierarchical` is honoured

The directive used to be accepted and ignored, so every alias stayed
global. It now works as in Structurizr: an alias is registered under its
parent's (`shop.api`), and a reference outside an element's block uses the
full name. **Only files that already say `!identifiers hierarchical` are
affected**:

- A reference written as a bare name (`user -> api` where `api` is inside
  `shop`) no longer resolves. `c4 check` reports it as
  `unknown-identifier` and names the full one: `did you mean shop.api?`.
- Element ids change to the full names, so saved positions in a layout
  file keyed by the old ids are not found; the view lays itself out again.

### `!decisions`, and MADR and log4brains records

`!decisions` used to be skipped; it is now read exactly as `!adrs` is.
Either can name the format of its records: `adrtools` (the default, and
what was read before), `madr` or `log4brains`, and take an `exclude`
block, as `!docs` can. Existing files read as before.

### Which style wins follows the tags, as in Structurizr

When several styles matched an element, the rule declared last used to
win. They now apply in the order of the element's tags, as Structurizr
does: `Element`, its type, then its own tags. A model that declares the
general rules first (the usual way, and every sample) looks the same. One
that declares `element "Database"` *above* `element "Container"` now gets
the database's colour on database containers, where it used to get the
container's. Relationships work the same way, `Relationship` first.

Instances in deployment views now take their element's styles first, so a
container tagged `Database` draws as a database when deployed.

### A relationship to nothing is reported

A relationship naming an element that does not exist, a typo for example,
used to vanish without a word. It is still kept and drawn nowhere, but
`c4 check` and the Studio now warn about it (`unknown-identifier`). `c4
lint` prints the warning but does not count it as a finding, so its exit
code is unchanged.

### Diagrams: wider boundaries, and perspective values on lines

- A boundary is now at least as wide as its label. A deployment node with
  a long technology used to let its label run past the box into the one
  beside it; the box widens instead, so such a view lays out a little
  wider than before.
- `c4 render --perspective` shows a relationship's value as a small badge
  after its label, as the Studio does. Lines without a label get none.
- Published decision pages show the title once, and the status badge is
  coloured by what it means (accepted, proposed, superseded).

### Windows: text is UTF-8 throughout

On Windows, `c4 render`, `c4 diff` and `c4 lint --calm-pattern` read their
helper programs' output in the system's codepage, so any name with a dash,
an arrow or an accent came out garbled. They read UTF-8 now. A CALM
mapping file named by a `file:` URI is also found on Windows. Nothing to
do; diagrams that were garbled are now right.

### Theme and icon URLs must be `http` or `https`

A theme, icon or logo named by a URL used to be fetched with whatever
scheme the URL had, `file://` included, so a workspace from someone else
could have a file on your machine read into a render or a published site.
Only `http` and `https` are followed now; anything else is skipped with a
warning, as an unreachable URL always was. To use a theme or icon on
disk, name it by its path (`theme "themes/brand.json"`), which works as
before.

---

## 0.8.1: editing CALM in the Studio

### CALM architectures are editable in the Studio

A FINOS CALM architecture used to be read-only in the Studio. It now opens
as editable JSON, like a `.dsl` file: problems are marked as you type, and
saving writes exactly what the editor holds. Completion knows CALM's keys
and your ids, **F12** goes to an id's definition and **F2** renames an id
everywhere, and the assistant can propose CALM edits, checked before you
see them. Viewer mode (`--viewer`) is still read-only for everything.

If another tool generates the file, keep it read-only by adding this to its
top-level `metadata`:

```json
"c4studio.calm.readOnly": true
```

The top bar then reads **CALM · locked** and the Studio refuses to save the
file. Recolouring from the details card writes to the theme file the
architecture names with `c4studio.calm.theme`, creating
`<name>.theme.json` and naming it when there is none; CALM itself is never
given styles.

---

## 0.8.0: ELK by default, and published sites with templates, themes and an interactive portal

Diagrams you have not arranged will look different: ELK is now the
default layout engine. Nothing else needs action unless you use the
optional assistant.

- **ELK lays out every view that does not choose an engine.** Before, such
  a view was laid out with dagre. ELK lays out the whole view in one pass,
  routes each line around the boxes at right angles, and places each label
  beside its line. A view you have arranged is drawn from its layout file
  as before. A view is laid out afresh, now with ELK, when it has no saved
  arrangement, when an element in it has no saved position (one added
  since you arranged it, say), or when you use **Reset layout**. An unrecognised
  `c4studio.layout.engine` value now falls back to ELK, and `c4 lint` still
  reports it.

  To keep dagre, set it for the whole workspace, or for one view in that
  view's `properties`:

  ```dsl
  workspace {
      properties {
          "c4studio.layout.engine" "dagre"
      }
  }
  ```

  `c4 render --layout-engine dagre` does the same for one render, and the
  Studio's **Reset layout → With dagre** for one view.

- **`c4 publish` takes a template.** `--template` (or the workspace
  property `c4studio.publish.template`) chooses which sections the site
  has, their titles and order, and a sidebar or tabs across the top; a
  template may bring its own page frame and stylesheet. Without one the
  site is exactly what it was. `--list-templates` and `--copy-template`
  help you start one. Templates are YAML, so PyYAML is now a declared
  dependency; it was already installed alongside c4studio.

- **A published site can carry records.** A template's `records` section
  publishes requirements and other records kept beside the workspace, as
  Markdown files with a YAML header or as a CSV, each linked both ways with
  the elements it names. Nothing changes unless a template asks for one.

- **A published site can carry a capability map.** A template's
  `capability-map` section reads `capabilities.yaml` (one to four levels,
  written as nesting) and the `capability` element property, and draws
  which elements cover which capabilities, with gaps and overlaps marked.

- **A published site can show data flow and lineage.** A template's
  `data-flow` and `data-lineage` sections read the `data` relationship
  property, the `data.owns` element property, an optional glossary, and
  dynamic views with `c4studio.publish.dataFlow`. Nothing changes unless a
  template asks for them.

- **A second bundled template, `architecture-view`.** Tabs across the top:
  overview, capabilities, data flow, data lineage, context, containers,
  components, requirements, decisions and elements. It reads
  `capabilities.yaml`, `data-concepts.yaml` and `requirements/` beside the
  workspace when they are there. `samples/structurizr/complete/insurance-claims/`
  fills every tab. A site whose template has no overview now opens at its
  first page through a small `index.html`.

- **A published site can be interactive.** A template with
  `interactive: true` adds c4studio's viewer to every diagram: zoom and
  pan, a drawer with everything known about the box you click, a lens
  that colours boxes by business capability, dynamic views that play step
  by step, and search. Its files (`model.js`, `assets/viewer.js`) are in
  the site's folder, so the site still works from `file://` with no
  network, and every page still reads without script. `default` and
  `architecture-view` are unchanged and script-free.

- **Theme packs restyle a published site.** `c4 publish --theme NAME`, the
  workspace property `c4studio.publish.theme` or a template's `theme`
  chooses one; `corporate`, `slate` and `midnight` come with c4studio, and
  `--list-themes` and `--copy-theme` help you start your own. A theme's CSS
  may not reach outside its own folder. The Inter font now ships with
  c4studio, under the SIL Open Font License, and is copied into a site
  whose theme uses it.

- **A third bundled template, `architecture-portal`.** The architecture as
  a product site: a dashboard front page (counts, capability coverage,
  requirement and decision status, key views), tabs, a side list,
  breadcrumbs, the `corporate` theme and interactive diagrams. Each
  capability page draws the elements that realise it, in context.
  `samples/structurizr/complete/meridian-bank/` fills every tab.

- **Data tabs with nothing to show are left out.** `data-flow` and
  `data-lineage` sections take `optional: true`, and both bundled
  templates that have them use it, so a workspace that names no data gets
  no empty data tabs.

- **Links between decision records now work.** A record that links to
  another record's file, as adr-tools writes "Superseded by", now links to
  `#` and that record's id, as Structurizr does, and a published site links
  it to that record's page. Structurizr JSON exported from such a
  workspace carries the rewritten link, as Structurizr's own does.

- **A diagram is no longer cut off at its boxes.** `c4 render`, `c4
  publish` and the VS Code preview sized each diagram to its boxes, so a
  line routed around them, and its label, could be clipped. Rendered SVGs
  can be a little larger than before.

- **The assistant is a chat window.** The panel above the editor is gone.
  The **Assistant** button in the top bar opens a window that floats over
  the Studio, which you can drag and resize, and which works with the
  editor closed. It keeps the conversation until you clear it or the server
  stops, answers questions, and proposes edits to one file at a time as a
  diff you apply or reject. It now uses Claude Opus 5.5.

- **`POST /api/assistant` is replaced** by `POST /api/assistant/chat`,
  `POST /api/assistant/chat/{id}/proposals/{proposal}` and
  `DELETE /api/assistant/chat/{id}`. Only a script that called the old
  endpoint directly is affected; the Studio itself is updated.

- **The editor folds and zooms.** Blocks in DSL and JSON fold from the
  gutter, and the text size changes with the A− and A+ buttons or
  ⌘/Ctrl + and −.

- **The published site is clickable.** `c4 publish` links each box in a
  diagram to the view that zooms into it, or to a new page for the element
  listing what it uses, what uses it and the diagrams that draw it. The
  element pages are under `elements/`, with an index at
  `elements/index.html`. Nothing to change; a script that counted the
  files in a published site will find more.

- **A CALM architecture can be styled with a theme.** Name a Structurizr
  theme file in its metadata under `c4studio.calm.theme`; its styles match
  the `CALM:<node-type>` and `CALM:control:<id>` tags every element carries,
  so one theme file can style DSL workspaces and CALM architectures alike.

- **`c4 webapp` can start from a configuration file.** Settings such as
  `assistant = true` or `port = 9000` go in
  `~/.config/c4studio/config.toml`, or a file named by `--config` or
  `C4STUDIO_CONFIG`; `c4 config init` writes one. A flag on the command line
  wins over the file. PATH may now be left out when the file names one.
  Each switch gained an opposite (`--no-assistant`, `--no-dynamic-perspectives`,
  `--studio`, `--browser`) so a flag can override the file either way; the
  existing flags are unchanged. A script that must ignore your personal
  settings can pass `--no-config`.

## 0.7.0: FINOS CALM architectures

Nothing needs action. c4studio now reads [FINOS CALM](../website/content/calm.md)
architectures as well as Structurizr DSL and workspace JSON.

- **CALM in the editor is highlighted.** A `.json` file opened in the
  Studio's editor is now highlighted as JSON, with CALM's structure picked
  out, where before it was plain text.

- **A `.json` file is recognised by its content.** A file with `model` or
  `views` (bare or inside `workspace`) is Structurizr JSON, as before. A file
  with `nodes` or `relationships` is now a CALM architecture, which `c4 check`,
  `c4 render`, `c4 publish`, `c4 lint`, `c4 diff` and the Studio all take.
  If a command used to refuse one of your `.json` files as "not a workspace",
  it may now read it.
- **The Studio's file list says what each JSON file is.** Lint
  configurations, model schemas, CALM patterns and other JSON that is not a
  workspace are listed as files you can edit, not as workspaces to open.
- **A relationship can now end at a group.** This comes from CALM, where a
  relationship can end at an ecosystem. Structurizr cannot hold such a
  relationship, so `c4 export` to Structurizr JSON leaves it out with a
  warning. DSL cannot write one, so DSL models are unaffected.
- **New options:** `c4 export --format calm` (with `--environment`) writes
  a model as CALM, and `c4 lint --calm-pattern` validates a CALM
  architecture against a pattern with the CALM CLI.

---

## 0.6.0: the ELK layout engine, and model rules

Nothing needs action. Two new features are opt-in, and three fixes change
how some deployment diagrams look.

### A second layout engine: ELK

c4studio can now lay a diagram out with ELK, the Eclipse Layout Kernel,
as well as with dagre, the engine it has always used. ELK lays out a
whole view in one pass, routes each line around the boxes at right
angles, and places each label beside its line. It suits deployment
diagrams with deeply nested nodes and long labels.

- **Nothing moves unless you ask.** dagre stays the default.
- **Try it** from the Studio's **Reset layout** menu (**With ELK**), or
  for one render with `c4 render --layout-engine elk`.
- **Keep it** for a view or the whole workspace with the
  `c4studio.layout.engine` property. See
  [Layout engine](../website/content/extensions.md#layout-engine-c4studiolayoutengine).
- **ELK's lines are saved** in the layout file, so `c4 render` and
  `c4 publish` draw the same lines as the Studio. An older c4studio
  reading that layout file draws those lines with straight segments
  between the same corners.

ELK ships inside the package, so there is nothing extra to install. It is
licensed under the Eclipse Public License 2.0, so c4studio's package
licence now reads `MIT AND EPL-2.0`. If your organisation reviews the
licences of the tools it installs, that is the change to note.

### Model rules, checked by `c4 lint` and shown in the Studio

You can now write your own rules for a model, such as "every container
names its owning team" or "every line leaving a firewall carries a rule
id", in a JSON file the workspace names with the `c4studio.schema`
property. `c4 lint` checks them, and the Studio lists the findings and
marks each element that fails. See
[Linting and model rules](../website/content/linting.md).

A rule marked `"severity": "error"` fails `c4 lint` **even with
`--exit-zero`**. Only a schema you write can do that; the built-in checks
are unchanged.

The Studio's left sidebar has a new **Model checks** section, which
shows the same findings as `c4 lint`.

### Deployment diagrams follow Structurizr more closely

Rendered deployment views can change, each time to match what
Structurizr draws:

- **`include *` keeps more.** A deployment node holding only
  infrastructure, such as a network zone with a firewall, is now drawn,
  and so are other systems' software-system instances.
- **`include` and `exclude` lines now apply.** Before, a deployment view
  ignored them, so an `exclude` did nothing.
- **Instances are styled like what they are instances of.** A container
  instance now takes the styles of its container, including
  `element "Container" { … }`, instead of a fixed instance colour.

If a deployment diagram now shows something you did not want, `exclude`
it in the view.

---

## 0.5.0: icons, logos, colours, and renders that match the Studio

Nothing needs action. The icon browser, the bundled Tabler icons, the
workspace logo and colour editing are additive; see
[The Studio](../website/content/studio.md). Rendered output changes as
described below: `c4 render`, `c4 publish` and the VS Code preview now
draw what the Studio draws.

### Renders match the Studio

Nothing needs action, but rendered SVGs change, each time towards what
the Studio shows:

- **Boxes shrink to their text**, where they used to keep a fixed minimum
  height. Positions are unchanged.
- **Shapes are drawn as the Studio draws them**: cylinder, bucket, pipe,
  folder, browser, window, mobile devices and hexagon. `Diamond` is a
  rounded box, as in the Studio.
- **A boundary's label names its technology**.
- **An `opacity` relationship style fades the line, not its label**, and
  labels are painted above boxes.
- **The legend is the Studio's size and sits where the Studio puts it**:
  columns as wide as their labels, 48px below the diagram.
- **The document's width and height are whole pixels.**

### Icons

`icon` in an element style can name an image file. It is read and
embedded when the DSL is read, so it shows in every renderer. A style for
`Workspace:Icon` sets the workspace's logo, drawn before each diagram's
title. `branding { logo }` is still read but no longer drawn.

### Resizable element boxes

Nothing needs action. Elements can now be resized in the Studio, as
boundaries could. The size is saved in the layout file; an older
c4studio reads the position and ignores the size.

### Text wraps where the Studio wraps it

Nothing needs action. `c4 render`, `c4 publish` and the VS Code preview
used to break a box's text sooner than the Studio, so rendered
descriptions often took an extra line. They now break where the Studio
does. A box whose text needs fewer lines is a little shorter, and an
automatic layout can shift slightly.

### `c4 render` draws the Studio's line style

Nothing needs action, but rendered SVGs change:

- **The default line is now a curve**, as in the Studio. Before,
  `c4 render`, `c4 publish` and the VS Code preview drew straight lines.
  Choose **Straight** in the Studio's toolbar to get them back for a view.
- **The toolbar's line style is saved per view** in the layout file, and
  all three honour it.
- **Long relationship labels wrap** at the Studio's width instead of
  being cut short with "…".
- **Two relationships between the same pair** are bowed apart, as in the
  Studio, rather than drawn on one line.

### Layouts from workspace JSON

Nothing needs action. A workspace `.json` file that Structurizr laid out
is now drawn with that layout: element positions, line bend points, and
Structurizr's box sizes and text sizes. Before, every JSON view was laid
out from scratch. A `.layout.json` file beside the JSON still takes
precedence, and `--no-layout` ignores only that file, not the layout
inside the JSON.

---

## 0.4.0: lint, diff, impact and a published site

Nothing needs action. The new commands (`c4 lint`, `c4 diff`,
`c4 impact`, `c4 publish`) are additive. Four changes are visible:

- **The Source page is gone.** Its editor is now a panel on the right of
  the Diagrams page, opened by the top bar's **Source** button or `e`.
- **Line ids in dynamic views changed.** Your saved layouts still apply
  and are updated on the next save. This matters only to a script that
  reads line ids from the Studio's HTTP API.
- **Some DSL now reads more than it did.** `"""` text blocks (read as
  empty before), `\` line continuation, and steps after a `parallel`
  block in a dynamic view used to be lost, and are now kept. `!docs` and
  `!adrs` now attach to the element they are written inside. Diagrams for
  these models change, because the old output was wrong.
- **`workspace extends`** with a local file now works. It used to fail.

---

## 0.3.0: c4studio becomes an editor

0.2.0 was a viewer. 0.3.0 can edit: an in-browser DSL editor, a file tree
with create, rename and delete, starter templates, and an optional
assistant. Two changes need attention; the rest is additive.

### `c4 webapp` now serves an editable app by default

Before 0.3.0 the web app could not change files, so pointing it at a
directory was always safe. It now serves the **Studio**, a full editor
that saves to disk, unless you ask otherwise:

```bash
c4 webapp samples/            # Studio: can edit files (the default)
c4 webapp samples/ --viewer   # Viewer: read-only, as 0.2.0 was
```

**If you use `c4 webapp` for a kiosk, a demo, an embed or anything
public-facing, add `--viewer`.** The server itself refuses to change
files in Viewer mode, so the guarantee holds even against a hand-crafted
request. Arranging diagrams still works in Viewer: you cannot change the
model, but you can arrange the view, and that arrangement is saved only
in your own layout file.

### The assistant is optional, and off by default

```bash
pip install 'c4studio[assistant]'
export ANTHROPIC_API_KEY=...
c4 webapp samples/ --assistant
```

**It is the only feature that sends anything off your machine**, and what
it sends is the workspace source. Without `--assistant` it is not
available. The key is read from the environment when it is used, and is
never stored, logged or shown.

### For scripts that call the Studio's HTTP API

`GET /api/files` returns objects instead of strings, and lists `!include`
fragments as well as workspaces:

```json
[
  {"path": "complete/hedge-fund/workspace.dsl", "kind": "workspace"},
  {"path": "complete/hedge-fund/model/people.dsl", "kind": "fragment"}
]
```

Keep the entries whose `kind` is `workspace` to get the old list.
`GET /api/capabilities` reports whether the Studio or the Viewer is
running.

---

## Renamed to c4studio

The project used to be called `pystructurizr-studio`. Everything named
after it changed at once, starting with the first release after 0.1.0:

| What | Before | After |
| --- | --- | --- |
| PyPI package | `pystructurizr-studio` | `c4studio` |
| Command | `pystructurizr` | `c4` |
| Python import | `pystructurizr` | `c4studio` |
| Node override | `PYSTRUCTURIZR_NODE` | `C4STUDIO_NODE` |
| VS Code settings and commands | `pystructurizr.*` | `c4studio.*` |
| VS Code extension | `pystructurizr-vscode` | `c4studio-vscode` |

To upgrade:

```bash
pipx uninstall pystructurizr-studio && pipx install c4studio
```

Then change `import pystructurizr` to `import c4studio`, and any scripted
`pystructurizr <command>` to `c4 <command>`. The GitHub Action's
`version` input now defaults to `c4studio`; a workflow pinning
`pystructurizr-studio` must be updated.

The repository moved to `geoffkoh/c4studio`. GitHub redirects the old
address, but update your links, because the redirect stops working if
anything else ever takes the old name.

DSL files and `*.layout.json` files are unchanged and load as they are.
`PYSTRUCTURIZR_NODE` is still honoured as a fallback; `C4STUDIO_NODE`
wins when both are set. Preferences the browser remembers, such as line
style and snap-to-grid, reset once to their defaults.

---

## Python API changes before 0.1.0

These matter only if you use c4studio as a Python library and wrote code
against a version before 0.1.0, when the model was reshaped to match
Structurizr's own.

### A workspace holds a model and a view set

`Workspace` is composed of a `Model` (people, software systems,
relationships, deployment nodes and environments, enterprise) and a
`ViewSet` (the views, grouped by type, plus their configuration), instead
of flat lists:

```python
from c4studio.models import Model, Workspace

workspace = Workspace(name="W", model=Model())
workspace.model.people          # the people
workspace.views.container_views # the container views
```

The old shortcuts still work: `workspace.people`,
`workspace.software_systems`, `workspace.relationships`,
`workspace.find_element(...)`, and iterating, indexing or appending to
`workspace.views`. Only constructing a `Workspace` with element lists as
keyword arguments stopped working; pass a `Model` instead.

### Field changes

- **`DeploymentNode.instances` is a string**, defaulting to `"1"`, so it
  can hold Structurizr's ranges such as `"0..N"`. Compare against `"3"`,
  not `3`.
- **`parent_id`** on containers, components, deployment nodes and
  infrastructure nodes records the element's parent. The parsers fill it
  in; set it yourself only when building elements by hand.
- **`AutomaticLayout` separations** default to Structurizr's 100 / 50 /
  50, and a view's own `autoLayout` values are honoured.
- **`Terminology()`** defaults to Structurizr's wording ("Person",
  "Software System", …) instead of empty strings.
- **Showing or hiding metadata** is done with the style properties
  Structurizr defines, `metadata false` and `description false`, on
  element and relationship styles. The short-lived
  `View.hide_element_metadata` and `View.hide_relationship_metadata`
  fields were removed; they never had an effect.
- **Additive fields**, all with safe defaults: workspace metadata (`id`,
  `version`, `revision`, created and modified dates and authors), view
  element `title`, `description`, `width` and `height`, relationship view
  `title` and link fields, `View.owner`, `icon` on custom elements,
  deployment nodes and infrastructure nodes, `Configuration.branding`,
  `Workspace.documentation` and `Workspace.decisions`, and
  `Perspective.title`.
- **`Workspace.validate()`** returns a list of problems, such as
  duplicate view keys; an empty list means the workspace is well formed.
