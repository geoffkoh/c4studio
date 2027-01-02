# Feature parity: c4 webapp vs. Java Structurizr UI

An assessment of the original Java Structurizr web application
(`structurizr-application` — the codebase behind Structurizr Lite /
on-premises, JSP + JointJS) against the c4studio React webapp.
Originally written in July 2026 from a source-level review of
`structurizr-application` (JSP views, `structurizr-diagram.js` ~8k LOC,
`structurizr-ui.js`); updated after the PP-42…PP-49 roadmap landed, which
implemented every item in the original recommended roadmap.

The Java source these comparisons are made against is checked out beside
this repo at `../structurizr/` — `structurizr-dsl` for syntax (each parser
carries a literal `GRAMMAR` string), `structurizr-core` for model fields and
defaults, `structurizr-application` for the web UI. Check it rather than
inferring behaviour from this document when the two might disagree.

## Where the Java UI's functionality lives

| Java surface | What it does |
| --- | --- |
| `diagrams.jsp` + `structurizr-diagram.js` | Interactive diagram editor (JointJS): rendering, layout, styling, editing |
| `documentation.jsp`, `decisions.jsp` | Markdown/AsciiDoc docs and ADRs with embedded diagrams |
| `explore.jsp`, `graph.jsp`, `tree.jsp`, `model.jsp` | Model exploration outside curated views |
| `dsl-editor.jsp` | In-browser DSL editing with live re-render |
| `theme-browser.jsp`, themes/styles engine | Tag-based element/relationship styling, shared themes |
| workspace API + locking/branches/users | Multi-user workspace management |

## Diagram rendering

