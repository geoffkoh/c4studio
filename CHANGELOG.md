# Changelog

The headlines of each c4studio release. For what a change means for
your files and what to do about it, read the
[upgrade guide](docs/MIGRATION.md). What is promised to keep working is
in [Compatibility](docs/compatibility.md).

Versions follow [semantic versioning](https://semver.org/). The VS Code
extension is versioned and released separately.

## Unreleased

- Custom views are drawn, in the Studio, `c4 render`, `c4 publish` and Mermaid.
- A custom element named in any other view has its box. It was missing, and its
  relationship pointed at nothing.
- An `image` view, which is not drawn, now gives a warning.
- `fontSize`, `width` and `height` in an element style are drawn, and `fontSize`
  and `width` in a relationship style. They are in proportion to Structurizr's
  defaults, and a box is never smaller than its text.
- `iconPosition` in an element style is drawn: `Top`, as before, `Bottom` or
  `Left`. The details card has a choice for it.
- A cylinder, folder or browser window that was resized, or placed by a workspace
  JSON layout, is as tall in the Studio as its size says. It was drawn taller by
  its cap, and its text sat in another place than `c4 render` put it.
- `branding` is deprecated and gives a warning. It will be removed in 1.0, as
  Structurizr removed it. For a logo, style the tag `Workspace:Icon`.
- `position` and `jump` in a relationship style, which are not drawn, now give a
  warning.

## 0.9.5 (2027-01-01)

- In documentation on a published site, `\|` in a table is a pipe, as on GitHub.
  It split the cell, and the rest of the row moved along.
- A view in `c4studio.calm.views` can leave out a relationship: `exclude` takes
  its `unique-id`, and `tag:Name` now matches relationships as well as nodes.
  If a view already excludes a tag that relationships have, those lines go too.

## 0.9.4 (2027-01-01)

- **+ New** in the Studio asks whether to write Structurizr DSL or FINOS CALM,
  with the same four starters in each. `c4 new` does the same with
  `--format calm`, or a file name ending in `.json`, into which it used to
  write DSL.

## 0.9.3 (2026-12-29)

- The key says each `c4studio.legend` text once for a colour and outline. It
  repeated the text for every shape, dash pattern and arrowhead that other
  styles gave those elements and lines.
- A line that runs through a boundary's title no longer strikes out the words:
  the title is drawn over the line, on the boundary's own colour. Only
  diagrams with such a line change.
- Dotted lines, borders and boundaries are round dots, as wide as the line and
  spaced to match. They were short dashes in `c4 render` and whatever the
  browser drew in the Studio.
- `c4studio.badges.color` can colour one kind of record: `"#b3261e, ASM: #e8741c"`
  makes the badges starting `ASM` orange. Badges in the plain colour come
  first.
- A `Circle` or `Ellipse` is drawn at the `width` and `height` its style gives,
  which were ignored. A name with no room inside goes under it.
- `c4studio.label.position` `below` in a style puts the text under any shape, for
  the events of a business process.
- Lines end on a circle or ellipse, not on the rectangle round it.
- The `Diamond` shape is a diamond, where it was a rounded box. It is 56 pixels
  across unless the style has a `width` and `height`, with its text under it
  when there is no room inside.
- `c4studio.glyph` can be set in a style, for every element or relationship with
  a tag. An element's own sign wins, and `none` removes it.
- `c4studio.glyphs.hide` on a view leaves signs out of it, so change markers
  such as `+` and `~` can show only in the view about the change.
- `c4studio.type`, on an element or in a style, replaces the line under a name:
  `L4 function` is drawn as `[L4 function]` where it said `[Software System]`.
- A key in `cues` mode never has two rows with one label: rules that share a
  caption share a row, with a swatch for each.
- The ring after a proposed name keeps a clear gap from its last letter whatever
  font draws it, and keeps off the folded corner of the `Document` shape.
- `c4studio.boundary.type` `false` in a style leaves `[Group]` or
  `[Deployment Node: …]` off a boundary's label.
- A view with no relationships is laid out as a grid, and so is each group in it,
  where it used to be one long line.
- CALM: `c4studio.group` in a node's metadata draws it inside a named group, such
  as a network zone, and `c4 export --format calm` writes groups that way.
- CALM: `c4studio.calm.views` in the architecture's metadata defines views of its
  own, as `{key, type, scope, include}`, for traceability, change views and
  whatever else the standard set does not show.
- A style rule for groups can end in a wildcard: `Group:BA-PRC-*` styles every
  group whose name starts with `BA-PRC-`.
- `c4studio.tags.protected` on the workspace lists tags, such as `AI` or
  `Secret`, that every element carrying one shows first, on top of the two its
  own `c4studio.tags.show` may name.
- `c4studio.highlight` on a view, such as `tag:Retiring` or a list of elements,
  draws everything else in it faint, in the Studio, in images and on a
  published site.
- `c4 lint` has a new check, `unbacked-dependency`: something tagged `In scope`
  that relies on something tagged `planned` needs an `ASM-` or `RSK-` badge on
  the relationship or on what is planned. `c4studio.lint.json` can name other
  tags and badges.
- The notation sample is one folder, `samples/notation/`: the same model in
  Structurizr DSL and in CALM, with one theme file for both.
- `c4studio.badges.style` draws badges `solid`, `outline` or `dashed`, for all of
  them or by how they start, such as `ASM: outline, OPN: dashed`.
- The buttons that expand and collapse are both top right and look alike.
- A collapsed group is the size of a box, not of the open group, and saving the
  layout while it is collapsed keeps its open size and where its members are.
- A published site explains its badges. Keep what they stand for in
  `records.json` beside the workspace, in the words CALM uses for a node, and a
  click on a badge such as `ASM-008`, on a box or a line, opens its record:
  title, status, description, details and where it applies. Element pages list
  their badges, and a badge with no record is a warning.
- A `records` section of a publish template reads JSON and YAML files too. The
  `architecture-portal` and `architecture-view` templates read `records.json`
  as a Records tab.
- Images in documentation and decision records are shown, in the Studio and on
  a published site. `c4 publish` copies them into the site, and warns of one
  that is missing or outside the workspace's folder.
- A link from one document or decision to another opens it, in the Studio and
  on a published site.

## 0.9.2 (2026-12-29)

A house notation: diagrams that say what is new, whose it is and what is
still open, in the DSL and in FINOS CALM. And the Studio's diagram and editor
can share the page three ways. Nothing here is drawn unless a model asks for
it, apart from what the [upgrade guide](docs/MIGRATION.md) lists.

**The Studio**

- The Studio can show a diagram in greyscale or with a colour-vision deficiency
  (**View ▾ › Seen in**). Exports keep their colours.
- The Studio's file list says what each file is written in: DSL, JSON
  (Structurizr's) or CALM. Only CALM files were marked.
- The Studio's diagram and source editor can be side by side, one above the
  other, or tabs, chosen with three buttons beside **Source**. A window with
  no room for both shows tabs, where it showed a rail.

**Drawing**

- In a FINOS CALM architecture, `c4studio.*` keys in a node's or
  relationship's `metadata` work as the same properties do in DSL, and
  `c4studio.tags` gives it tags for a theme's rules to match.
- Outlines and lines can have widths such as 1.5, with
  `c4studio.strokeWidth` and `c4studio.thickness` in a style's properties.
  A fraction in `strokeWidth` or `thickness` itself was cut down to a whole
  number, and is now ignored with a warning.
- Boundaries can be styled: by `Boundary`, `Boundary:SoftwareSystem` and the
  like, `Group`, `Group:<name>`, or a tag on the system, container or
  deployment node. `c4studio.fill.opacity` sets how strong the fill is, and
  `c4studio.boundary.label` moves the label to the top. A style that already
  named such a tag was ignored on boundaries and is now drawn.
- `c4studio.boundary.style` `zone` draws a boundary as a place, such as a
  network or an account: a thin line, and its name on a filled tab, whose
  colour `c4studio.boundary.tab` sets.
- `c4studio.shape` in an element style draws shapes Structurizr has no
  keyword for: `Pill`, which grows wider for a long name,
  `Chevron`, `Document`, `Parallelogram`, `Card` and
  `Node`, a box with depth that also draws a deployment node round its parts.
- `c4studio.fill.pattern: hatch` in an element style lays slanted lines over a
  box's colour.
- `c4studio.tags.show` on an element draws one or two small tags under its
  type.
- `c4studio.label.id` on an element prints its identifier above its name.
- `c4studio.proposed: true` on an element draws a small ring after its name.
- `c4studio.color.secondary` in an element style colours the type, description
  and identifier lines apart from the name.
- `c4studio.initiator` on a relationship draws a dot at the end that starts the
  exchange.
- `c4studio.glyph` works on a relationship too, beside its label or on the line.
- `c4studio.label.color` in a relationship style colours the label, with the
  line's own colour if you like.
- `c4studio.ref` on a relationship puts a number on its line and lists the
  number in the key with its description, technology and properties.
- `c4studio.legend.mode: cues` on a view or the workspace gives the key one row
  per style rule in use, each showing only what that rule sets.
- A view's title can include its own or the workspace's properties, as in
  `title "${scope}: ${moment}"`.
- `c4 render --panels a,b,c` draws several views side by side as one SVG, a
  heading over each. `c4studio.panels.<name>` names such a set, which
  `c4 publish` also gives a page.
- `c4 render` and `c4 publish` take a CALM timeline: one panel for each moment,
  headed by its name and date.
- `c4studio.arrowhead` in a relationship style ends its lines in a `filled`,
  `open` or `hollow` head, or none.
- `c4studio.badges` on an element or a relationship draws short texts, such as
  record ids, as pills on the box's edge or beside the line's label. The
  details card lists them all.
- `c4studio.glyph` on an element draws a small sign in a top corner: `?`,
  `hourglass` or `cross` for its state, `+`, `~` or `-` for a change.
- `WebBrowser` and `Window` are drawn as one window: the border goes round
  the title bar too, the bar is a darker shade of the element's own colour,
  and a browser has an address bar. Their size is unchanged.

**Fixes**

- The arrow keys move a clicked element by 1px, or 10px with Shift, as
  documented. They moved it by 5px or 20px. With Ctrl, Alt or ⌘ held they
  no longer move it without saving.
- Moving a box while the diagram is still animating keeps the move. It was
  undone, and every box was saved half way to its place.
- A theme file with rules for relationships is no longer listed, or opened, as
  a FINOS CALM architecture.

**Samples**

- The repository's samples are grouped by purpose, one folder each:
  `samples/structurizr/start-here/`, `features/`, `complete/` and
  `rendering-checks/`, and `samples/calm/features/`. Links to the old paths
  no longer work: `hedge_fund/` is `complete/hedge-fund/`,
  `logistics_network.dsl` is `features/full-dsl-tour/`, `delta_release.dsl`
  is `features/marking-change/` and `architecture_view/` is
  `complete/insurance-claims/`.
  `samples/README.md` lists them all, and internet banking is there in both
  languages to compare.

## 0.9.1 (2026-12-25)

Fixes from a review of the whole codebase, and documentation for CALM.

**Security**

- Raw HTML in a workspace's `!docs` and `!adrs` is shown as
  text in the Studio. It ran as part of the page, so a workspace from
  someone else could run script there.
- The Studio answers only to this machine's own names, so a web page that
  points its own name at your machine cannot read or change your files.
  Serving another address with `--host` works as before.
- `c4 generate` and `c4 render` never write outside the output folder,
  whatever a view's key is.

**Everything else**

- A FINOS CALM architecture can have documentation and decision records:
  name their folders with `c4studio.calm.docs` and `c4studio.calm.adrs` in
  its metadata. CALM's own `adrs` list is shown too, web addresses as links.
- Theme files apply every style property. `border`, `iconPosition` and
  `properties` on elements, and `style`, `routing` and `properties` on
  relationships, were ignored; and a rule for the dark colour scheme was
  painted as if it were for the light one.
- `c4 publish --clean` refuses a folder that holds the workspace or the
  current folder, and keeps the old site when a publish fails.
- The VS Code extension installs the current c4studio for someone who has
  none; it installed 0.2.0, and its preview then said there were no views.
- `include *` with named elements shows both, as in Structurizr. The named
  elements used to replace everything the wildcard brought in.
- Two elements with the same name and no alias no longer share an id. A
  container "Database" in each of two systems, or a node "Server" in each
  of two environments, used to be merged into the first; and a container
  named as its system hung the view. An alias used twice is reported.
- Layout saves that overlap no longer lose each other's work, named layouts
  included, and a layout file that cannot be read is kept as
  `<name>.broken.layout.json` rather than overwritten. Saving a file keeps
  its permissions.
- Deleting or renaming a workspace in the Studio no longer takes the layout
  of another workspace with the same name, such as `shop.json` exported
  beside `shop.dsl`.
- Unsaved edits in the Studio's editor stay in their tab when the file
  leaves the workspace, because its `!include` was removed or another
  workspace was opened. They were dropped without a word.
- The diagram and the source no longer show the previous version of a model
  after an edit that lands while they are being drawn.
- A damaged layout file, a file that is not UTF-8 and a workspace that is a
  link to another folder no longer stop the Studio from opening it.
- `c4 webapp --viewer` refuses the assistant.
- A save that lands while the Studio is reading the file again is picked up.
- The DSL is read as Structurizr reads it in more places: identifiers with
  hyphens (`web-app`), `\"` and `\n` in strings, unquoted web addresses, and
  constants defined from earlier constants. See the migration guide.
- `c4 check` reports every mistake inside a group, a deployment environment
  or a view, not only the first, and a missing closing quote on its own
  line. A file that is not UTF-8 is reported instead of failing.
- An apostrophe in a `!script` comment no longer hides the rest of the file.
- Structurizr JSON: relationships in a deployment are read and written where
  Structurizr keeps them, and what a view leaves out stays left out.
- `c4 diff` compares deployment elements, properties, instance counts and
  the parent an element is in, and no longer leaves a copy of the old
  revision in the temporary folder.
- A file with Windows line ends keeps them when edited in the Studio, and no
  longer shows as unsaved after a reload.
- Recolouring one element whose name has a comma or a quote, collapsing a
  group whose name has a comma, and dynamic views over identifiers that
  hold `__` all work.
- Published pages render code fences with titles, `~~~` fences and links
  with underscores in their address.
- The README and the site say that theme, icon and logo addresses in a
  workspace are fetched, and how to avoid it.

## 0.9.0 (2026-12-22)

- `!identifiers hierarchical` is honoured: an alias is registered under its
  parent (`shop.api`), and a bare name that no longer resolves is
  reported, with the full name suggested.
- `!decisions` is read, and decision records can be MADR or log4brains as
  well as adr-tools, with an `exclude` block.
- When several styles match, they apply in tag order, as in Structurizr;
  deployment instances take their element's styles first.
- A relationship to an element that does not exist is reported.
- Published decision pages show their title once and colour status
  badges by meaning.
- `c4 render --perspective` puts a relationship's value on its label.
- A boundary is always wide enough for its label.
- Theme, icon and logo URLs are followed only over `http` and `https`.
- Line style previews in the Studio's details card survive a reload.
- On Windows, names with dashes, arrows or accents are no longer garbled in
  `c4 render`, `c4 diff` and CALM pattern checks, and a CALM mapping named
  by a `file:` URI is found.
- Tested on macOS, Windows and Python 3.14 as well as Linux.
- A compatibility policy, this changelog, and a security policy.

## 0.8.1 (2026-12-22)

- FINOS CALM architectures are editable in the Studio: completion, go to
  definition and rename for ids, recolouring through a theme file, and a
  read-only switch.

## 0.8.0 (2026-12-21)

- ELK is the default layout engine.
- `c4 publish` takes templates: records, capability maps, data flow and
  lineage, and a dashboard front page. Bundled: `default`,
  `architecture-view` and `architecture-portal`.
- Theme packs restyle a published site (`corporate`, `slate`,
  `midnight`); a template can make the site interactive.
- Published diagrams are clickable, and each element has a page.
- The assistant is a chat window.
- `c4 webapp` reads a configuration file.
- A CALM architecture can be styled with a theme file.

## 0.7.0 (2026-12-15)

- FINOS CALM architectures open in the Studio and the command line:
  check, lint, render, publish, diff, and `c4 export --format calm`.
- A `.json` file is recognised by its content.
- A relationship can end at a group.

## 0.6.0 (2026-12-10)

- ELK, a second layout engine, alongside dagre.
- Model rules: a schema of house rules checked by `c4 lint` and shown in
  the Studio.
- Deployment views follow Structurizr more closely.

## 0.5.0 (2026-11-29)

- Icons: a picker, icon packs, and a bundled outline set.
- Workspace logos and recolouring from the details card.
- `c4 render` matches the Studio: shapes, wrapping, line style, legend.
- Resizable boxes, and layouts read from workspace JSON.

## 0.4.0 (2026-11-09)

- `c4 lint`, `c4 diff`, `c4 impact` and `c4 publish`.
- The editor is a panel beside the diagram.
- `workspace extends` with a local file.

## 0.3.0 (2026-09-13)

- The Studio edits the DSL beside the diagram, with completion and live
  diagnostics; `--viewer` keeps it read-only.
- The optional assistant, off by default.

## 0.2.0 (2026-08-29)

- First release as `c4studio` (formerly `pystructurizr-studio`), with the
  `c4` command.
