# Where things stand, and what to pick up next

The working state of the repo between sessions. `roadmap.md` holds the
long-range plan and `studio-editor-plan.md` is the completed record of the
editor work; this file is the short horizon — what just landed, what is
open right now, and what to do next.

**Keep it current.** It is only worth reading if it is true, so update it
when you finish a run of work, not when you remember.

Last updated: **1 January 2027**, after the browser library (PP-427); before that **29 December 2026**, after the notation extension
(PP-399 … PP-414); earlier the same day, after the house-notation run
(`docs/notation-plan.md`: PP-362 … PP-388), the organised samples and editor
layouts (PP-390 … PP-394) and the 0.9.2 release that carries them (PP-395); before that **25 December 2026**, after a code review of the whole repo and the 0.9.1 release that fixed what it found (PP-338 … PP-353); before that **22 December 2026**, after the 0.9 run (`docs/0.9-plan.md`: PP-329 … PP-337); earlier the same day, after CALM editing in the Studio (PP-321 … PP-326, `docs/calm-editing-plan.md`), fresh doc screenshots (PP-320, `node scripts/doc-screenshots.mjs`) and the 0.8.1 release (PP-327);
earlier the same day, after the interactive, themeable
portal for `c4 publish` (PP-313 … PP-317); earlier the same day, after
publish templates and the Architecture View template (PP-306 …
PP-312); before that **20 December
2026**, after ELK became the default layout engine (PP-305); before that **15 December 2026**, after the 0.7.0 release (PP-298), CALM
highlighting in the editor (PP-296) and the architecture-as-code docs rework
(PP-297); earlier the same day, after FINOS CALM support
(PP-285 … PP-295, plan in `calm-plan.md`); before that **10 December 2026**, after the 0.6.0 release and the
site rework (PP-284); earlier, model schemas (PP-279 … PP-283); earlier the same day, after ELK's routes and labels
(PP-278); before that **9 December 2026**, after the ELK layout engine (PP-277),
which followed the network-security sample run (PP-266 … PP-275); before that **29 November 2026**, after the 0.5.0 release (PP-265) and
the render-fidelity run (PP-255 … PP-264); before that **25 November 2026**, after the icon browser review run
(PP-245 … PP-252); before that **18 November 2026**, after control-free exports (PP-227),
Structurizr's text size in JSON layouts (PP-228), a key to merged lines
(PP-229) and the picomatch advisory on PP-213; before that **9 November 2026**,
after the 0.4.0 release (PP-216), the project site (PP-217), handle-free
exports (PP-219) and layouts from workspace JSON (PP-220); before that **30 October 2026**, after the interface run
(PP-195 … PP-208, PP-206) and the October roadmap review: dynamic-view
step ids (PP-198), `routing Orthogonal` (PP-209), `workspace extends`
(PP-210), impact in the Studio (PP-193), the diff as a PR comment
(PP-194), a dependency security scan (PP-213), and the Source page
folded into Diagrams as an editor panel (PP-214).

---

## Current state