| Feature | Java UI | c4studio | Notes |
| --- | --- | --- | --- |
| System landscape views | ✅ | ✅ | With enterprise boundary around internal elements |
| System context / container / component views | ✅ | ✅ | Correct C4 semantics incl. implied-relationship lifting |
| Dynamic views + animation steps | ✅ | ✅ | Ordered numbered steps; All/prev/next/play controls with step highlighting and dimming |
| Deployment views | ✅ | ✅ | Nested deployment nodes, container/system instances, derived instance edges, environment + scope filtering as upstream: infrastructure-only branches and other systems' instances kept, the scoped system's own instance left out; include/exclude applied, replicated instance relationships selectable by instance pair, source or destination (untagged, as upstream) |
| Boundary nesting | ✅ | ✅ | Nested group nodes, any depth |
| Expand element in place | ❌ (navigation only) | ✅ | Multiple containers expandable inside a container view — c4studio goes beyond the Java UI here |
| Collapse a group to one node | ❌ | ✅ | Group boundaries collapse to a stand-in node with member edges lifted and merged; the − / ＋ toggle state persists in the layout sidecar (`expanded`/`collapsed` sections, PP-114). A merged line whose descriptions differ reads `N relationships [n]`, keyed in the legend and the details card, so an export says what it stands for (PP-229) |
| Move the diagram title / key | ❌ (fixed placement) | ✅ | Title and legend are draggable out of the way; dragged positions persist in the sidecar's `chrome` section, double-click returns one to its computed placement (PP-117). Headless `c4 render` keeps the default placement |
| Element sizing | ✅ fixed per style: default 450×300 (Person 400×400), overridable with the `width`/`height` element-style properties | ◐ | Boxes are 200 wide and **sized in height to their own text** — measured once in `nodeMetrics.ts` and shared by dagre, the SVG emitter and the CSS clamps, so a wordy element grows instead of clipping (PP-118). Text is measured from a table of glyph widths taken in the browser at each drawn size, so `c4 render` breaks a line where the canvas does (PP-223). `c4 render` draws each box as tall as the Studio does, worked out from the Studio's CSS (`nodeDrawnBox`) and checked against the canvas to a tenth of a pixel by `e2e/render-fidelity.spec.ts`; dagre still reserves a slot with a 110px floor, and the box sits at its top (PP-257). A box can be resized in the Studio (PP-224) and is saved per view in the layout sidecar, which `c4 render` honours; it cannot be made smaller than its own text, which wraps to the new width. The `width`, `height` and `fontSize` style properties are drawn in proportion to Structurizr's defaults, the sizes as a minimum (PP-436); elements placed by a workspace JSON layout take them as Structurizr's own pixels (PP-220), text centred in the box (PP-228) |
| Tag-based styles (colours, text colour) | ✅ | ✅ | DSL `styles` block; implicit Element/kind tags, declaration-order overrides; a container or software-system instance also matches the styles of what it instantiates, `Container`/`Software System` included, as upstream's `getAllTagsForElement` (PP-268); full property set incl. strokeWidth/iconPosition, relationship style/routing/jump/position/opacity, and `light`/`dark` colour-scheme variants (parsed + JSON). Relationship styles are painted by the viewer and headless render — `color`, `style`/`dashed`, `thickness`, `opacity` — with upstream's dashed/2px/#444444 default (PP-116); and `fontSize`/`width` for its label (PP-436); `jump`/`position` remain unpainted and warn. `iconPosition` is drawn, `Top` by default where upstream's is `Bottom` (PP-235). `metadata`/`description` on element **and** relationship styles are honoured by every renderer (PP-90) — the graph blanks the suppressed text so Mermaid, flowchart and the webapp all drop it. The Studio's details card names the styles that paint a selection and opens the editor at one (PP-230), and recolours a box (background, text, border) or a line (colour, dash pattern) by editing the DSL: every element with a tag, or one element given a tag of its own (PP-231). Its Icon row picks an image from `icons/` beside the workspace, searched rather than browsed, previewed on the canvas and written as the style's `icon` (PP-233), or one of Tabler's outline icons, which ship with c4studio and are copied into `icons/tabler/` with their licence when used (PP-239). Picking widens the card into a browser: suggestions, recently used, packs and categories, synonym-aware search and a windowed grid (PP-244); a search ranks the word typed above its synonyms and folds variants (`-x`, `-off`, `-2`) under their icon (PP-247); the box being given an icon is panned clear of the widened card (PP-249) |
| Shapes | ✅ (full set) | ✅ | Person/Robot, Cylinder/Bucket, Box, Circle/Ellipse, Pipe, Hexagon, Diamond (PP-402), Folder, WebBrowser/Window, MobileDevice portrait/landscape; remaining exotics (Terminal, Shell, Component) fall back to rounded box, in `c4 render` as on the canvas (PP-259). `c4 render` draws each from the Studio's CSS rule for it — the cylinder's cap and curve, the pipe's round ends, the folder's tab, the browser's bar, the device frames, the hexagon's quarter slant — so the file matches the canvas (PP-258) |
| Themes (remote theme URLs) | ✅ | ✅ | `theme "https://..."` fetched, cached and merged (workspace styles win); `theme default` resolves to the built-in theme URL as upstream does; official AWS/Azure/GCP themes attach service logo icons |
| File-based themes (`theme <file>`) | ✅ | ✅ | Inlined at parse time with icons as `data:` URIs, as `ThemeUtils.inlineAllStylesFromTheme` does, so they work offline everywhere (PP-199). One difference: upstream lets line order decide against the workspace's own styles; here the workspace always wins |
| House notation: widths such as 1.5, own shapes, hatching, badges, corner signs, tags, identifiers, arrowheads, numbered lines, zones, a key by cue, views side by side, a highlighted view | ❌ | ✅ | c4studio extensions, not parity items (PP-362 … PP-388, PP-399 … PP-414): `c4studio.*` properties that Structurizr ignores, over standard values it draws instead. Listed on the site's "Drawing your own notation" page; `samples/notation/workspace.dsl` uses them all |
| Element icons | ✅ | ✅ | `icon` style property and theme icons render in the node. A file path is resolved against the file the style is in and embedded as a `data:` URI at parse time, as upstream's `ElementStyleParser.parseIcon` does (PP-232); a missing or unusable file is an `icon-not-found` warning rather than upstream's hard error. Beyond upstream, `c4studio.iconTint` draws a one-colour glyph in the text colour (PP-234), and an SVG drawn only in `currentColor` is tinted without being asked (PP-239) |
| Workspace logo (`Workspace:Icon` style) | ✅ | ✅ | Upstream's replacement for `branding { logo }` (structurizr-application 2026.02.01). Drawn beside the diagram title on every surface and in the top bar and published site (PP-237). Upstream puts the title block bottom-left; here the logo follows the title wherever it is (top by default, draggable). The dark variant is not drawn. The Studio's details card picks it from the workspace's images or copies one into `brand/` (PP-238); upstream has no picker |
| Element metadata (`[Container: Tech]` + description) | ✅ | ✅ | |
| Auto-layout | ✅ (dagre, per-view direction) | ✅ | Recursive compound dagre; honours `autoLayout lr/tb/bt/rl` **and its rank/node separations**, in the viewer and in `c4 render` alike (PP-102 — they were parsed and sent but discarded by a hardcoded default until then). `AutomaticLayout` defaults match structurizr-core's 100/50/50; a view declaring no `autoLayout` keeps the viewer's own 90/60. **A second engine, ELK** (PP-277), is chosen per view or per workspace with the `c4studio.layout.engine` property (`elk`, the default since PP-305, or `dagre`), or for one render with `c4 render --layout-engine`, or once from the Studio's Reset layout menu. ELK lays out the whole nesting in one pass and reserves room for line labels; its orthogonal routes and label places are kept and saved (PP-278) until a box at either end moves or a line style is chosen. Upstream's `autoLayout` has no engine argument (checked against the reference checkout's `AutoLayoutParser`), which is why this is a property |
| Default view (`default` keyword) | ✅ | ✅ | Recorded in the configuration; views index flags it and lists it first so the webapp opens it |
| Multi-selection tools | ❌ (selection moves together; no align/distribute) | ✅ | Align left/centre/right/top/middle/bottom and distribute horizontally/vertically from a toolbar that appears with two or more selected, plus arrow-key nudge (10px with Shift). Geometry works in absolute coordinates so nodes inside a boundary line up visually, not just within their parent (PP-101) |
| Drag nodes / persist layout | ✅ (full editor) | ✅ | Drag autosaves to a `<source>.layout.json` sidecar, restored on load and live reload; Reset returns to auto-layout. Multi-level-nested views re-run auto-layout on restore. **Named layouts** (PP-197): the toolbar's Layouts menu keeps the current arrangement of a view under a name — positions, sizes, waypoints, routes, label offsets, expansion and chrome — and loads one back, after asking, as the working layout; autosave and `c4 render` keep using the working layout. Snapshots live in the same per-user sidecar (`snapshots` section), so they are not shared through git, and work in Viewer mode like any other layout write. Upstream has one layout per view, stored in the workspace |
| Edge routing | ✅ (orthogonal/curved, manual vertices) | ✅ | Bezier / straight / step / smooth-step, centre-anchored floating anchors, plus draggable waypoints persisted per edge id (PP-76). In the step styles a hovered line shows a handle on each straight run; dragging one slides the run sideways and the line stays orthogonal, attaching along the node's side (PP-196). A re-routed edge keeps its route in every line style and in `c4 render`; its corners are stored as waypoints, which the route passes through — as upstream's JointJS orthogonal router treats vertices. Double-clicking a run (or **Add step here** on right-click) splits it into a step with handles of its own; dragging a step flat removes it. Each end has a handle that, dragged onto the element, pins the line to that side — top, right, bottom or left — with the attachment still sliding along the side to follow the route (PP-201). Pinned sides are stored in the sidecar's `sides` section, drawn the same by `c4 render`, and captured by named layouts; Reset route clears them. The toolbar's line style is saved per view in the sidecar's `lineStyle` section, and `c4 render` draws it through the same `edgePath.ts` geometry as the canvas, Bezier when none is saved, with parallel lines bowed apart and labels wrapped at the canvas width (PP-222). Upstream has no per-end side choice; its routes always attach where the router puts them. The DSL's `routing Orthogonal` style is still parsed but not painted |
| Relationship label placement | ✅ via the `position` relationship style (0–100 along the line; parsed here but **not yet honoured**) | ◐ + extension | Labels are draggable to any offset, persisted per edge id in the layout sidecar as per-user UI state; double-click returns one to the line (PP-100). Upstream has no per-view label position, so free 2-D placement is ours; honouring `position` as the *default* placement remains open |
| Diagram title | ✅ (`structurizr.shapes.DiagramTitle`, a shape inside the diagram) | ✅ | Same placement — drawn inside the diagram by the headless renderer, and a node rather than a Panel in the viewer so PNG/SVG export captures it (PP-99). `render --no-title` omits the heading; the SVG `<title>` is metadata and stays |
| Diagram key / legend | ✅ upstream calls it a **key** (`createDiagramKey()`, `structurizr-diagram.js:4776`), built from `elementStylesInUse` **and** `relationshipStylesInUse`, laid out in columns, and exported as a *separate* image ("Export diagram and key/legend to PNG/SVG") | ◐ | Derived once in `graph/view_graph.py`, so the viewer, exports and `c4 render` show the same entries, named by the style tag that produced them (`Datastore`) rather than the C4 kind, with externals called out (PP-99). Relationship styles get rows too (PP-174): one per distinct `(label, colour, lineStyle, thickness)` drawn as the line with an arrowhead, labelled with every matched tag joined as upstream's `createTagsList` joins them, plus a `Relationship` row for unstyled lines — upstream resolves every relationship to a style, so the default dashed line is explained rather than left bare. A relationship row carries only what a style set, so the renderers' own defaults (`edgeDefaults.ts`) draw the rest; dashes are drawn at swatch scale, since an 18px line at the real width-scaled ratios fits one dash and reads as solid. While a perspective is shown the rows are replaced by that perspective's values (PP-176): the diagram is painted by perspective, so style rows would explain colours it is no longer using. Upstream is no guide — its key is a separate modal, built once, that the perspective filter never touches. A row can be named by a `c4studio.legend` style property instead of its tag (PP-175), which upstream has no equivalent for — upstream's `AbstractStyle` carries only tag, colour scheme and properties, so there is no label to set; rows take a second line when any label needs one. Remaining differences from upstream: it is **embedded below the diagram** rather than exported separately, and an *element* row is labelled by the last matching tag where upstream joins them (pinned by `tests/test_samples/test_delta_release.py`; changing it would churn every committed diagram). `render --no-legend` omits it |
| PNG/SVG export | ✅ | ✅ | Toolbar buttons; diagram-bounds crop, 2× PNG. Also headless: `c4 render` draws the same diagram as standalone SVG with no browser (PP-93), using the same layout code so positions match the web app. Theme icons are embedded as `data:` URIs (PP-94), so the file keeps no external references |
| Filtered views (tag include/exclude) | ✅ | ✅ | `filtered <baseKey> <include\|exclude> <tags> [key] [title]`; implicit tags participate; empty boundaries pruned; layout direction inherited from the base view |
| Custom / image views | ✅ | ◐ | Custom views are drawn everywhere (PP-435). Image views are parsed and round-tripped, not drawn, and warn |
| Per-type view fields (`enterpriseBoundaryVisible`, `externalSoftwareSystemBoundariesVisible`, `containerId`, `externalContainerBoundariesVisible`, `generatedKey`, `dimensions`, `mergeFromRemote`) | ✅ | ✅ | Held on the single `View` dataclass with structurizr-core's names and defaults, and round-tripped through workspace JSON. Java's nine typed view classes are deliberately not mirrored — see PP-36 |
| Perspectives | ✅ | ◐ | **Static perspectives are rendered (PP-173), and the legend follows the shown perspective (PP-176).** A toolbar picker offers every perspective name in the model; anything without the chosen perspective fades to 0.1, as do the boundaries, and what has it gets a badge showing its value. `Perspective:<name>` and `Perspective:<name>[value==X]` element and relationship styles are resolved on the server, following upstream's `findStyleForPerspective`. Container and software system instances inherit perspectives from what they instantiate, as upstream does. An edge lifted from several relationships carries no perspectives, the same way upstream's implied relationships have none. **Dynamic perspectives** (a `url` polled for a live value) work behind `c4 webapp --dynamic-perspectives` (PP-179), **off by default**: unlike the assistant, the addresses come from the workspace file, so opening someone else's model must not make this machine call their hosts. The *server* fetches, not the page — most hosts would refuse a browser request for want of CORS headers, and a failure there would be silent. One request covers the workspace, values are keyed by URL (a DSL relationship has no id of its own), only `http`/`https` are followed, at most 50 distinct URLs per refresh, 10s timeout, 60s interval as upstream. As upstream, an empty body or a failed request falls back to the HTTP status, so a badge reads `503` rather than going stale. `c4 render` never fetches: a rendered file shows the values written in the DSL. `c4 render --perspective <name>` draws the same overlay headlessly (PP-178), a line's value as a pill after its label as on the canvas (PP-272), and the VS Code preview exposes it as `Show Perspective…` (PP-183), so a security or ownership view can be a committed artefact. `c4 render` also honours the layout sidecar (PP-180), so the file matches the arrangement made in the Studio; `--no-layout` forces a fresh auto-layout for output that is the same on any machine. |
| Animation of static views / health checks | ✅ | ◐ | Parsed from DSL + JSON export; not rendered |

## Navigation & exploration

| Feature | Java UI | c4studio |
| --- | --- | --- |
| Double-click drill-in (landscape → context → container → component) | ✅ | ✅ |
| Drill-out | ◐ (back button) | ✅ breadcrumb + boundary double-click |
| Drill-in on a published static site | not compared | ✅ | `c4 publish` links each box to the view that zooms into it (container view, else system context, for a system; component view for a container), else to an element page; a boundary links from its label. Plain SVG `<a>`, no script (PP-304) |
| Element catalogue on the published site | not compared | ✅ extension | A page per element (not instances): description, technology, tags, properties, contents, deployments, uses / used by lifted through containment with a Via column, and the views that draw it; indexed by kind at `elements/index.html` (PP-304) |
| View list / quick navigation | ✅ | ✅ sidebar |
| Element tree | ✅ (`tree.jsp`) | ✅ sidebar |
| Full-model graph exploration | ✅ (`explore.jsp`, d3) | ✅ Explorer tab: whole static model at a selectable level (systems / containers / components), nested boundaries, declared relationships |
| Search | ✅ | ✅ Explorer search over every element (name/technology/tags/description/ancestry) with jump-to-element, details panel, "appears in" view links and show-definition |
| Keyboard shortcuts | ✅ | ✅ j/k views, u up, f fit, p/s export, h hover, a animate, ? help overlay |
| Animated relationships on hover | — | ✅ ours: the toolbar's Animate toggle marches the dashes of the hovered element's relationships, source to target, including a boundary's children; off under reduced motion (PP-195) |

## Authoring & workspace management

| Feature | Java UI | c4studio |
| --- | --- | --- |
| DSL parsing incl. `!include` | ✅ | ✅ |
| Element body metadata (`description`, `technology`, `url`, `tags`, `properties`, `perspectives`) | ✅ | ✅ parsed into the model + JSON export; perspectives drive the viewer's perspective overlay (PP-173); `properties` (but not `c4studio.*` settings) are shown in the Explorer's details panel and on each published view page, multi-line values as Markdown (PP-203) |
| `properties` at workspace / model / views scope | ✅ three distinct holders | ✅ `Workspace.properties` (top level of the JSON, as `AbstractWorkspace.properties`), `Model.properties`, and the views configuration. They were two-thirds wrong until PP-105: workspace properties were written to the views configuration, and `views { properties … }` was skipped entirely |
| Relationship metadata (positional tags + nested `tags`/`url`/`properties`/`perspectives`) and `this`/implicit-source relationships | ✅ | ✅ parsed into the model + JSON export |
| Default relationship colour | `#444444` (`structurizr-ui.js`, `LIGHT_MODE_DEFAULTS.color`) | ⚠ **`#707070` — a deliberate divergence.** Upstream's value is 9.7:1 on white and reads as heavy ink; relationships are supporting detail in a C4 diagram, not its subject. `#707070` is 4.95:1, still well clear of the 3:1 WCAG 1.4.11 floor for non-text. Thickness (2) and line style (dashed) still match upstream, and a workspace `styles` block overrides all three |
| `group` blocks (model level, element bodies, nested) | ✅ | ✅ membership on elements + JSON export; rendered as boundary nodes in the webapp and `Boundary` blocks in Mermaid |
| Custom elements (`element` keyword) | ✅ | ✅ drawn in custom views and in any view that names one; `include *` adds none to the built-in views, as upstream (PP-435) |
| Unknown `!directives` | ✅ (executed or errors) | ⚠ skipped with an `UnsupportedFeatureWarning` recorded in `Workspace.parse_warnings` |
| `deploymentEnvironment`, instances | ✅ | ✅ incl. instance counts, `deploymentGroup` declarations + instance membership, positional/nested instance tags, `healthCheck` |
| Live reload on DSL edits | ✅ | ✅ mtime heartbeat over source + `!include` fragments + docs; parse errors keep the last good workspace |
| In-browser DSL editor | ✅ (behind a feature flag, default off; Lite has none) | ✅ CodeMirror 6 editor, a panel beside the diagram since PP-214 (PP-125): shared-vocabulary highlighting, `POST /api/check` diagnostics as you type, ⌘S save through `PUT /api/source` with conflict detection. Read-only in Viewer mode (`--viewer`) and for files that are not valid UTF-8 |
| Documentation / ADR rendering | ✅ | ✅ `!docs`/`!adrs` directives, TOC reader, ADR status badges; a record's link to another record's file becomes `#<id>`, as the adr-tools importer does |
| `!const` / `!var` + `${NAME}` substitution | ✅ | ✅ preprocessing pass; const redefinition errors, unknown placeholders left intact |
| `!impliedRelationships` | ✅ (default on) | ✅ opt-in via `!impliedRelationships true`; implied relationships carry `linkedRelationshipId` and are deduped in the webapp |
| `!element` / `!relationship` extension blocks | ✅ | ✅ incl. relationship aliases (`rel = a -> b`) and adding children via `!element`. A relationship block takes `tags`/`url`/`properties`/`perspectives` and nothing else — it is a `ModelItemDslContext` upstream, so `technology` and `description` are not valid there either; both are now reported rather than dropped, along with an alias matching nothing (PP-103) |
| Include/exclude expressions (`element.type==`, `element.tag==`, `element.parent==`, `->id->`, `src -> dst`, `relationship.*==`) | ✅ | ✅ deferred resolution (forward references work); relationship exclusions honoured by the webapp |
| `!elements` / `!relationships` bulk blocks | ✅ | ✅ body re-applied per matched element/relationship, incl. the wildcard forms `*` (rewritten to `*->*` as upstream does), `"*->*"` and half-wildcards like `a -> *`. An expression matching nothing is a diagnostic rather than silence (PP-104) |
| `!script` / `!plugin` / `!components` | ✅ (executes JVM code) | ⚠ never executed: stripped/skipped with an `UnsupportedFeatureWarning`; CLI prints warnings to stderr |
| Workspace JSON import | ✅ | ✅ |
| Workspace JSON export (round-trip) | ✅ | ✅ CLI `export` + `languages/structurizr/json_writer` |
| Layout persistence | ✅ (in workspace) | ✅ (sidecar JSON next to the source). A layout stored in workspace JSON is honoured too (PP-220): element x/y, relationship vertices and Structurizr's box sizes (450×300 default, element-style `width`/`height`), boundaries fitted around their children, and a view upstream would auto-lay out (`automaticLayout`, or all elements at 0,0) laid out afresh. Text in those boxes is Structurizr's size too: 24px unless a style's `fontSize` says otherwise, name 1.4×, metadata 0.7×, centred (PP-228). Remote-theme sizes are not applied |
| Terminology from DSL | ✅ | ✅ parsed + JSON export |
| `branding` | removed in 6.0.0 | deprecated: read, exported and warned about, removed in 1.0 (PP-236) |
| Workspace `configuration { scope, visibility, users }` | ✅ | ✅ parsed + JSON round-trip (informational; no auth enforcement) |
| Multi-workspace, users, locking, branches | ✅ | ❌ (single local user by design) |
| Mermaid export | ❌ (PlantUML et al. via structurizr-export) | ✅ CLI, two targets, both rendered from the shared view graph (`graph/view_graph.py`) so C4 visibility and endpoint lifting match the webapp exactly. `-f mermaid` emits C4 syntax for `systemLandscape`/`systemContext`/`container`/`component` (PP-88); `-f flowchart` emits `flowchart`+`subgraph` for every view type, dynamic, deployment and filtered included (PP-89) |

## Roadmap status

The original recommended roadmap is fully implemented (Jira PP-42…PP-49,
PRs #20–#27): tag-based styles, autoLayout direction, PNG/SVG export,
live reload, system landscape views, dynamic views with animation,
documentation/ADR pages, and layout persistence.

The full-model explorer and search landed as the Explorer tab (PP-69):
`GET /api/model/graph` serves the entire static model at a selectable
abstraction level, with element search, a details panel showing
relationships and view membership, and show-definition into the Source
pane. Deployment elements remain view-only.

In-browser DSL editing, previously listed as a gap here, shipped in
Phase B of `studio-editor-plan.md`: Studio/Viewer modes (PP-119),
`POST /api/check` (PP-122), `PUT /api/source` (PP-124) and the CodeMirror
editor (PP-125).

### Remaining gaps, should they ever be worth closing

1. **Image views** — a long-tail Structurizr feature with niche
   usage; dropped in the October 2026 review. Dynamic perspectives, once
   listed here, shipped in PP-179.
2. **Multi-user anything** — locking, branches, accounts. Ruled out by
   design, not backlog: c4studio is local-first and shares through git.
   Worth knowing that upstream's own DSL editor is behind a feature flag
   that defaults off, and Structurizr **Lite** — the closest analogue to
   c4studio — has no DSL editor at all.

Manual edge vertices, previously listed here, shipped as draggable
waypoints in PP-76.

---

<!-- Moved from MIGRATION.md (PP-284): it is a maintainers' record, not upgrade advice. -->

## Deliberate model divergences from structurizr-java

These fields exist in c4studio but not in structurizr-java, or differ
from it. They are **intentional and supported**, not oversights, and were
reviewed against the Java model in July 2026. Recorded here because a
periodic "align with Java" pass keeps proposing their removal.

| Field | Why it stays |
| --- | --- |
| `parent_id` on `Container`, `Component`, `DeploymentNode`, `InfrastructureNode` | Load-bearing. The webapp reconstructs element hierarchy from it, and `view_graph` lifts relationships to their nearest visible ancestor through it — that is what makes a `person -> container` relationship render as `person -> system` on a context diagram. Java uses transient back-references instead; c4studio's model is serialised and re-read, so it needs the explicit id. |
| `Person.location`, `SoftwareSystem.location` | Java deprecated `location`, but the DSL keyword still exists and this is how external elements get their distinct styling: `view_graph._person_kind` / `_system_kind` consult it (falling back to an `external` tag). Removing it would silently flatten internal and external elements to the same colour. |
| `Perspective.url`, `Perspective.title` | Additive metadata, parsed from the DSL and round-tripped through workspace JSON. `title` was added deliberately by the PP-31 compatibility work; a later ticket proposed removing it, which would have undone that. Check the Java model directly before revisiting. |
| `icon` on `CustomElement`, `DeploymentNode`, `InfrastructureNode` | Java carries `icon` only on `ElementStyle`. Per-element icons are a convenience the renderer honours. |

By contrast, these **are** worth aligning and are tracked as bugs rather
than parity items, because the current behaviour loses data:
`DeploymentNode.instances` cannot express Structurizr's `"0..N"` range
syntax, and `Branding.font` drops the font URL.

`Terminology` defaults are **not** a divergence in practice: they are
populated in the dataclass, but `languages/structurizr/json_writer._terminology`
compares against those defaults and emits only values the workspace
actually set, so an undeclared terminology exports as `null`.

## FINOS CALM: c4studio's projection against `calm docify`

**Status (PP-286 … PP-295):** CALM 1.0–1.4 architectures load everywhere a
workspace does — `c4 check` (structure and projection), `c4 lint` (with
`--calm-pattern` through the CALM CLI), `c4 render`/`publish`/`generate`,
`c4 diff`, and the Studio: editable as JSON (PP-322, unless
`c4studio.calm.readOnly` locks the file) with release-aware completion,
go-to-definition and rename (PP-323), recolouring through the theme file
(PP-324) and assistant edits checked by the reader (PP-325); layout saves,
detailed-architecture drill-down. `c4 export --format calm` writes CALM. Custom C4 mapping files
and view families are architecture metadata. **Not done:** recolouring one
CALM element alone (CALM has no tags to give it), the VS Code extension (deferred,
D4 in `calm-plan.md`), and fetching anything by URL outside the CALM CLI.

c4studio draws a CALM architecture with FINOS's default C4 mapping and the
same projection rules as `calm docify`'s `c4-diagram` widget (PP-288). The
recorded `docify` output for every vendored sample, in
`tests/fixtures/calm/recorded/docify/`, is compared view by view in
`tests/test_languages/test_calm/test_project.py`: every element and relationship FINOS
draws, c4studio draws. Where the two differ, it is on purpose:

| Where | `calm docify` | c4studio | Why |
| --- | --- | --- | --- |
| Context and container views | Only relationships touching the scope | Every relationship between the elements shown | Structurizr's rule for `include *`; a CALM view is an ordinary c4studio view. |
| Component views | Any container with components | Containers with at least two components | One component is the container restated. |
| A node below a component | Nested as a component (a C4 conflict) | Drawn beside it in the same container, with `calm.composed-in` naming where it was, and a warning | The model has no level below components. |
| A person inside a system | Drawn inside, with a conflict | Drawn on its own, with a warning | People are top-level in the model. |
| A node with two `composed-of` parents | The first silently | The first, with a warning | Nothing is dropped silently. |
| A `network` deployed in a host, hosting nothing | A deployment node holding a placeholder container | An infrastructure node | The model's own concept for a load balancer or firewall; its connections are drawn to the instances it serves. |
| A relationship to an ecosystem | Not drawn | Drawn to the ecosystem's group boundary (PP-289), or the nearest enclosing group the view draws; left out of Structurizr JSON export, with a warning | Structurizr's groups cannot be relationship ends; c4studio extends them so CALM's meaning is kept. |
| The implicit system | "Implicit software system", id `__c4-implicit-system__` | Named after the architecture (`metadata.name`, else the file name), id `calm:architecture` | A readable name. Like every id the projection makes up (`deploy:<id>`, `<node>@<host>`), it is checked against the document's own ids, and a clash is an error. |
| Styles | Default C4 styles only | Structurizr theme files named by `c4studio.calm.theme` (PP-303), matched on `CALM:<node-type>` and `CALM:control:<id>` tags; files only, never fetched | CALM has no presentation layer; a theme shared with DSL workspaces gives one house style. |
| Documentation and decisions | `adrs` is listed as links; prose comes from `docify` templates | Folders named by `c4studio.calm.docs` and `c4studio.calm.adrs`, read as `!docs` and `!adrs` are, and CALM's `adrs` list: a Markdown file is read, a web address is a link and never fetched (`calm/records.py`) | An architecture's site has the same Documentation and Decisions sections as a DSL workspace's. |
| Flows | Not drawn | One dynamic view per flow; a response step for `destination-to-source` | CALM's flows are the dynamic views C4 already has. |
| A relationship to a `network` that hosts something | — | Drawn between the deployment nodes (PP-291, found by exporting `rendering-checks/deployment-flow/workspace.dsl`: a load balancer forwarding to a pod) | A host network is itself a deployment element. |

### Exporting to CALM

`c4 export --format calm` (PP-291) writes a workspace as a CALM 1.4
architecture; a workspace read from CALM is written back unchanged. The
mapping is the inverse of the projection above, so a DSL model exported and
read back has the same elements, of the same kinds, under the same ids, and
the same relationships (`tests/test_languages/test_calm/test_calm_export.py`, over
five samples; the same test runs `calm validate` on each export when the
CLI is installed). What does not survive, each reported as a
`calm-export:*` warning where it applies:

| Structurizr | CALM | Note |
| --- | --- | --- |
| Container or component | `service`, or `database` for a cylinder, `webclient` for a browser or mobile shape; a `calm.node-type` property or `CALM:<type>` tag wins | Styles only from the workspace and its theme files: a theme URL is never fetched for an export. |
| Deployment and infrastructure nodes | `network` nodes, with `deployed-in` | FINOS's mapping reads `network` back as a deployment node. One environment only (`--environment`); the others are reported. |
| Relationship technology, element properties | `metadata` | CALM 1.4 has no protocol field; `calm.*` properties are c4studio's own and not written. |
| Implied relationships | Left out | CALM has no implied relationships; they would come back explicit. |
| Group ends | Left out, with a warning | CALM can end a relationship at an ecosystem, but groups are not exported as ecosystems. |
| Dynamic views | Flows; a step against a relationship's direction is `destination-to-source` | A step that names no exported relationship is reported. |
| Empty descriptions | The element's or view's name | The CALM CLI refuses empty strings. |
| Views, styles, documentation, ADRs | Left out | CALM has no place for them. |
