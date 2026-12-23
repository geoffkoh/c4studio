# CLAUDE.md: c4studio

> **Scope:** This file governs the c4studio repository and supersedes any
> workspace-level guidance describing other projects for all work under
> `c4studio/`. It is self-contained: every rule that applies here is stated
> here.

## Project Overview

c4studio is an **architecture-as-code** toolkit: it reads two languages,
[Structurizr](https://structurizr.com/) DSL / workspace JSON and
[FINOS CALM](https://calm.finos.org/), into one typed domain model, draws
them as C4 diagrams (Studio, SVG, Mermaid, a published site), and checks,
diffs and exports them. Docs and the site lead with that, and treat the two
languages as peers (the site has a sidebar section for each). It ships a local-first **Studio** — a FastAPI backend
serving a React SPA that renders views as interactive React Flow graphs *and*
edits the DSL that produces them (CodeMirror 6, autocomplete, live diagnostics,
save-to-disk with conflict detection). A VS Code extension in `editors/vscode/`
embeds it as a diagram preview, published to the VS Code Marketplace on its own by `.github/workflows/extension-publish.yml` on a `vscode-v<version>` tag (PP-335; needs the `VSCE_PAT` secret).

Published on PyPI as **`c4studio`**; the import package is `c4studio` and
the CLI is `c4`. It was `pystructurizr-studio` / `pystructurizr` through 0.1.0
— see `docs/MIGRATION.md`.

**Local-first by design.** No multi-user server, no auth, no workspace locking or
branches. Sharing happens through git and generated artifacts. Do not propose
features that assume a hosted multi-user deployment.

## Tech Stack & Architecture

- **Language:** Python 3.13+, `uv` for dependency and env management.
- **Pattern:** Domain-driven design, test-driven development.
- **Frontend:** an npm **workspace** at the repo root. `packages/diagram-core`
  holds the renderer-agnostic diagram layer (layout, React Flow node/edge
  components, image export); `frontend/` is the Vite + React SPA that consumes
  it. React Flow for the canvas, and ELK (elkjs) or dagre for auto-layout,
  chosen per view by `c4studio.layout.engine` (PP-277), ELK when nothing
  chooses (PP-305); CodeMirror 6 for the DSL editor,
  which is a `frontend/` dependency **only** — `diagram-core` is bundled into
  the headless Node renderer and must never need a DOM. `npm run build` writes to
  `src/c4studio/webapp/static/` — a **committed** bundle, so the wheel
  ships a working UI and end users never need Node.

### Module map

| Path | Responsibility |
| --- | --- |
| `src/c4studio/models/` | The domain model: `workspace`, `elements`, `views`, `deployment`, `documentation`, `enums`. |
| `src/c4studio/parser/` | `dsl.py` (DSL parser), `json_parser.py`, `expressions.py` (include/exclude engine), `implied.py`, `docs.py` (`!docs`/`!adrs`; as upstream's adr-tools importer, another record's file name in a record becomes `#<id>`, which the published `decisions` section points at that record's page), `locations.py` (source spans for go-to-definition). |
| `src/c4studio/graph/` | `view_graph.py` — workspace + view → `{nodes, edges}` with C4 visibility, boundary nesting and endpoint lifting applied. The shared contract every renderer consumes; depends only on `models/`, `themes.py` and `icons.py` (standard library only, for reading an embedded icon). A relationship end may be a **group** (`group:<path>`, `models.group_endpoint`; PP-289, from CALM ecosystems): `_edges` draws it to that group's boundary node (each carries `data.groupPath`) or the nearest enclosing drawn group, and skips a member pointing at its own group. `BoundaryNode` has invisible handles for this, which React Flow needs to draw any edge (`e2e/group-endpoints.spec.ts`); `impact` expands a group end to its members, and Structurizr JSON export leaves such relationships out with a warning (`json_export.unsupported_relationships`). |
| `src/c4studio/generators/` | `mermaid.py` (Mermaid C4 syntax) and `flowchart.py` (Mermaid `flowchart`/`subgraph`, covers every view type) — both render from `graph/`, sharing `mermaid_common.py`; `json_export.py` (Structurizr JSON round-trip); `calm_export.py` (`c4 export --format calm`, PP-291: the inverse of `calm/project.py`, deployment nodes as `network` so they read back as deployment nodes; what CALM cannot hold is a `calm-export:*` warning; `test_calm_export.py` round-trips five samples and runs `calm validate` on them when the CLI is on `PATH`). |
| `src/c4studio/sources.py` | What a file is, decided by content (PP-286): `detect_format` (DSL by suffix; a `.json` is Structurizr when it has `model`/`views`, bare or under `workspace`, and CALM when it has `nodes`/`relationships`), `classify` for the Studio's file list (`workspace`, `fragment`, or `data` for other JSON, which is editable but not loadable), and `load_workspace`/`load_source`, the one loader the CLI and the server share. Layout files are never sources. |
| `src/c4studio/calm/` | FINOS CALM (PP-287 on; plan in `docs/calm-plan.md`). `document.py` (typed nodes, relationships under `relationship-type`, flows; releases 1.0–1.4 from `$schema`), `locator.py` (JSON pointer → line and column by a hand-written scanner; pointers may name array items by `unique-id`, as the CALM CLI does; property-tested and checked against the CLI's own positions), `reader.py` (structural checks, coded `calm:<check>`, each naming its place; fails soft: what cannot be drawn is reported and left out). `mapping.py` (FINOS's default C4 mapping, and mapping files in FINOS's format with FINOS's checks and `extends` merge, named by the architecture's `c4studio.calm.mappingFile` metadata (PP-292); never fetched; the chain is in `watched_files` and `c4 diff` extracts it when it lies outside the folder), `project.py` (CALM → `Workspace` by FINOS's projection rules: demote nesting, implicit system `calm:architecture`, ecosystems as groups, `deployed-in` as one environment with `network` hosts as deployment nodes or infrastructure nodes, controls as `CALM:control:<id>` tags, perspectives and `calm.control.*` properties; every deviation is a `calm:*` warning and listed in `structurizr-parity.md`), `__init__.py` also reads `c4studio.calm.theme` (PP-303): Structurizr theme files, loaded by `themes.load_theme_file` (the one loader the DSL's `theme <file>` uses too) into `theme_file_styles`, files only, a failure a `calm:theme` warning, each file in `calm_watched_files` so the Studio reloads and `c4 diff` extracts it. `records.py` reads documentation and decisions with the `!docs`/`!adrs` readers (`parser/docs.py`): folders named by `c4studio.calm.docs` and `c4studio.calm.adrs` (`c4studio.calm.adrsFormat` for MADR and log4brains), and CALM's `adrs` list, where a Markdown path is read and a web address becomes a decision that only links to it, never fetched; problems are `calm:docs` / `calm:adrs` warnings, and the files are in `calm_watched_files`. `views.py` (the created views, switched by `c4studio.calm.viewFamilies`; keys limited to `[A-Za-z0-9_-]` because a key names a file and a URL), `locations.py` (element lines for lint and go-to-definition). `validate.py` (PP-294): `c4 lint --calm-pattern` runs the FINOS CLI's `calm validate -p … -a … -f json` (found on `PATH` or by `C4STUDIO_CALM`, checked by `--version`, 60 s timeout, from the architecture's folder with `-u url-to-local-file-mapping.json` when present) and maps its report to `calm:<code>` diagnostics; a non-zero exit with a report is a result. Never run by the Studio. Tests replay `tests/fixtures/calm/recorded/validate-pattern/` through a fake `calm` script. `tests/test_calm/test_project.py` compares every view with the recorded `calm docify` output. Depends on `diagnostics` only, never on `webapp`. The Studio **edits** a CALM file as text (PP-322, plan in `docs/calm-editing-plan.md`): the buffer is saved byte for byte, never re-serialised. A file whose metadata says `c4studio.calm.readOnly: true` (`calm_locked`) is locked: `modelEditable: false` from `/api/load` and `/api/status`, `editable: false` from `/api/source`, and `PUT /api/source` refuses it with 403 even when the new text drops the key. The card recolours CALM through its **theme file** (PP-324, `calm/theme_edit.py`: surgical JSON edits by the locator, never re-serialised): `/api/style` picks the last named theme with a rule for the tag, else the last named, else creates `<stem>.theme.json` and adds `c4studio.calm.theme` to the architecture, returning the theme first so it exists when the architecture's save reloads. `/api/source` lists a CALM workspace's watched JSON files (themes, mapping) with fingerprints and the theme rules as `styles`. `elementStyleEditable` (DSL only) hides "Only this": CALM has no tags to give one element. A node's `detailed-architecture` (the `calm.detailed-architecture` property) opens from the details card when it is a relative file, resolved beside the architecture in the browser (`fileTree.resolveBeside`) and loaded through `/api/load`'s usual path guard, with a back button in the top bar (PP-293); a URL is only a link, never fetched. `e2e/calm-editing.spec.ts` and `e2e/calm-drilldown.spec.ts` run against a second test server serving `samples/calm/`. The FINOS samples are vendored, unmodified, in `samples/calm/finos/` with their licence; the CALM CLI's output for them is recorded in `tests/fixtures/calm/recorded/`, so CI never needs the CLI. |
| `src/c4studio/webapp/` | `server.py` (FastAPI), `loader.py` (a shim over `sources.py`, kept for existing imports), `graph.py` / `model_graph.py` (React Flow reshape and full-model graph, both over `graph/view_graph`), `static/` (built SPA). `GET /api/checks` (PP-282) is `c4 lint` plus the workspace's schema, cached by a token (`/api/status` `checks`) that follows the model generation and the schema and lint config files' mtimes; the SPA lists the findings in the sidebar and marks each element (`diagram-core`'s `FindingsMark`, export-hidden). |
| `src/c4studio/cli/main.py` | click CLI: `generate`, `render`, `export`, `check`, `lint`, `list-views`, `list-perspectives`, `webapp`, `new`, `config` (`path`, `init`, `show`). |
| `src/c4studio/config.py` | The Studio's configuration file (PP-302): TOML (`tomllib`, standard library), one `[webapp]` table — `path`, `assistant`, `dynamic_perspectives`, `viewer`, `host`, `port`, `browser`. Found by `--config`, `C4STUDIO_CONFIG`, then `$XDG_CONFIG_HOME/c4studio/config.toml`; **never** from the workspace folder or the current directory, because two settings reach the network and a cloned repo must not switch them on. A flag typed on the command line wins (`ctx.get_parameter_source`), so every switch has an opposite. Unknown keys, wrong types and anything credential-shaped are a `ConfigError` naming the key. A new `webapp` option belongs in `WebappConfig`, `_TYPES` and `TEMPLATE`. |
| `src/c4studio/diff.py` | Model diff between two git revisions, and the `git archive` extraction that makes `!include` fragments resolve at the older revision. Identity comes from the DSL alias, so an unaliased rename reads as delete+add and is flagged, never guessed. |
| `src/c4studio/publish/` | The static site: one page per view (linkable, unlike a switcher), docs and ADRs beside them, self-contained by construction. Built from sections (PP-306; templates to follow, plan in `docs/publish-templates-plan.md`): `site.py` the site model and the facts sections share (element pages, zoom targets, which views draw what), `sections/` one module per kind (`overview`, `catalogue`, `views`, `docs`, `decisions`), `layouts.py` the frames (`sidebar`, `tabs`, and `portal`, PP-316: app bar, tabs, side card, breadcrumbs, page card, footer, built on theme tokens with `:where(:root)` defaults) and stylesheets, filled by `string.Template`; `$breadcrumbs` and `$footer` are filled for every layout but only the portal frame places them, which keeps the other two byte-identical. **Templates** (PP-307): `template.py` loads and checks a template folder (`template.yaml` with `name`, `layout`, `sections` of a `title` and a built-in `kind`, a `views` section's `select` by `type`/`key` pattern; optional `page.html` frame and `site.css`); bundled ones in `publish/templates/<name>/`: `default` (the old site), `architecture-view` (PP-311: ten tabs, every project file `optional`, filled by `samples/structurizr/architecture_view/`) and `architecture-portal` (PP-316: the portal layout, interactive, `corporate`, a `dashboard` front page; shown off by `samples/structurizr/meridian_bank/`, PP-317). `dashboard` (`sections/dashboard.py`) knows no other kind: each section reports through `Section.summary` (`Summary`, `Tally`, `Meter`, `status_tone`), collected into `Site.summaries` after planning; a template has one front page (`overview` or `dashboard`). With `optional: true`, `data-flow` and `data-lineage` are left out when the model names no data. A site with no `overview` gets an `index.html` that points at its first page. Declarative on purpose: no template runs code. `yamlfile.py` is the one YAML reader (`safe_load`, `TemplateError` naming file and place, text that YAML read as a bool or number refused). A section with a `source` (PP-308: `records`, read by `records.py` from Markdown with a YAML header or a CSV) reads the project folder in `Section.prepare`, which runs for every section **before** the output folder is cleaned or created, so a bad file leaves the old site alone; a missing source is an error unless `optional: true`. Warnings (a record naming no element) go to `publish(warn=…)`, which the CLI prints to stderr. `Site.trace` is how another section's page (a record, a capability) reaches its elements' pages, headed by the section's title. `capability-map` (PP-309): `capabilities.py` reads `capabilities.yaml` (nesting, 1–4 levels, optional ids, names refused when a claim could not tell them apart) and `sections/capability_map.py` draws it as HTML boxes, and on each capability page a **highlight diagram** (PP-316, `highlight.py`: the realisers in full and one step of context, lifted as C4 would draw it beside them, faded by a `c4studio:publish:context` style on the derived copy; past `MAX_BOXES` realisers each is drawn as its software system; only the claiming elements' own relationships are drawn, and no groups; drawn without the SVG legend; the container's `data-c4-capability` makes the viewer open with the lens on it); a kind's own CSS lives beside it and `layouts.builtin_stylesheet(layout, kinds)` adds it only when the template uses that kind, which keeps the default site byte-identical. `data-flow` and `data-lineage` (PP-310): `dataflow.py` reads `data` / `data.owns` and the glossary, and draws through **views built in memory over a derived workspace** (`derived_view`: a deep copy of the model whose relationships are exactly the lines to draw, labelled as they should read; keys start `c4studio:publish:`, which no declared view can have; drawn with `layout_source=None`). The real workspace is never changed (`test_the_real_workspace_is_left_alone`). Lineage tracing treats anything inside a system of record as it. Only published views are zoomed into, and without a `catalogue` section nothing links to an element page. Every section plans its navigation pages before any page is written. `tests/test_publish_golden.py` holds the site byte for byte against `tests/fixtures/publish/golden/` with the renderer stubbed; re-record with `C4STUDIO_UPDATE_GOLDEN=1` only for an intended change, and read the diff. A page per element under `elements/` (PP-304; instances get none and stand for their element), and every diagram box a link: `render_view(links=…)` puts an `href` on the node, which `svg.ts` wraps in an SVG `<a>` (a boundary, only its label). Uses / used by are lifted through containment, as views lift edges. Script only when a template says `interactive: true` (PP-313; plan in `docs/publish-portal-plan.md`): every page then ends with `viewer_scripts` (classic `<script src>`, never a module, which `file://` refuses) loading `model.js` (`sitedata.py`: elements, relationships, views, pages, and what each section's `Section.data` adds, written with `ensure_ascii` and `<` escaped) and `assets/viewer.js`, copied from `publish/assets/`. The frames' `$head` and `$scripts` sit where an empty value leaves a page byte-identical. **Themes** (PP-315): `theme.py` loads a theme folder (`theme.yaml`: `name`, `description`, `mode`, `fonts`; `theme.css`: `--c4-*` design tokens and rules; any files it refers to), chosen by `--theme`, then `c4studio.publish.theme`, then the template's `theme`, else none. `check_css` refuses `@import` and any address outside the folder after undoing CSS escapes. Written to `assets/theme/theme.css` as `layouts.THEME_BRIDGE` (tokens onto the built-in layouts) then the theme, linked last in `$head` after the fonts' `fonts.css`; bundled: `corporate`, `slate`, `midnight` (`publish/themes/`). `svg.ts` marks every box, boundary, line and label (`<g class="c4-node" data-c4-id>`, `c4-boundary`, `c4-edge` with `data-c4-source`/`-target`/`-order`, `c4-edge-label`), always: attributes only. |
| `src/c4studio/markdown.py` | A deliberately small Markdown subset for that site — `marked` is JavaScript in a browser, and the site is built in Python under a no-new-dependency rule. Escapes first, renders second. |
| `src/c4studio/impact.py` | The change-advisory walk: dependents, dependencies and the views that draw an element. Containment counts in both directions, the same rule the views apply when lifting an edge. |
| `src/c4studio/lint.py` | Model standards as small rule classes over the parsed workspace, reporting the parser's `Diagnostic` so editors need no new concept. Warnings only; the exit code is what CI reads. |
| `src/c4studio/lint_schema.py` | A model schema (PP-280): house rules as JSON — `match` (element kinds, tags, properties, environment, `inside`; or a relationship's `from`/`to`), `require` (properties with `equals`/`enum`/`pattern`/`format`, tags, description, technology, `incoming`/`outgoing` relationships), closed property `namespaces`, `severity`. Named by the workspace's `c4studio.schema` property or `c4 lint --schema`. Every mistake in a schema is a `SchemaError` naming its place (`rules[1].require…`): a schema that silently checks nothing is worse than none. `model-schema.json` beside it is the JSON Schema for the file (PP-283), published on the site at `JSON_SCHEMA_URL` so a schema's `"$schema"` gives editors completion; `tests/test_lint_schema_json.py` probes the parser for each object's keys and holds the two together, so change both. `check_schema` (PP-281) runs it through `lint()`: codes `schema:<rule id>` and `schema:namespace-<prefix>`, each finding carrying the element's id (`Diagnostic.element_id`), and an `error` rule fails `c4 lint` even under `--exit-zero`. |
| `src/c4studio/lint_model.py` | The whole model flattened for rules (PP-279): every element kind including deployment nodes, infrastructure nodes and instances, and every relationship, each with properties, written `tags` and the `all_tags` styles match on (an instance inherits its element's). Incoming/outgoing lookups and ancestors. What schema rules read; `lint.elements` stays for the original rules. |
| `src/c4studio/style_json.py` | Style rules from Structurizr JSON: the one reader for a workspace's `styles` and a theme file's, which held separate copies until the theme's was found dropping `border` and line `style`. A new style property is read here, and `tests/test_themes.py` fails until it is. |
| `src/c4studio/icon_library.py` | The icon picker's library (PP-233): images under `icons/` beside the workspace, one entry per icon (a pack's sizes and formats collapse, SVG and 48 px preferred) with a name a person would use (`Arch_AWS-Lambda_48.svg` is "Lambda"). Lists files only; nothing is ever downloaded. `GET /api/icons/file` serves a thumbnail under a `sandbox` CSP, since an SVG from a pack can carry script. |
| `src/c4studio/bundled_icons.py` + `icon_packs/` | The icon packs c4studio ships (PP-239): Tabler's outline set, MIT, as one `icons.json` (shapes only; the `<svg>` wrapper is put back here) plus its `LICENSE`. A picked icon is **copied** into `icons/<pack>/` beside the workspace with the licence, never referenced inside the package. `icons.json` is generated by `scripts/vendor_tabler.py` from the npm tarball, checksum-checked, `brand-*` left out, every shape checked against an element/attribute allowlist — never edit it by hand. |
| `src/c4studio/style_edit.py` | The details card's recolouring (PP-231) as **text edits** to `styles` rules and element `tags`, made on the editor's unsaved text when there is any. Returns new text and writes nothing: `POST /api/style` hands it back and the client saves it through `PUT /api/source`, so conflict detection and the live reload apply. Refuses (`StyleEditError`) what it cannot edit surgically rather than guessing. |
| `src/c4studio/templates.py` + `templates/*.dsl` | Starter workspaces, shipped as package data. **Valid DSL exactly as they sit on disk** — naming is a literal replacement of `"My Workspace"`, not a template language, so the suite parses each one directly. |
| `src/c4studio/webapp/assistant.py` | The assistant (PP-301): a chat with Claude Opus 5.5 (`MODEL`), opt-in, lazily importing the optional `anthropic` extra and reading the key at the moment of use. A `Conversation` lives in server memory (`AppState.chats`, at most `_MAX_CHATS`) and is **append-only**: the history is sent back unchanged and committed only when a call succeeds, every `tool_use` gets a `tool_result` on the next turn, and only files whose hash changed are re-sent. Edits come back through one strict tool, `propose_file_edit`, validated by hand (it streams eagerly), refused for read-only (a CALM file locked by `c4studio.calm.readOnly`) and unknown files; a proposed JSON file is checked (`check_proposed`: JSON syntax, then `read_calm` for CALM, PP-325) and its `findings` shown above the diff and told to the model with the decision; nothing is executed or written. Routes: `POST /api/assistant/chat`, `…/{id}/proposals/{pid}`, `DELETE …/{id}`. Tests use a fake client (`tests/test_webapp/test_assistant.py`); never the real API. The UI is `frontend/src/components/AssistantChat.tsx`, a draggable window (frame in localStorage `c4studio.assistantWindow`) that applies a proposal to the editor buffer unsaved, with `ChatMarkdown.tsx` rendering replies as React elements, never HTML; `e2e/assistant-chat.spec.ts` mocks the routes. |
| `src/c4studio/render.py` | Headless SVG rendering: builds the same graph payload the web app serves and pipes it to the bundled Node renderer. The **only** thing in the project that needs Node at runtime. |
| `src/c4studio/renderer/diagram-render.mjs` | **Committed build artefact** — `diagram-core` bundled for Node, so the wheel can render without npm. Rebuilt by the root `npm run build`; never edit by hand. |
| `src/c4studio/renderer/elk.bundled.js` + `elkjs-LICENSE.md` | **Committed, copied** from `node_modules/elkjs` by `packages/diagram-core/scripts/copy-elk.mjs` during the build (PP-277). The wheel's **one** copy of ELK: the renderer `require`s it from beside itself, and the server serves it to the SPA at `GET /api/vendor/elk.bundled.js`. Neither bundle may contain elkjs — `tests/test_layout_engine.py` checks. It is EPL-2.0, hence `license = "MIT AND EPL-2.0"` and its licence among the wheel's license files. |
| `packages/diagram-core/` | The renderer-agnostic diagram layer: `layout.ts` (`layoutGraph`, **async**; compound dagre level by level, or `layoutElk.ts` — ELK over the whole hierarchy, given an `ElkLoader` by the host, which is how elkjs stays out of both bundles), the React Flow node/edge components, `export.ts` (PNG/SVG), `edgePaint.ts`, `components/ModelFindings.tsx` (the model-check mark on a box, drawn outside its clip-path), and `edgePath.ts` (each line's
geometry, shared with the headless renderer). `glyphWidths.ts` is
**generated** by `scripts/measure-glyphs.mjs` — the font's measured
widths, which let `nodeMetrics.ts` wrap text without a DOM. Knows nothing about the API or app state — that is what lets the headless renderer and the embedded surfaces reuse it. |
| `packages/viewer/` | The viewer an interactive `c4 publish` site loads (PP-314): dependency-free TypeScript, built by Vite to a **committed** classic-script IIFE plus stylesheet, `src/c4studio/publish/assets/viewer.js` / `viewer.css` (CI's staleness check covers them; `tests/test_publish_sitedata.py` holds a size ceiling and checks the script names no URL but the SVG namespace and calls no `fetch`). It hydrates the SVG the page already has through the renderer's `data-c4-*` hooks: `camera.ts` (zoom and pan by moving the `viewBox`; fit never enlarges past `MAX_FIT`, insets keep the toolbar and player clear), `diagram.ts` (hover, select, keyboard, the tools), `drawer.ts` (built from `model.js` with `textContent` only), `lens.ts` (capability halos behind leaf boxes, stripes for several), `player.ts` (dynamic-view steps), `search.ts`. Defaults in `viewer.css` sit under `:where(:root)` so a theme's tokens win. `e2e/publish-viewer.spec.ts` publishes `architecture_view` with the bundled `architecture-portal` template and drives it over `file://`. The lens never dims a box the drawing already fades (`<g opacity>`). |
| `frontend/src/` | The SPA. Beyond the panes: `dslLanguage.ts` (CodeMirror `StreamLanguage`), `jsonLanguage.ts` (the same for every `.json`, with CALM's keys, ids and node types picked out; painted through the `dsl-*` classes, PP-296), `dslComplete.ts` (completion), `highlight.ts` (**the one copy of the DSL vocabulary** — build from it, never restate it), `fileTree.ts` and `lineDiff.ts` (pure, so they can be exercised headlessly), `iconSearch.ts` (the icon browser's ranking, synonyms, variant folding and suggestions), `keepInView.ts` (the pan that keeps a box clear of the widened card), `calmEdit.ts` (PP-323: CALM editing help as pure functions over a tolerant JSON scanner: cursor context, ids defined and referred to, release-aware completion, snippets, rename edits; `e2e/calm-edit.spec.ts` runs it with no page) with `calmCodemirror.ts` (the completion source, F12, the F2 rename panel), and `calmVocabulary.json`, **generated** by `scripts/calm_vocabulary.py` from the CALM CLI's meta-schemas (never edit by hand; `tests/test_calm_vocabulary.py` regenerates and compares when the CLI is installed). CodeMirror filters on the text between a result's `from` and `to`, so `to` stops before a closing quote and the CALM offers apply over it themselves. |
| `editors/vscode/` | VS Code extension (TypeScript, esbuild, packaged as `.vsix`). The preview renders **one view as an SVG** via `c4 render --view` (PP-170) — no server, no port, no iframe — with `Show View…` to switch, `Show Perspective…` to show one perspective, and `Open in Studio (browser)` for the full app, which is the only command that spawns `c4 webapp`. The webview CSP is `default-src 'none'` plus `img-src data:`, and dropping that `img-src` makes theme icons vanish silently; `e2e/svg-preview.spec.ts` pins it. |
| `samples/` | Sample workspaces used for live verification, one folder per format: `structurizr/` (DSL) and `calm/` (FINOS CALM). |
| `website/` | The project site on GitHub Pages (PP-217): `build.py`, `templates/`, `assets/`, and the guide pages in `content/`. Built from sources that cannot drift: the DSL reference and migration guide are the files in `docs/`, the CLI reference is generated from click, the shortcuts come from `frontend/src/shortcuts.ts` and code is painted with `highlight.ts`. `tests/test_website.py` checks every link and anchor, that every command, option, `c4studio.*` key and action input is documented, and that no page uses project shorthand (ticket numbers, source paths, "sidecar"): the site is written for engineers and architects outside the project, so say "layout file" and leave ticket numbers to commits (PP-284). `.github/workflows/pages.yml` deploys it on merge. Two live examples, `EXAMPLES` in `build.py`: `example/` (the c4studio model, `default` template) and `example-bank/` (`meridian_bank`, `architecture-portal`), each published by `c4 publish` with a banner. The screenshots (`website/assets/studio.jpg`, `editor.jpg`, `docs/images/perspective-overlay.png`, `publish-*.jpg`) come from `node scripts/doc-screenshots.mjs`, which publishes `meridian_bank` and runs its own Studio on port 8096; it refuses to run while a sample's layout file exists. |

## Environment & Commands

- **Install deps:** `uv sync --extra dev` — **not** a bare `uv sync`, which
  leaves out `anthropic` and so fails three assistant tests. The extras are
  `[project.optional-dependencies]`, which uv does not install by default.
- **Run CLI:** `uv run c4 --help`
- **New workspace:** `uv run c4 new <file> --template minimal|system-context|full-c4|deployment`
- **Render SVG:** `uv run c4 render <file> -o out/` (needs Node; set
  `C4STUDIO_NODE` if it is not on `PATH`)
- **Web app:** `uv run c4 webapp <dir-or-file>` (FastAPI + React SPA
  on `127.0.0.1:8090`; loads DSL/JSON from disk, live-reloads on edits).
  Serves the full **Studio** by default; `--viewer` serves **Viewer**,
  where routes that write DSL refuse with 403. Viewer still saves layout
  and expansion state — you cannot change the model, but you can arrange
  the view, and that arrangement is gitignored per-user UI state either
  way. Capability lives on the server (`GET /api/capabilities`), not in
  hidden buttons, so the guarantee holds against a crafted request.
- **Configuration file:** `c4 webapp` reads its defaults from
  `~/.config/c4studio/config.toml` when it exists (`c4 config show`), so a
  personal file can change what a bare `c4 webapp` does on this machine.
  The Playwright servers pass `--no-config`, and the CLI tests point
  `XDG_CONFIG_HOME` at a temporary folder, so neither sees it.
- **Assistant:** `uv run c4 webapp <path> --assistant` — **off by default**,
  the only feature that leaves the machine. Needs `ANTHROPIC_API_KEY` in the
  environment and the optional extra (`uv sync --extra assistant`, or
  `pip install 'c4studio[assistant]'`). The first message sends the whole
  workspace source, later ones only changed files; the UI states how many. Never test it against the real API without asking —
  that spends the user's money.
- **Lint a model** (not the code): `uv run c4 lint <file>` — orphans,
  missing descriptions/technologies, duplicate relationships, styles that
  match nothing. Exits 1 on any finding; configured by
  `c4studio.lint.json` beside the workspace. CI runs it over `samples/structurizr/`,
  so a rule that is noisy on a good model fails the build.
- **Run tests:** `uv run pytest`
- **Lint/Format:** `uv run ruff check .` and `uv run ruff format .`
- **Type check:** `uv run mypy .`
- **Project site:** `uv run python website/build.py -o website/_site`
  (`--no-example` skips the live example, which needs Node). A new
  `c4studio.*` property, CLI option or action input fails
  `tests/test_website.py` until the site documents it; a new user-facing
  feature belongs on the matching page in `website/content/`.
- **Visual tests:** `npm run test:visual` from the repo root — Playwright
  over the real backend and the committed bundle. It asserts what `tsc`
  cannot see: that a pane has height, that chrome is not most of the
  window, that a breakpoint fires where the arithmetic said. **Rebuild the
  bundle first** or you are testing the previous one.
  The test servers serve `samples/structurizr/` (port 8099) and, for the
  CALM specs, `samples/calm/` (port 8097, `CALM_URL` in
  `playwright.config.ts`) themselves, so **move any local
  `samples/**/*.layout.json` aside first** (they are gitignored per-user
  state, and CI has none): saved positions, expansions and collapsed groups
  fail about a dozen interaction specs (details card, impact, perspectives,
  merged notes) that pass without them (PP-274). A Playwright bump also
  needs `npx playwright install chromium` before the suite will launch.
  `npm run test:visual:update` rewrites the screenshot baselines — only
  when a layout change is intended, and look at the diff before accepting.
- **Rebuild frontend:** `npm install && npm run build` **from the repo root** —
  it is a workspace, so `diagram-core` must be built before the SPA. The root
  `build` script does both in order, then the published site's viewer
  (`packages/viewer`).
- **Audit frontend deps:** `npm audit` at the repo root **and**
  `npm --prefix editors/vscode audit` — two separate installs, two separate
  lockfiles. Both are kept at zero advisories. The root audit alone missed
  eight advisories in the extension, which is what Dependabot surfaced when
  it was switched on; its `.github/dependabot.yml` covers both directories
  for the same reason. Note `npm audit` and Dependabot do not always agree:
  the root `nanoid` advisory was reported by npm and not by Dependabot.
  The extension's `package.json` has an `overrides` entry pinning
  `@vscode/vsce`'s `minimatch` to `^11.0.8` (PP-226, raised from `^11.0.5`
  in PP-275): every `minimatch` 10.x carries a DoS advisory, 11.0.0–11.0.7
  three more, and `vsce` 4.1.1 still asks for 10. Drop the
  override once `vsce` itself depends on 11 or later, and check that
  `npx vsce ls` lists the same files either way: `vsce` uses `minimatch`
  to apply `.vscodeignore`. `vsce` 4 needs Node 22 or later, which is
  why CI's extension job runs Node 24.

### Dependabot cannot merge a frontend bump on its own

**Every** npm PR Dependabot opens is unmergeable as it arrives, and this is
structural rather than a mishap. `src/c4studio/webapp/static/` and
`src/c4studio/renderer/diagram-render.mjs` are committed build artefacts,
CI fails any PR whose committed bundle does not match its source, and
Dependabot does not run `npm run build`. A bundler bump changes the bundle
by definition. PR #118 sat open for two weeks before anyone noticed why.

Take the PR over rather than trying to fix it in place (PP-159 weighed the
alternatives; this one keeps Dependabot's signal that a dependency is
behind, at the cost of a manual step):

```bash
git checkout -b chore/frontend-deps-<month>
# apply the same version bumps to package.json by hand
npm install
npm --prefix editors/vscode install
npm run build   # the part Dependabot cannot do
```

Then close the Dependabot PR pointing at yours. A bundler swap is exactly
where a green build and a broken app diverge, so verify beyond "it built":
`npm run test:visual` including the screenshot baselines, and `c4 render`
over a sample for the Node renderer artefact, which nothing else exercises.

### Node comes from pixi

On this machine `node`/`npm`/`npx` (v26) are installed with **pixi global**
in `~/.pixi/bin`, which `~/.zshrc` puts on `PATH`, so plain `npm …` works
from the repo root, for the workspace (`packages/*`, `frontend/`) and
`editors/vscode/` alike:

```bash
npm install
npm run build
```

Do not reach for a conda env to get Node. `conda run -n <env> npm …`
resolves pixi's `node` anyway, because pixi is ahead of the env on `PATH`
(found in PP-270/PP-271). The conda env `c4studio` also holds Node (v25),
but only something that calls it **by path** uses it, for example
`C4STUDIO_NODE=/opt/miniconda3/envs/c4studio/bin/node uv run c4 render …`.
Keep it as that fallback. The older `pystructurizr` env belongs to another
project; leave it alone.

## Rules & Coding Conventions

- **Style:** PEP 8, `ruff` for all formatting — never hand-format.
- **Types:** Strict type hinting on every function signature; `mypy` must stay clean.
- **Docstrings:** Google-style for all public modules and functions.
- **Async:** Prefer `async/await` for I/O-bound work.
- **Imports:** Standard library, third-party, then local — separated by blank lines.
- **Tests:** Live in `tests/`, mirroring the source tree (`test_parser/`,
  `test_webapp/`, `test_generators/`). Use pytest fixtures for setup/teardown;
  shared DSL/JSON inputs go in `tests/fixtures/`.
- **Error handling:** Custom exception classes; never a bare `except:`.
- **Global state:** Avoid module-level mutable state; pass config objects.

## Constraints

- **No new dependencies** — Python or npm — without asking first. This is a hard
  rule and the reason several roadmap items are shaped the way they are (e.g.
  headless rendering must reuse existing layout code rather than pull in a
  renderer; the file tree's virtualisation and the assistant's diff are both
  hand-written for this reason). Three dependencies have been added since, each
  agreed explicitly before it went in: `anthropic`, as an **optional extra**;
  `@codemirror/search` (PP-225), the editor's find bar — the browser's own
  find cannot see the editor's off-screen lines, and the package is from the
  same maintainer as the other `@codemirror/*` packages; and `elkjs`
  (PP-277), the second layout engine, shipped once in the wheel rather
  than in either bundle, after a side-by-side comparison with dagre; and
  PyYAML (PP-307, agreed 20 Dec 2026), for the YAML files publish templates
  read. It was already installed through `uvicorn[standard]`; declaring it
  added nothing to an install. Read it with `yaml.safe_load` only, through
  `publish/yamlfile.py`. And the **Inter** font (PP-315, agreed 21 Dec
  2026), not a package but vendored files: `scripts/vendor_inter.py` writes
  `src/c4studio/publish/fonts/inter/` from the `@fontsource-variable/inter`
  npm tarball, integrity-checked; OFL-1.1, so `license` and
  `license-files` in `pyproject.toml` name it.
- **Unsupported DSL features fail soft.** `!script`, `!plugin`, `!components`,
  unknown `!directives` and unrecognised blocks are never executed — they are
  skipped whole and recorded as structured `Diagnostic`s in
  `Workspace.diagnostics` (and as strings in `Workspace.parse_warnings`, kept
  for existing callers), which the CLI prints to stderr. Keep that contract: a
  skipped construct must never consume its enclosing scope.
- **Layout sidecars** (`*.layout.json`) are per-user UI state, gitignored, and
  written next to the source file. Never commit one. Sections are top-level
  and additive — `views` (element positions/sizes), `edges` (waypoints),
  `labels` (dragged label offsets), `expanded` (elements expanded in place),
  `collapsed` (collapsed group nodes), `chrome` (dragged title/legend
  positions), `routing` (edges re-routed orthogonally by hand,
  `orthogonal`, or keeping the route ELK drew, `elk` (PP-278), whose
  `edges` waypoints are then route corners; the Studio drops an `elk`
  route when a box at either end moves or a line style is chosen), `sides` (the node side a re-routed
  edge's end is pinned to), `lineStyle` (the toolbar's line style per
  view, so `c4 render` draws what the screen shows) and `snapshots`
  (named layouts: per view, per name, a copy of every per-view section
  above) — so a sidecar written by an older version still loads. Every
  sidecar write rewrites the whole file, so a new section must be
  threaded through each writer in `server.py` — except `snapshots`,
  `sides` and `lineStyle`, which
  `_write_layout_sidecar` keeps from disk unless given; a further section
  is better done that way than threaded. A new per-view section also belongs in
  `SNAPSHOT_SECTIONS`, or named layouts silently leave it out. Add new
  state as a new section, never by changing an existing one's shape.

## Verification

CI runs the standing gate on every PR (`.github/workflows/checks.yml`):
ruff, mypy, pytest, a rebuild of the frontend that **fails if the committed
bundle is stale**, the Playwright layout assertions, and `vsce package` for
the extension. A `platforms` job (PP-334) runs pytest on macOS and Windows (Python
3.13) and on Linux with Python 3.14. Windows runs the tests in UTF-8 mode,
because they read files without naming an encoding; `tests/test_encoding.py`
holds the package itself to naming UTF-8 on every `read_text`,
`write_text`, `open` and text-mode `subprocess.run`, the bug Windows found
in `c4 render`. `.gitattributes` keeps LF on checkout everywhere. Screenshot comparison is deliberately local-only — the
baselines are `-darwin` and a Linux set would be churn for no extra signal.

The extension job exists because `editors/vscode` is a separate install
that the frontend job never touches, so nothing built it. A dependency bump
raised `@types/vscode` above `engines.vscode`; `typecheck` and `esbuild`
both passed, `vsce package` rejects it outright, and the break surfaced
only when a release tried to cut a `.vsix` by hand (PP-163).

Tests alone are not sufficient for webapp or parser changes. Before opening a PR:

1. `uv run pytest`, `uv run ruff check .`, `uv run mypy .` — all green.
2. Live-check against `samples/structurizr/` — `samples/structurizr/hedge_fund/workspace.dsl` is the
   richest model (docs, ADRs, deployment, groups, themes);
   `internet_banking.dsl` and `saas_monitoring.dsl` cover the common cases;
   `logistics_network.dsl` exercises the wide end of the DSL (groups, bulk
   `!…` directives, deployment groups, health checks, animation, branding)
   and is pinned keyword-by-keyword in `tests/test_samples/`.
   `c4studio/workspace.dsl` models this codebase itself, down to component
   level — the fastest way to check a change against a model you can verify
   by reading the source next to it, and the only sample with component
   views for more than one container. `shapes_gallery.dsl`,
   `line_styles.dsl`, `icons_and_groups.dsl` and `deployment_flow.dsl`
   each stress one area where `c4 render` and the Studio could draw
   differently (PP-255): every shape, every relationship style, icons and
   groups, deployment and dynamic views. Render one and put it beside the
   Studio when touching `svg.ts`, `nodeMetrics.ts` or a node component.
   `network_security.dsl` is the reference for network policy on a
   deployment diagram — firewall rules and proxy routes as labels,
   perspectives and `fw.*`/`proxy.*`/`net.*` properties (PP-269) — and is
   pinned in `tests/test_samples/`. Its house rules are a schema,
   `network_security.schema.json` (PP-281), which CI's `c4 lint` over the
   samples checks.
   `architecture_view/` is the sample for
   the `architecture-view` publish template: capabilities, data concepts,
   requirements and ADRs beside the workspace, so `c4 publish` on it fills
   every tab (`tests/test_samples/test_architecture_view.py`).
   `meridian_bank/` is a fictional retail bank written to show off the
   `architecture-portal` template, which its workspace names: a
   four-level capability map with descriptions, gaps and overlaps, data
   concepts, requirements at every status, ADRs with one superseded, and
   docs (`tests/test_samples/test_meridian_bank.py`, which also checks
   the site reaches nothing outside its folder). It is the site's second
   live example.
3. For frontend changes, rebuild the bundle and commit it — a stale
   `src/c4studio/webapp/static/` ships a broken UI.

## Answering Structurizr parity questions

The upstream Java source is checked out beside this repo at
`../structurizr/`. **Check it before deciding any compatibility question** —
it settles in seconds what the roadmap docs and old tickets disagree about,
and those disagreements have sent work in the wrong direction more than once.

| Where | What it answers |
| --- | --- |
| `../structurizr/structurizr-dsl/src/main/java/com/structurizr/dsl/` | DSL syntax. Each parser declares a literal `GRAMMAR` string and index constants — e.g. `DeploymentNodeParser` has `"deploymentNode <name> [description] [technology] [tags] [instances] {"` with `TAGS_INDEX = 4`, `INSTANCES_INDEX = 5`. Definitive for positional argument order. |
| `../structurizr/structurizr-core/src/main/java/com/structurizr/model/` | Model field names, types and defaults — e.g. `DeploymentNode.instances` is `private String instances = "1"`. |
| `../structurizr/structurizr-application/` | The Java web UI, for behaviour comparisons (see `docs/structurizr-parity.md`). |

Worked example: PP-87 changed `instances` from `int` back to `str` because
range expressions like `"0..N"` were being discarded, and the upstream field
turned out to be exactly `String instances = "1"`. The same check disproved a
suspected positional-order bug in the same ticket.

Note this checkout is a convenience of *this machine*, not part of the repo,
so it may be absent elsewhere. Prefer it over memory when it is there; record
the finding in the code or docs so the answer survives without it.

## Git & Workflow

- **One Jira ticket per item** in the `PP` project. Reference the ticket in
  the commit subject: `... (PP-70)`.

  Jira lives in the **workspace-level** skill `../.claude/skills/jira/`, which
  is shared with `bizkit/`. Being workspace-level, it is *not* discoverable as
  `/jira` while working inside this repo — invoking it by name fails with
  "Unknown skill". Call the helper directly instead:

  ```bash
  cd ../.claude/skills/jira
  python3 jira_helper.py query "project = PP AND status != Done"
  python3 jira_helper.py create PP Task "Summary" --description "..."
  python3 jira_helper.py comment PP-157 "Merged in PR #169."
  python3 jira_helper.py transition PP-157 Done
  ```

  `JIRA_INSTANCE`, `JIRA_USER_EMAIL` and `JIRA_API_TOKEN` are in the
  environment. `JIRA_INSTANCE` is a bare host, not a URL.
- **Branch per ticket**, cut from `main`: `feature/<name>` or `fix/<name>`.
- **Semantic commits:** `feat:`, `fix:`, `chore:`, `docs:`, `refactor:`, with an
  optional scope — `feat(parser): ...`, `feat(webapp): ...`.
- **PR-first merge — never merge a feature branch locally.** Push the branch,
  open a PR, merge the PR, and wait for the merge before starting the next
  ticket.
- **Use `gh` for pull requests** — `gh pr create --body-file …`,
  `gh pr checks`, `gh pr merge --merge --delete-branch`. Check
  `gh auth status` first; if it reports logged out, **ask** rather than
  reaching for the REST API. Hitting `api.github.com` with `curl` does not
  work here: there is no `GITHUB_TOKEN` in the environment, and reading the
  token back out of the osxkeychain helper to build an `Authorization`
  header is refused as credential materialization. A successful `git push`
  proves nothing — git gets the credential through the helper, which a
  `curl` call cannot.

## Documentation Upkeep

- `docs/next-steps.md` is the **short horizon: read it first when picking
  up work.** What just landed, what is open right now, what to do next,
  what needs a human, and the traps that cost time last session. Update it
  at the end of a run of work — it is only worth reading if it is true.
- `docs/structurizr-parity.md` tracks c4studio against the Java Structurizr
  UI and is the closest thing to a status page — **update it as items land**.
- `docs/roadmap.md` holds the staged plan (phases 2–4) and delivery conventions.
- `docs/studio-editor-plan.md` is the **completed** plan for in-app DSL
  editing (PP-119 … PP-142, shipped in 0.3.0). No longer a to-do list: it
  is the record of the decisions, the measurements behind them, and the
  three places the plan itself turned out to be wrong. Read it before
  changing the editor, the file tree, the caches or the assistant.
- `docs/dsl-reference.md` is the **authoring reference**: enough to write
  DSL for c4studio without reading the code, including the `c4studio.*`
  property extensions and the constructs that are accepted and ignored.
  Every DSL block in it is parsed by `tests/test_docs_examples.py`, so it
  cannot drift from the parser — add examples there rather than prose
  claims, and let the test hold them true.
- `docs/dsl-support.md` maps every keyword in the Structurizr DSL language
  reference to what this parser does with it, established by probing rather
  than by reading. Update it when parser coverage changes — and re-probe
  rather than assuming.
- `docs/MIGRATION.md` records breaking changes from the compatibility work.
- **Field-level model docs are the code.** `src/c4studio/models/` is typed
  and documented; a prose mirror of it (`data-models.md`) drifted within
  two days of a model change and was deleted rather than re-synchronised.
  The same goes for `COMPATIBILITY_ROADMAP.md`, whose work finished: its
  status lives in `structurizr-parity.md` and its breaking changes in
  `MIGRATION.md`.
- Whenever the workflow or stack changes, update this file, the agents in
  `.claude/agents/`, and the skills in `.claude/skills/` in the same change.

## Claude Configuration

Project-scoped agents live in `.claude/agents/`: `c4-architect` (C4 modeling and
tool-fit review), `python-pro` (typed async Python), `frontend-react` (the Vite +
React Flow SPA), `ux-reviewer` (information architecture and screen real estate —
**read-only**, so the agent that judges a layout is not the one that wrote it). Skills live in `.claude/skills/`: `run-webapp` (launch the
viewer on a sample) and `release` (cut a PyPI + `.vsix` release).