| | |
|---|---|
| PyPI | **0.9.5** — published 1 Jan 2027, tagged `v0.9.5` (PP-431): CALM views that leave out relationships (PP-430) and pipes in published tables (PP-426). 0.9.4 was the same day (PP-425: CALM starters in the New dialog and `c4 new`). 0.9.3 was 29 Dec 2026 (PP-421: the notation extension, records behind badges, and images and links in documentation). 0.9.2 was the same day (PP-395: the house notation, editor layouts and organised samples). 0.9.1 was 25 Dec 2026 (fixes from the code review). 0.9.0 was 22 Dec 2026 (the 0.9 plan, `0.9-plan.md`). 0.8.1 the same day (CALM editing in the Studio); 0.8.0 was 21 Dec 2026 (ELK by default, publish templates, themes, the interactive portal) |
| VS Code extension | **0.3.1**, packaged as `.vsix` only. Not on the Marketplace, and versioned independently of the Python package |
| `main` | Green. CI: Python gate, bundle + layout, VS Code extension packaging, the `render` dogfood, and (PP-334) pytest on Windows and Python 3.14, and on macOS after each merge only (PP-389) |
| Open PRs | **#204** (PP-171, VS Code embed mode): CI green when last run, but conflicting with `main` since September; needs a rebase or a decision |
| Next release | Nothing waiting for PyPI since 0.9.5. The browser library is on npm, 0.2.0, versioned on its own (PP-429). Next: 0.10, the first half of the 1.0 plan (`1.0-plan.md`) |
| Open `PP` tickets | The 1.0 plan (PP-434) and its PP-435, PP-436, PP-437; PP-335 (extension to the Marketplace: prep merged, needs the owner), the icon queue (PP-240, PP-241, PP-236, PP-235), PP-192 (drive the `.vsix` for a day — needs a human), PP-213 (picomatch, no fix published), PP-211 (parked) — see *Open now* |
| Site | **[geoffkoh.github.io/c4studio](https://geoffkoh.github.io/c4studio/)**, built by `website/build.py`, deployed by `pages.yml` on merge (PP-217). Five live examples, all with `architecture-portal` (PP-422): `example/` (this codebase), `example-bank/`, `example-shop/` and `example-shop-calm/` (what the tutorials build, `samples/online-shop/`), and `example-calm/` (the notation sample) |
| Frontend runtime | React **19**, TypeScript **7**, Vite **8**, marked **18**. `reactflow` stays on **11** — see below |

---

## Recent work

The last run only. Older entries are in the tickets and in git;
keeping them here turned this file into a changelog, which is not what
it is for — it is the thing you read *first*, so it has to stay short.

### A browser library (PP-427)

- **`packages/browser`** reads the DSL and CALM in TypeScript and draws them in
  a page. CI compares it with Python, so a change to the reader or the graph
  now has two halves. The notes are in `module-notes.md`.
- **On npm as `c4studio`** since 1 Jan 2027: 0.1.0, then 0.2.0 with View source
  (PP-432), both published by hand. Still to do, by the owner on npmjs.com: name
  `browser-publish.yml` as the trusted publisher, allowing `npm publish`, just
  before the next version (npm wants it used within two days). Then a
  `browser-v<version>` tag publishes, which is untested until then.
- **On the site** as *Diagrams in a web page*, with a live diagram (PP-433).
- **Not in the wheel.** Next, if
  wanted: a browser extension that draws the blocks on GitHub, then a
  Confluence macro (Forge). ELK is most of the download.

### Records, documents and tutorials (PP-418 … PP-422)

- **0.9.3** carries badges that open their record, and images and links in
  documentation.
- **Three tutorials** on the site: Structurizr, CALM and publishing. They
  build `samples/online-shop/`, and a test holds the two together.
- **`calm validate`** (CLI 1.75.0) passes on `samples/online-shop/` and
  `samples/notation/`.

### The notation extension (PP-399 … PP-416)

Sixteen additions to the house notation, listed in `notation-plan.md`.

- **`c4studio.highlight`** is decided once, in `graph/highlight.py`, and
  travels as `muted`. An impact or a perspective replaces it.
- **The key** has one row per caption now (PP-406), with every swatch that
  goes by it.
- **A view with no relationships is a grid** (PP-409), unless it has three
  boxes or fewer or names a layout itself.
- **`samples/notation/`** has the model in both languages and one theme
  (PP-415). The brief's `examples/notation-v0.5` never existed here.

### Samples, editor layouts and 0.9.2 (PP-390 … PP-395)

- **Samples** are one folder each, by purpose (PP-391). `samples/README.md`
  lists them with their sizes, and a test holds it true (PP-392).
- **`SplitPane`** has three layouts (PP-394). Its rules are in
  `module-notes.md`: the diagram is never remounted, and is transparent
  rather than hidden behind the editor's tab.

### A house notation (PP-362 … PP-388)

Plan and decisions: `notation-plan.md` (complete). One PR per ticket, #434
on. How the drawing code is laid out is in `module-notes.md`. What to know:

- **A new drawing setting** is an entry in `graph/notation.py`, drawn once
  in `diagram-core`, and shown in both notation samples: the pinned test
  reads the table and fails until it is.
- **Boundaries now take styles** (PP-364). `features/network-security/workspace.dsl` changed
  its look because its styles named tags that boundaries had ignored.
- **Text widths differ a little by platform**, so a test that compares
  heights runs on macOS only (PP-375).
- **In a Playwright test**, the title and the key are React Flow nodes too:
  use `.react-flow__node-element` for boxes.
- **The dot and the numbered disc** are 9 and 18 px across: the brief's
  4.5 and 9 px were read as radii, since a number does not fit in 9 px.
- **Left out:** opening a CALM timeline in the Studio. (A real `Diamond`
  came with PP-402.)

### The code review and 0.9.1 (PP-338 … PP-353)

A critical read of the whole repo; each finding was reproduced before it
got a ticket. One PR per ticket, #410 on. The changelog says what a user
sees; what to know when working on the code:

- **PP-343/344** ids are unique: `_claim_id` in `languages/structurizr/dsl/identifiers.py`, and
  `locations.claim` must follow the same rule.
- **PP-345** a route that changes the workspace or its layout file takes
  `@locked`, and `layout_sidecar.write_document` is the only layout writer.
- **PP-347** a payload is cached only if `state.epoch` has not moved since
  its computation began. `hosts.py` refuses other `Host`/`Origin` names on
  loopback; tests use `TestClient`'s own name, so `create_app` checks
  nothing unless given `hosts`.
- **PP-348** `Token.text` is a token's value with quotes and escapes
  resolved; do not `strip('"')`. A `_guard`ed statement that fails inside
  its own block is skipped whole.
- **PP-349** `test_json_round_trip.py` compares every sample's drawn boxes
  and lines after a JSON export. Not lifted labels: JSON keeps no global
  order of relationships.
- **PP-352** `webapp/server.py` (3,100 lines) is now `routes/` plus shared
  modules, and `graph/react_flow.py` is out of `webapp/`. Module detail moved
  from `CLAUDE.md` to `module-notes.md`. Since then PP-354
  put the tests in folders that mirror the source, and PP-355 split the
  parser into one module per part of the language. PP-358 and PP-359
  put each input language in its own package behind one interface
  (`languages/`; how to add one is in `module-notes.md`). PP-360
  grouped the lint and icon modules into `lint/` and `icons/`. PP-356 split `GraphPane.tsx` (2,560 lines)
  into one hook per concern in `frontend/src/graph/`; see `module-notes.md`.
- **PP-357** arrow keys on a focused box are kept from React Flow
  (`NudgeKeys.tsx`), which moved it by 5px or 20px on top of the nudge.
- **PP-361** moving a box while the diagram animates (320 ms after a
  re-layout, expansion or reload) lost the move and saved every box half
  way. Moving, or saving, now ends the animation first: `landTween` in
  `useNodeTween.ts`. Anything new that moves nodes must call it.
- Noticed and left as it was: React Flow logs a few `NaN` path errors while
  a view is loading.
- A view of `include *` alone exports no element list, so Structurizr itself
  shows it empty; c4studio reads its own `includes`. Known, not new.

### The 0.9 run (PP-329 … PP-337)

Plan and decisions: `0.9-plan.md`. One PR per ticket, #394 … #405.

- **PP-329** `!identifiers hierarchical` as upstream (`IdentifiersRegister`):
  aliases under their parent, lookup from the innermost scope out, the env
  prefix in deployment; `unknown-identifier` with "did you mean shop.api?".
  `locations.py` follows the same scopes.
- **PP-330** `!decisions` plus the `madr` / `log4brains` / `adrtools`
  importers (upstream class names accepted) and `exclude` blocks, in
  `languages/shared/docs.py`.
- **PP-331** styles apply in tag order (`Element`, type, then own tags), as
  `Styles.findElementStyle`; an instance takes its element's tags first.
  0 of 1571 sample nodes and edges changed.
- **PP-332** decision pages: the record's own title and `Date:` line
  dropped when they repeat the page's; `status_pill` colours by tone.
- **PP-272** `c4 render --perspective` puts the value as a pill after an
  edge's label (only labelled edges, as on the canvas).
- **PP-273** a boundary is at least `boundaryLabelWidth` wide, in dagre,
  the stored-position fit and ELK. ELK trap: in an INCLUDE_CHILDREN run
  going DOWN/UP, elkjs 0.12.2 applies a compound node's
  `nodeSize.minimum` with the axes swapped; `layoutElk.ts` swaps it back.
- **PP-253** line previews are an overlay (`linePreviews`), as box previews
  became in PP-254.
- **PP-336** (found writing `SECURITY.md`): theme and icon URLs were
  fetched with any scheme, `file://` included. Now http/https only; the
  tests fetch from a `serve` fixture (tmp_path on loopback).
- **PP-333** `docs/compatibility.md` (also on the site), `CHANGELOG.md`,
  `SECURITY.md`.
- **PP-334** the `platforms` job. Windows found two real bugs: text-mode
  subprocess calls decoded in cp1252 (garbled `c4 render`), and `file:`
  mapping URIs. `.gitattributes` keeps LF; `tests/test_encoding.py` guards
  explicit UTF-8 in the package; Windows tests run with `PYTHONUTF8=1`.
- **PP-335** prep only: icon, manifest metadata,
  `extension-publish.yml` (tag `vscode-v<version>`, `VSCE_PAT` secret).

### An interactive, themeable portal for `c4 publish` (PP-313 … PP-317)

Plan and decisions: `publish-portal-plan.md` (complete). One PR per
ticket, #377 … #381. Every published site is still self-contained:
classic `<script src>` (a module is refused on `file://`), `model.js`
instead of `fetch`, fonts vendored, theme CSS checked, and a test per
sample that every script, stylesheet and link resolves inside the folder.

- **PP-313** `svg.ts` marks every box, boundary, line and label
  (`data-c4-*`, attributes only); `model.js` from `sitedata.py`;
  `interactive: true` in a template; `$head`/`$scripts` in the frames.
- **PP-314** `packages/viewer`: dependency-free TypeScript built to a
  committed IIFE (`publish/assets/viewer.js`, CI's staleness check covers
  it): zoom and pan by `viewBox`, a drawer from `model.js`, hover, the
  capability lens, dynamic-view playback, search. No dragging, as asked.
- **PP-315** theme packs (`theme.yaml` + `theme.css` of `--c4-*` tokens):
  `corporate`, `slate`, `midnight`; `--theme`, `--list-themes`,
  `--copy-theme`; Inter vendored by `scripts/vendor_inter.py` (agreed).
- **PP-316** the `portal` layout (app bar, tabs, side card, breadcrumbs,
  page card, footer), the `dashboard` kind (each section reports through
  `Section.summary`), capability **highlight diagrams** (`highlight.py`),
  `optional: true` for the data sections, and the bundled
  `architecture-portal` template.
- **PP-317** `samples/structurizr/complete/meridian-bank/`, a fictional retail bank
  that fills every portal tab, and the site's second live example,
  `example-bank/`. The sample showed up three things, fixed there: a
  level-1 highlight past `MAX_BOXES` realisers is drawn as systems; an
  adr-tools status link reads as text; and an ADR's link to another ADR's
  `.md` was dead in every published site. The reader now rewrites it
  `#<id>` as upstream does, and `decisions` points that at the page.

A real bank is also called
Meridian Bank; the sample says it is fictional everywhere it is shown, but
a rename is cheap if anyone minds.

### Publish templates, and an Architecture View (PP-306 … PP-312)

Plan and decisions: `publish-templates-plan.md` (complete). One PR per
ticket, #368 … #375.

- **PP-306** `publish.py` became `publish/`: a site model, one module per
  section kind, layouts. `tests/test_publish/test_golden.py` holds the default
  site byte for byte; it never moved through the whole run.
- **PP-307** templates: `template.yaml` (YAML, via `yamlfile.py`; PyYAML
  declared, agreed), `page.html`, `site.css`, `--template`,
  `c4studio.publish.template`, `--list-templates`, `--copy-template`, the
  `tabs` layout.
- **PP-308** `records` (Markdown with a YAML header, or CSV) and
  `Section.prepare`, which reads the project folder before the output
  folder is touched; `Site.trace` puts other sections' pages on element
  pages.
- **PP-309** `capability-map`: `capabilities.yaml`, one to four levels by
  nesting, claims by `capability` property rolling up.
- **PP-310** `data-flow` and `data-lineage`: `data`, `data.owns`, a
  glossary, views built in memory over a derived workspace.
- **PP-312** found on the way: `svg.ts` sized the SVG from boxes only, so
  ELK routes outside them were clipped in every `c4 render`.
- **PP-311** the bundled `architecture-view` template, the
  `samples/structurizr/complete/insurance-claims/` sample, and the site's
  "Publishing a site" page.

Worth doing next: a `c4 lint` rule for a `capability` claim not in the map
(the plan's "later"); "Read by" lists can show two boxes called "API" with
nothing to tell them apart (the diagrams disambiguate, the lists do not);
data-flow boxes are drawn flat, without their system's boundary.

### ELK is the default layout engine (PP-305)

A view that does not choose an engine is laid out with ELK
(`DEFAULT_LAYOUT_ENGINE` in `graph/view_graph.py`); an unknown value falls
back to ELK too. dagre stays one property, or **Reset layout → With
dagre**, away. Every Structurizr sample also declares
`"c4studio.layout.engine" "elk"` in its workspace `properties`; the
vendored CALM samples cannot, and get ELK as the default.

- **Choosing the view's own engine from Reset layout saves nothing**; only
  a trial of the other engine is saved. `layout-engine.spec`'s routes
  test makes ELK a trial by giving the view dagre in its graph response.
- **ELK flushed out two spec races, not app bugs** — see the traps
  below. `e2e/helpers.ts` holds `openFile` and `fitView`; use them in new
  specs.
- **Switching views keeps the previous view's zoom** (React Flow's
  `fitView` prop fits only on mount). Unchanged here and true under dagre
  too, but ELK's larger layouts make it show: worth a ticket if it
  bothers anyone.

### FINOS CALM as a native format (PP-285 … PP-295)

The plan and its decisions are `calm-plan.md`; the projection's
deviations from `calm docify` are in `structurizr-parity.md`. One PR per
ticket, #347 … #357.

- **PP-285/286** `samples/structurizr` and `samples/calm`; `sources.py`
  decides formats by content.
- **PP-287** `calm/` reader, locator, structural checks; FINOS samples
  vendored; CLI 1.75.0 output recorded in `tests/fixtures/calm/recorded/`.
- **PP-288** the projection and created views, compared view by view with
  the recorded `docify`.
- **PP-289** a relationship may end at a group (`group:<path>`), drawn to
  the boundary; Structurizr export leaves it out.
- **PP-290** read-only in the Studio (server 403s, `modelEditable`, CALM
  badge and tree tag, plain-text JSON); a second Playwright server on 8097.
- **PP-291** `c4 export --format calm`. Deployment nodes export as
  `network`, so they read back as deployment nodes; exporting found and
  fixed relationships to a network host not being drawn.
- **PP-292** mapping files (`c4studio.calm.mappingFile`) and view families
  (`c4studio.calm.viewFamilies`). The plan put view switches in the
  mapping; FINOS's CLI rejects unknown mapping fields, so they are
  metadata.
- **PP-293** detailed-architecture drill-down from the card, with a back
  button.
- **PP-294** `c4 lint --calm-pattern` through the CALM CLI.
- **PP-295** the site's "FINOS CALM" page and the upgrade guide.

Left open on purpose: editing CALM in the Studio, and the VS Code
extension (D4). The CALM CLI is installed on this machine at
`~/.pixi/envs/nodejs/bin/calm` (not on `PATH`); tests that use it skip
without it, so put it on `PATH` to run them.

### 0.6.0 and a site for outsiders (PP-284)

Released to PyPI. The site gained a Structurizr tutorial (`tutorial.md`)
and "Linting and model rules" (`linting.md`, which now holds the lint rule
table and the schema guide); "Beyond Structurizr" is "Custom properties";
`MIGRATION.md` is an upgrade guide (its maintainers' "deliberate
divergences" section moved to `structurizr-parity.md`). Published pages
carry no ticket numbers, source paths or "sidecar" — `test_website`
enforces it, CLI help included.

### Model schemas: house rules as data (PP-279 … PP-283)

A workspace names a JSON file of rules with `c4studio.schema` (or `c4 lint
--schema`), and `c4 lint` checks the model against it.

- **PP-279** `lint.model.ModelIndex`: the whole model flattened for rules,
  deployment elements and instances included, written `tags` vs
  `all_tags`, a `derived` flag on relationships.
- **PP-280** `lint.schema.parse_schema`: `match` (kind, tags, properties,
  environment, `inside`; or a relationship's `from`/`to`), `require`
  (properties with `equals`/`enum`/`pattern`/`format`, tags, description,
  technology, `incoming`/`outgoing` with `min`), closed `namespaces`.
  Every mistake is a `SchemaError` naming its place.
- **PP-281** `check_schema` through `lint()`: codes `schema:<id>` and
  `schema:namespace-<prefix>`, each with `Diagnostic.element_id`. A rule
  with `"severity": "error"` fails `c4 lint` even under `--exit-zero`.
  `samples/structurizr/features/network-security/network-security.schema.json` is the reference and CI lints it.
- **PP-282** the Studio: `GET /api/checks` (token in `/api/status`,
  following the model generation and the schema/config mtimes), a
  **Model checks** sidebar section, and a ring plus badge on each failing
  element, export-hidden and drawn outside the box's clip-path.
- **PP-283** docs (`extensions.md`, the reference's section 10) and the
  JSON Schema `src/c4studio/lint/model-schema.json`, published at the site
  root for `"$schema"`. Its keys are held to the parser by probing.

### ELK's lines and labels (PP-278)

The routes ELK computes are now kept rather than thrown away: a fresh ELK
layout gives each line ELK's orthogonal route and its label ELK's place.

- **Stored** in the sidecar's existing `routing` section as mode `elk`,
  beside hand-made `orthogonal`; the corners go in `edges` and the label
  place in `labels`, as an offset from where `edgeGeometry` would centre
  it. So `c4 render` over a sidecar draws them with no new code, and a
  named layout captures them. An older c4studio drops the unknown mode
  and draws the corners as straight runs.
- **Kept until:** a box at either end moves or is resized (`useLayoutSaver`
  compares each save against the boxes the routes were
  drawn round), or a line style is chosen (the style is saved first, then
  the layout: both rewrite the whole sidecar). Dragging an ELK route
  makes it `orthogonal`, which is yours.
- **Reset layout → With ELK** now saves at once, so the view stays ELK's
  after a reload. A view that declares `elk` and has no saved layout
  still lays out afresh on each load, as before.
- **Boxes are given to ELK at their drawn size** (`nodeDrawnBox`, or the
  box's own size), not dagre's taller slot: ELK routes to the box it was
  given, and the slot's middle is below the middle of the box on screen
  (PP-257), which put a spike in every horizontal line. ELK layouts are
  a little more compact than under PP-277 as a result; dagre is
  unchanged.
- **Not routed:** a line ELK drew to a separately laid out boundary
  (`c4studio.autolayout` hint) in place of its end, self-loops, and lines
  between a box and its own boundary. They keep the automatic line.

### A second layout engine: ELK (PP-277)

After a side-by-side comparison on the network-security sample, ELK
(elkjs 0.12.2) joined dagre as an auto-layout engine. dagre stays the
default, so no existing diagram moved.

- **Choosing:** `c4studio.layout.engine` `dagre|elk` in a view's
  `properties`, or the workspace's for every view; `c4 render
  --layout-engine` for one render; the Studio's **Reset layout** menu
  (With dagre / With ELK) for a one-off try. `c4 lint` reports a bad value
  (`invalid-layout-engine`).
- **Shipping:** `elk.bundled.js` is copied beside the headless renderer by
  the build and committed. It is the only copy: the renderer loads it from
  disk and the server serves it to the SPA, which fetches it only for an
  ELK view. Wheel 0.96 → 1.47 MB; the SPA and renderer bundles did not
  grow. EPL-2.0, so the licence expression is now `MIT AND EPL-2.0`.
- **Layout:** one pass over the whole hierarchy with edge-label sizes, at
  half the rank separation between layers (labels take layers of their
  own). A boundary with a `c4studio.autolayout` hint gets its own run —
  ELK silently ignores a direction on a nested box otherwise.
- **Routes:** done in PP-278, above.

### Deployment views to upstream, and a network-security sample (PP-266 … PP-275)

A sample showing firewall rules and proxy routes exposed three
deployment-view gaps against upstream; each was fixed first, one PR at a
time, and the sample landed last.

- **Inclusion (PP-266):** `include *` keeps branches that hold only
  infrastructure nodes and other systems' instances, and leaves out the
  scoped system's own instance, as upstream's `DeploymentView` does. The
  rule for system instances had been inverted.
- **Expressions (PP-267):** deployment views now apply
  `include`/`exclude`. Container relationships copied onto instances are
  derived once, in `models/replication.py`, for both the parser
  (expression matching) and the graph (drawing); an excluded copy is
  recorded on `View.excluded_instance_pairs`. Copies carry no tags, as
  upstream's do, so they are excluded by instance pair, not by tag.
- **Instance styles (PP-268):** container and system instances take the
  `Container` / `Software System` styles of what they instantiate.
- **The sample (PP-269):** `samples/structurizr/features/network-security/workspace.dsl`, pinned in
  `tests/test_samples/`. Summary on the edge label, allow/deny, route and
  exposure as perspectives coloured with `Perspective:` styles, the full
  record as `fw.*` / `proxy.*` / `net.*` properties.
- **Toolchain (PP-270, PP-271):** Node actually comes from **pixi** on
  `PATH`; the docs now say so (see *Traps*). The `c4studio` conda env
  exists as a by-path fallback.
- **Dependencies (PP-274, PP-275):** every Dependabot PR is merged, taken
  over (#322 → #330) or closed as superseded (#219, #228, #272). The
  extension's `minimatch` override is raised to `^11.0.8` for three new
  advisories; both audits are at zero.

## Open now

- **The 1.0 plan** (`1.0-plan.md`, PP-434): 0.10 first, then outside use,
  then 1.0. PP-435, PP-436, PP-235 and the first half of PP-236
  (`branding` warns; 1.0 removes it) are done; PP-211, the visual diff, is next. The Studio's
  element tree does not list custom elements yet.
- **The 0.9 plan** (`0.9-plan.md`): released as 0.9.0 (PP-337). Only
  PP-335, the extension, is open: it needs the owner's publisher account. After it, the owner reviews and makes the
  first cut for 1.0, and goes through the folder structure for redundant
  files. Archetypes were left out on purpose.
- **Editing CALM in the Studio** (PP-321, `docs/calm-editing-plan.md`,
  decisions agreed as recommended). Ticket 1, **PP-322, done**: CALM source
  is editable, locked by `c4studio.calm.readOnly: true`; `styleEditable`
  (DSL only) gates the card's recolouring. PP-323 done:
  completion, F12, F2 rename, snippets (`calmEdit.ts`). PP-324 done: the card
  recolours through the theme file (`languages/calm/theme_edit.py`). PP-325 done: the
  assistant proposes CALM edits, checked first (`check_proposed`). PP-326 done:
  the docs pass. **The plan is complete**; the MIGRATION entry is under
  "Unreleased", waiting for the next release. Left out on purpose:
  recolouring one CALM element alone, and jumping from a node in the JSON
  to the boxes that draw it.
- **Studio vs `c4 render`, compared on the PP-255 samples**
  (`shapes_gallery`, `line_styles`, `icons_and_groups`,
  `deployment_flow`). Positions match exactly; icons, the logo, tints,
  groups, line colours, dashes and thickness match. The user chose to
  fix every difference below, in order, with the Studio as the
  reference:
  - ~~**Box height.**~~ Done in PP-257: `c4 render` draws the Studio's
    box (`nodeDrawnBox`), not the reserved slot.
  - ~~**Shapes only the Studio draws.**~~ Done in PP-258: each shape is
    drawn from its `index.css` rule, cylinder and hexagon included.
  - ~~**`Diamond`.**~~ Done in PP-259 as a rounded box in both, and since
    PP-402 as a diamond, with its text under it when it does not fit.
  - ~~**A deployment node's technology.**~~ Done in PP-260: one
    `boundaryMeta` helper labels boundaries in both.
  - ~~**`routing Orthogonal`.**~~ Fixed by PP-257: the same router took
    another route because the render's taller boxes moved the end
    points. PP-261 checks every line on six views against `renderSvg`.
  - ~~**An `opacity` relationship style.**~~ Done in PP-262: it fades
    the line only; a label fades only on a dimmed edge, to 0.15.
  - ~~**Edge labels under boxes.**~~ Done in PP-263: the render paints
    labels last, above the boxes, as React Flow's label layer does.
  - ~~**The legend larger than the Studio's.**~~ Done in PP-264: the
    render had fixed 220px columns and 22px rows (904x156 against the
    Studio's 479x136 on the shapes gallery). `legendLayout` now works the
    grid out as `.legend`'s CSS does, and an undragged legend sits at
    `chromePlacement`, as on the canvas. `render-fidelity.spec.ts`
    checks size and place on six views.
- **The icon queue, in order:** PP-240 (curated Simple Icons, which
  belongs in `icons.bundled.PACKS` beside Tabler), PP-241 (`c4 icons import` for a
  downloaded cloud pack), PP-236 (remove `branding`, warning towards
  `Workspace:Icon` and the logo picker).
  PP-238, the logo picker, landed to the reviewed design: the card's
  Workspace row and a click on the title's logo open it; `GET
  /api/logos` ranks the workspace's images (gitignored and build folders
  left out, via `git check-ignore`); `POST /api/logos/copy` copies a
  picked file into `brand/` after a dry run the confirmation names, and
  finds an identical file by hash first. The logo itself is written by
  the existing `POST /api/style` with `tag: "Workspace:Icon"`.
  PP-239 ships Tabler 3.50.0's outline set (4,825 icons, `brand-*` left
  out) as `src/c4studio/icons/packs/tabler/icons.json`, about 310 KB in
  the wheel; the picker lists it as the `tabler` pack and `POST
  /api/icons/bundled/copy` copies a used one into `icons/tabler/` with
  the LICENSE. An SVG painting only in `currentColor` is now tinted
  without `c4studio.iconTint` (`false` still opts out). To bump Tabler,
  rerun `scripts/vendor_tabler.py` against the new tarball.
  PP-244 turned the picker into a browser, to the ux-reviewer's plan:
  the card widens to `clamp(320px, 50cqw, 560px)` while picking, a
  section/category list shows from 480 px of panel width, the grid is
  windowed by hand, search lives in `frontend/src/iconSearch.ts`.
  A code and UI review of it (25 Nov) landed as PP-245 … PP-252, each
  with a test that failed first: a new search drops the old focus
  (PP-245); the preview's tint comes from the server's own currentColor
  check, not the folder name (PP-246, `GET /api/icons` `tint`); synonym
  matches rank below the word typed and a search folds variants behind
  a "+N variants" tile, suffixes read from the pack (PP-247); wider
  sections, pack under shared names, one back control (PP-248); the box
  is panned clear of the widened card and back (PP-249,
  `keepInView.ts`); "Path or URL…" in every state (PP-250); cleanups
  (PP-251). PP-252 fixed two races that left the wrong logo on the
  title — it was the logo picker's intermittent e2e failure. PP-254
  and PP-253 gave box and line previews the same fix.
  Left for a human to judge: the Suggested list, and whether the
  browser should follow a new selection (today it closes, as before).
  Single-line labels were tried and dropped: the ellipsis cut the
  suffix that tells variants apart. `export-edge-handles` and the `line-style` "saved style outranks" test,
  which failed in every full Playwright run for weeks, pass since PP-254:
  the expand tween hid nodes on alternate frames, so whatever ran during
  one waited or missed. The full run went from 3.9 to 1.5 minutes.
- **PP-220 leftovers (parked 18 Nov):** sizes from a remote theme are
  not applied, and `c4 render` cannot pick a named layout.
- **PP-213, waiting on picomatch:** the `@azure/msal-node` advisory
  this was held open for cleared with PP-226. A new one has landed
  since: GHSA-fc5q-39xc-vjpf, a high ReDoS in `picomatch`, reported
  against **every** version, so there is nothing to upgrade to yet. It
  reaches the root install through `vite` → `tinyglobby`/`fdir` (5
  findings) and `editors/vscode` (4). Build tooling only; nothing
  ships it. `npm audit fix --force` offers to *downgrade* `vite` to
  6.2.7, which is not a fix. Bump once picomatch publishes one.
- **PP-211 (parked):** the diagram diff's visual overlay, split from
  PP-194. Worth it once a team reviews diagrams in PRs.

---

## Still needs a human

None of these can be closed by an agent, and all are easy to let slide
into "done" if nobody writes them down.

1. **The VS Code extension has never been installed and driven from a real
   VS Code.** PP-156 added Playwright over a copy of the webview shell —
   the iframe, the CSP, and panel width are covered. PP-163 made packaging
   an enforced CI step. Neither is the same as running it: the `vscode`
   host, dragging the panel, and the extension spawning the server are all
   unverified. Install the `.vsix` and use it.
2. **The merged Diagrams page (PP-214) wants a human eye.** The source
   editor is now a panel beside the diagram. The `ux-reviewer` left three
   questions only use can answer — two still open: whether the details card stacked over a
   ~480px diagram at 1280px reads as an inspector or as clutter, and how a
   ~330px editor feels at 1280 with the sidebar open. (The third, whether
   the right-edge rail would be found, was answered by use: it was not, and
   PP-215 added a Source button to the top bar.)
3. **Private vulnerability reporting is off** on the repository, and
   `SECURITY.md` sends reporters there: Settings → Code security → Private
   vulnerability reporting. `SECURITY.md` also promises an acknowledgement
   within a week; change it if that is not a promise to make.
4. **Publish the extension (PP-335):** create the `geoffkoh` Marketplace
   publisher and a PAT with Marketplace (Manage) scope as the `VSCE_PAT`
   secret, after a day in a real VS Code (item 1, PP-192). Decide whether
   to add `ovsx` for Open VSX.
5. **Tell Google the site exists.** Add `geoffkoh.github.io/c4studio` to
   Google Search Console (ownership is verified by a file or meta tag, so
   only the owner can do it) and submit `sitemap.xml`. Without it, the
   site waits for a crawler to find a link to it.

---

## Traps worth not rediscovering

- **Stubbing the renderer in publish tests means patching every module
  that imported `render_view`**, including ones imported lazily
  (`sections/data_flow.py`). `conftest.stubbed_render` imports the whole
  `c4studio.publish` package first; a test that patches one module by
  hand only sees that one.
- **A site's DSL examples must be whole workspaces**: `test_docs_examples`
  parses every `dsl` block on every site page.

Each of these cost time. The first few are from 13 September, the next
from the perspectives run, and the e2e ones near the end from the October
interface run; fuller context is in the tickets they name.

- **`conda run -n <env> npm` does not run the env's Node.** pixi's
  `~/.pixi/bin` is ahead of the env on `PATH`, so it resolves pixi's
  `node`. Only a call by path (`C4STUDIO_NODE=…/envs/c4studio/bin/node`)
  uses the env's. A cloned conda env can also come out with a different
  `libsqlite3.dylib` symlink (two packages ship it) and a `node` that
  crashes by path; `conda install --force-reinstall libsqlite=3.52.0`
  fixed it (PP-271).
- **A view clicked straight after its file races the file's load.** The
  test server keeps the previous spec's workspace, so the page can open
  already listing this file's views; a view clicked before the reload
  answers is replaced by the default view when it lands. Under dagre it
  rarely lost; ELK's first use parses a 1.5 MB script on the main thread
  and it lost about one run in fourteen (PP-305). Open files with
  `openFile` from `e2e/helpers.ts`, which waits for the file button to be
  enabled again.
- **Under ELK a box a spec clicks can sit under the minimap** or off
  screen, because a view switch keeps the old zoom. Playwright retries
  the click into the minimap, which pans the canvas, until the test times
  out. Call `fitView` from `e2e/helpers.ts` first (PP-305).
- **A busy machine fails timing specs.** With the load average above 10,
  a full Playwright run took 32 minutes and `icon-picker` PP-249 and
  `view-switch` timed out; both passed alone. Re-run failures on their own
  before suspecting a change (PP-293).
- **`git checkout main` refuses while the user's
  `start-here/ecommerce-platform/workspace.dsl` edit is in the tree.** Branch from the merged
  `main` with `git fetch && git reset --keep origin/main && git checkout
  -b <branch>` instead, and leave that file out of every commit.
- **A `c4studio.*` key named like a module is not checked by
  `test_website`.** The key scan skips names such as `c4studio.calm.views`
  because they are module paths; PP-292 renamed its keys so the test holds
  them.
- **Local layout sidecars fail the e2e suite.** `npm run test:visual`
  serves `samples/`, and gitignored `*.layout.json` there (saved
  positions, expansions, collapsed groups) fail about a dozen interaction
  specs that pass on CI. Move them aside first, and put them back after
  (PP-274).
- **A Playwright bump needs its browser** (`npx playwright install
  chromium`), and installing one build can remove the other, so a
  comparison run on `main` then fails to launch. Read the error before
  reading the count (PP-274).
- **Dependabot security updates fail on an overridden transitive
  dependency.** The "Dependabot Updates" runs for `minimatch` in
  `/editors/vscode` failed because `overrides` pins it; the fix is to
  raise the override by hand, after which the alerts close themselves
  (PP-275).
- **A check that cannot fail looks exactly like a check that passed.**
  Three happened in one day: a mutation test whose mutation did not compile
  (so the bundle never rebuilt and the *old* one was tested); a
  cross-branch comparison script with the wrong function name and its
  errors going to `/dev/null`, which diffed two empty files and reported
  "identical"; and `uv build` using the locally-installed uv's bundled
  backend, so a PR widening the `uv_build` bound never exercised the new
  range. Make a check go red on purpose before trusting it green.
- **`astral-sh/setup-uv` has no rolling major tag.** It dropped them in v8,
  so `@v10` does not resolve — pin exactly (`v10.1.0`). The other four
  actions still publish `refs/tags/v7`. Verified, not assumed.
- **UP042 is a behaviour change wearing a modernisation costume.**
  Rewriting `(str, Enum)` as `StrEnum` changes `str()` and f-string output
  from `ViewType.SYSTEM_CONTEXT` to the bare value — which is what
  `c4 list-views` prints. JSON is identical either way, which is what would
  let it through review. Ignored in `pyproject.toml`, with the reasoning.
- **Check `../structurizr` before believing a ticket.** Two of the four
  parser tickets described the wrong bug, and one grep settled both.
- **"It builds" is not evidence for a framework bump.** React 19 compiled
  and type-checked cleanly against a React Flow version whose maintainers
  say does not support it. What settled it was driving the canvas and
  watching the console. Equally: when a probe turns up errors, run the same
  probe on the version you are moving *from* before blaming the bump —
  three 409s here were pre-existing.
- **CodeMirror only renders its viewport, and that bites three ways.** A
  token 100 lines down fails with `Received: 0`, indistinguishable from
  the bug being tested for; the editor keeps a scroll position across a
  file switch, so a search that only scrolls *down* never finds a line
  above it; and `scrollTop = 0` does not hold, because CodeMirror restores
  its own scroll a frame later. `e2e/highlight.spec.ts` went red three
  separate times on these. It now presses the editor's `Mod-Home` binding
  and **re-scrolls inside the polling loop**, so a count of zero means
  "not painted" rather than "not on screen" (PP-177).
- **The tokenizer drops `-` and `/`.** `!docs api-docs/sub` reaches the
  parser as three bare identifiers with nothing to say what separated
  them, so a path can never be rebuilt from tokens — read it from the raw
  line. A token-level first attempt silently looked for a directory
  called `api` (PP-185).
- **A skipped construct must not consume its enclosing scope**, and the
  parser broke its own rule: a bare `advance()` on an unknown *block* left
  its closing brace to end the enclosing view, dropping everything after
  it. Reach for `_skip_unknown`, which is brace-balanced (PP-186).
- **Deleting a merged branch closes the PR stacked on it.** GitHub does
  not retarget; it closes, and a closed PR cannot be reopened while its
  base branch is gone. Push the base branch back to reopen, repoint at
  `main`, *then* delete. Retarget the next PR in a stack **before**
  merging the one below it.
- **e2e tests write to the developer's `samples/`.** The Playwright
  server serves `samples/`, so any test that drags, expands or saves
  rewrites a real sidecar. Answer layout, expansion and named-layout
  writes with `page.route` (see `rerouting.spec.ts` and
  `named-layouts.spec.ts`), and check `shasum samples/*.layout.json`
  before and after a run. A full-suite run used to rewrite
  `features/full-dsl-tour/workspace.layout.json` with identical content. No single spec
  does it, and it is harmless, but it makes `git status` lie about who
  touched it. The reverse also bites: those sidecars are gitignored, so
  CI has none. A test that passes locally because a view has saved
  positions fails in CI, where the view auto-lays out (PP-197's load
  test did exactly that). To reproduce CI, move the sidecar aside for
  the run.
- **Wait for the view, not for *a* legend.** The default landscape view
  also has a legend, so an opener that waits for any legend races the
  view switch. Wait for the view's own title node:
  `.react-flow__node` with `hasText: /^Delivery Platform – Containers$/`.
- **Hover emphasis remounts the hovered edge.** It raises the edge into
  another layer, and React Flow remounts it. A drag whose window
  listeners were removed on unmount died after a few pixels. Listeners
  that must outlive a hover must not be torn down by the edge's unmount
  (PP-196).
- **The edge label layer sits above the edges**, so a label over a drag
  handle makes it ungrabbable. `handlePoint` moves the handle clear of
  the measured label. Tests pick a handle that `elementFromPoint`
  confirms is on top.
- **`highlight.spec.ts` "perspective vocabulary" fails locally**, on
  `main` too, and passes in CI. It is not caused by your change.
  Investigating it is still open.
- **`export-edge-handles.spec.ts` "a bend point's handle" is flaky**,
  on `main` too: 5 of 20 repeats failed locally on 18 Nov, with the
  export holding no waypoint (`Received: 0`) although the canvas had
  one. Not yet investigated. Its sibling "a Step line's end and run
  handles" fails the same way now and then.
- **`line-style.spec.ts` "a view's saved style outranks this browser's
  default" is flaky**, on a clean `main` too: 2 of 3 repeats failed
  locally on 19 Nov (`Expected: > 0, Received: 0`).
- **A style rule in a fragment included *inside* `styles { }` is invisible
  to the card.** `style_locations` and `style_edit._rules` only look inside a
  `styles` block in the same file, so a fragment holding bare
  `element "X" { … }` rules is never found: the jump-to-style link misses it,
  and an edit adds a new rule in the root file (which then wins) instead of
  editing the fragment. A fragment with its own `styles { }` works. Found
  writing PP-233's tests; not yet ticketed.
- **`style-sources.spec.ts` "a style chip opens the editor…" failed once**
  in a full local run on 20 Nov and passed 16 of 16 repeats on its own.
- **`route-steps.spec.ts` "right-click offers Add step here" is flaky in
  CI**: it failed once on PR #290 ("no uncovered horizontal handle") and
  passed on re-run and locally. Like `merged-notes` before PP-229's fix,
  it samples for an uncovered point; pick the target by a stable handle
  instead of geometry if it recurs.
- **Your own sample sidecars break Studio tests.** The suite runs over
  `samples/`, so a group you collapsed in `features/full-dsl-tour/workspace.layout.json`
  hides boxes the tests click, and about 15 specs time out. Move the
  sidecar aside for the run and put it back (check `shasum` before and
  after) rather than reading those failures as a regression.
- **The `jira` skill is workspace-level**, so `/jira` fails from inside
  this repo. Call `jira_helper.py` directly — CLAUDE.md has the commands.
- **Stock runners' Python is older than 3.13.** A bare `pipx install
  c4studio` in a workflow fails resolution. The README's CI snippets did
  exactly that until PP-217; set up Python first, as the action does.
- **A new `c4studio.*` key, CLI option or action input fails
  `tests/test_website.py`** until the site documents it. That is the
  design, not a flaky test: add it to the matching page in
  `website/content/`.
