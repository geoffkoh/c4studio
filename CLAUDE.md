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

The rows are the headlines. For the ones that link to it,
`docs/module-notes.md` has the detail and the reasons: **read a module's
notes before changing it**, and keep them true when you do.

| Path | Responsibility |
| --- | --- |
| `src/c4studio/models/` | The domain model: `workspace`, `elements`, `views`, `deployment`, `documentation`, `enums`. |
| `src/c4studio/languages/` | **One package per input language** (PP-358), each with its reader, writer, element locations and text edits, reading into `models/`. No language imports another; what two need is in `shared/` (`implied.py`, `docs.py`: `!docs`/`!adrs` and CALM's records, where, as upstream's adr-tools importer, another record's file name in a record becomes `#<id>`, which the published `decisions` section points at that record's page; `style_values.py`). `tests/test_languages/test_package_layout.py` enforces that. `base.py` is the `Language` interface (PP-359): recognise, load, check, watch, locate, lock, restyle, export; `registry.py` lists the languages. **Never ask which language a file is in**: ask `sources.detect_language` for its `Language`, and put the question to that. A new language is a package and one line in `LANGUAGES`. [Notes](docs/module-notes.md). |
| `src/c4studio/languages/structurizr/` | `dsl/` (DSL parser, PP-355: `preprocess.py` splices includes, `extends`, scripts and constants; `tokens.py`; `expressions.py`, the include/exclude engine; then `workspace.py`'s `_Parser`, put together from one class per part of the language, `model`, `views`, `styles`, `directives`, `documentation`, over `identifiers`, `bodies` and `base`. No two parts may define the same name), `json_reader.py`, `json_writer.py` (JSON round-trip), `locations.py` (source spans for go-to-definition), `style_edit.py`. `language.py` is its two languages, `style_plan.py` which rule and file a recolouring changes. |
| `src/c4studio/languages/structurizr/style_edit.py` | The details card's recolouring (PP-231) as **text edits** to `styles` rules and element `tags`, made on the editor's unsaved text when there is any. Returns new text and writes nothing: `POST /api/style` hands it back and the client saves it through `PUT /api/source`, so conflict detection and the live reload apply. Refuses (`StyleEditError`) what it cannot edit surgically rather than guessing. |
| `src/c4studio/languages/calm/` | FINOS CALM, read (`reader.py`, `document.py`, `locator.py`), projected onto the domain model by FINOS's own rules (`mapping.py`, `project.py`, `views.py`), with themes, records and pattern validation, and written by `writer.py` (`c4 export --format calm`, PP-291: the inverse of `project.py`, deployment nodes as `network` so they read back as deployment nodes; what CALM cannot hold is a `calm-export:*` warning; `test_calm_export.py` round-trips five samples and runs `calm validate` on them when the CLI is on `PATH`). Fails soft with coded `calm:*` warnings. Never depends on `webapp`. The Studio edits a CALM file **as text, never re-serialised**. Nothing named by an architecture is fetched. [Notes](docs/module-notes.md). |
| `src/c4studio/parser/`, `generators/json_export.py` | **Forwarding modules only.** The Python API page promises these paths; c4studio itself never imports them, and new code goes in `languages/`. |
| `src/c4studio/graph/` | `view_graph.py`: workspace + view → `{nodes, edges}` with C4 visibility, boundary nesting and endpoint lifting applied. **The shared contract every renderer consumes**; depends only on `models/`, `themes.py` and `icons/`. `react_flow.py` reshapes it into the payload the Studio and the headless renderer both draw, so core code needs nothing from `webapp/`. `tag_counts.py` counts what a style rule would paint. A relationship end may be a group (`group:<path>`). [Notes](docs/module-notes.md). |
| `src/c4studio/moments.py` | A CALM timeline (`sources.load_timeline`), loaded as one panel a moment for `c4 render` and `c4 publish` (PP-386). |
| `src/c4studio/generators/` | `mermaid.py` (Mermaid C4 syntax) and `flowchart.py` (Mermaid `flowchart`/`subgraph`, covers every view type) — both render from `graph/`, sharing `mermaid_common.py`. |
| `src/c4studio/sources.py` | What a file is, and loading it (PP-286): `detect_language` (by suffix, or a `.json` by its contents: Structurizr when it has `model`/`views`, bare or under `workspace`, CALM when it has `nodes`/`relationships`), `classify` for the Studio's file list (`workspace`, `fragment`, or `data` for other JSON, which is editable but not loadable), and `load_workspace`/`load_source`, the one loader the CLI and the server share. Names no language. Layout files are never sources. |
| `src/c4studio/webapp/` | FastAPI, split in PP-352: `server.py` only builds the app; the routes are in `routes/`, one module per part of the Studio (`files`, `source`, `style`, `views`, `layouts`, `assistant`, `app`), each with a `router` listed in `server.ROUTES`. What they share: `state.py` (`AppState`, its caches, the `locked` decorator every route that changes the workspace or its layout file needs (PP-345), the `require_*` dependencies), `paths.py` (**every path from a request goes through `safe_resolve`**), `reload.py`, `checks.py`, `discovery.py`, `bodies.py`, `hosts.py` (which `Host` and `Origin` are answered, PP-347). A computed payload is cached only when `state.epoch` has not moved since it began. `model_graph.py` is the full-model graph, `loader.py` a shim over `sources.py`, kept for existing imports, `static/` the built SPA. `GET /api/checks` (PP-282) is `c4 lint` plus the workspace's schema, cached by a token (`/api/status` `checks`) that follows the model generation and the schema and lint config files' mtimes; the SPA lists the findings in the sidebar and marks each element (`diagram-core`'s `FindingsMark`, export-hidden). |
| `src/c4studio/cli/main.py` | click CLI: `generate`, `render`, `export`, `check`, `lint`, `list-views`, `list-perspectives`, `webapp`, `new`, `config` (`path`, `init`, `show`). |
| `src/c4studio/config.py` | The Studio's configuration file (PP-302): TOML (`tomllib`, standard library), one `[webapp]` table — `path`, `assistant`, `dynamic_perspectives`, `viewer`, `host`, `port`, `browser`. Found by `--config`, `C4STUDIO_CONFIG`, then `$XDG_CONFIG_HOME/c4studio/config.toml`; **never** from the workspace folder or the current directory, because two settings reach the network and a cloned repo must not switch them on. A flag typed on the command line wins (`ctx.get_parameter_source`), so every switch has an opposite. Unknown keys, wrong types and anything credential-shaped are a `ConfigError` naming the key. A new `webapp` option belongs in `WebappConfig`, `_TYPES` and `TEMPLATE`. |
| `src/c4studio/diff.py` | Model diff between two git revisions, and the `git archive` extraction that makes `!include` fragments resolve at the older revision. Identity comes from the DSL alias, so an unaliased rename reads as delete+add and is flagged, never guessed. |
| `src/c4studio/publish/` | The static site, self-contained by construction: `site.py`, one module per section kind in `sections/`, `layouts.py`, templates (`template.py`), themes (`theme.py`). Templates are declarative: none runs code. YAML only through `yamlfile.py`. The real workspace is never changed, and a bad input file leaves the old site alone. `tests/test_publish/test_golden.py` holds the default site byte for byte; re-record with `C4STUDIO_UPDATE_GOLDEN=1` only for an intended change, and read the diff. [Notes](docs/module-notes.md). |
| `src/c4studio/atomic.py` + `layout_sidecar.py` | Writing files so a crash or a second writer loses nothing (`atomic_write`), and the layout file: every reader (which skip anything malformed) and the one writer, `write_document`. |
| `src/c4studio/markdown.py` | A deliberately small Markdown subset for that site — `marked` is JavaScript in a browser, and the site is built in Python under a no-new-dependency rule. Escapes first, renders second. |
| `src/c4studio/impact.py` | The change-advisory walk: dependents, dependencies and the views that draw an element. Containment counts in both directions, the same rule the views apply when lifting an edge. |
| `src/c4studio/lint/rules.py` | Model standards as small rule classes over the parsed workspace, reporting the parser's `Diagnostic` so editors need no new concept. Warnings only; the exit code is what CI reads. |
| `src/c4studio/lint/schema.py` | A model schema: house rules as JSON, run by `c4 lint`. Every mistake in a schema is a `SchemaError` naming its place. `model-schema.json` beside it is its JSON Schema; `tests/test_lint/test_schema_json.py` holds the two together, so change both. [Notes](docs/module-notes.md). |
| `src/c4studio/lint/model.py` | The whole model flattened for rules (PP-279): every element kind including deployment nodes, infrastructure nodes and instances, and every relationship, each with properties, written `tags` and the `all_tags` styles match on (an instance inherits its element's). Incoming/outgoing lookups and ancestors. What schema rules read; `rules.elements` stays for the original rules. |
| `src/c4studio/style_json.py` | Style rules from Structurizr JSON: the one reader for a workspace's `styles` and a theme file's, which held separate copies until the theme's was found dropping `border` and line `style`. A new style property is read here, and `tests/test_themes.py` fails until it is. |
| `src/c4studio/icons/library.py` | The icon picker's library (PP-233): images under `icons/` beside the workspace, one entry per icon (a pack's sizes and formats collapse, SVG and 48 px preferred) with a name a person would use (`Arch_AWS-Lambda_48.svg` is "Lambda"). Lists files only; nothing is ever downloaded. `GET /api/icons/file` serves a thumbnail under a `sandbox` CSP, since an SVG from a pack can carry script. |
| `src/c4studio/icons/bundled.py` + `icons/packs/` | The icon packs c4studio ships (PP-239): Tabler's outline set, MIT, as one `icons.json` (shapes only; the `<svg>` wrapper is put back here) plus its `LICENSE`. A picked icon is **copied** into `icons/<pack>/` beside the workspace with the licence, never referenced inside the package. `icons.json` is generated by `scripts/vendor_tabler.py` from the npm tarball, checksum-checked, `brand-*` left out, every shape checked against an element/attribute allowlist — never edit it by hand. |
| `src/c4studio/templates.py` + `templates/` | Starter workspaces, shipped as package data. The same four in DSL and in FINOS CALM, chosen by `--format` or the Studio's New dialog. **Valid exactly as they sit on disk** — naming is a literal replacement of `"My Workspace"`, not a template language, so the suite parses each one directly. |
| `src/c4studio/webapp/assistant.py` | The assistant: opt-in chat with Claude, the `anthropic` extra imported lazily. A `Conversation` is **append-only**, and edits come back only as proposals the user applies: nothing is executed or written. Tests use a fake client, never the real API. [Notes](docs/module-notes.md). |
| `src/c4studio/render.py` | Headless SVG rendering: builds the same graph payload the web app serves and pipes it to the bundled Node renderer. The **only** thing in the project that needs Node at runtime. |
| `src/c4studio/renderer/diagram-render.mjs` | **Committed build artefact** — `diagram-core` bundled for Node, so the wheel can render without npm. Rebuilt by the root `npm run build`; never edit by hand. |
| `src/c4studio/renderer/elk.bundled.js` + `elkjs-LICENSE.md` | **Committed, copied** from `node_modules/elkjs` by `packages/diagram-core/scripts/copy-elk.mjs` during the build (PP-277). The wheel's **one** copy of ELK: the renderer `require`s it from beside itself, and the server serves it to the SPA at `GET /api/vendor/elk.bundled.js`. Neither bundle may contain elkjs — `tests/test_renderer/test_layout_engine.py` checks. It is EPL-2.0, hence `license = "MIT AND EPL-2.0"` and its licence among the wheel's license files. |
| `packages/diagram-core/` | The renderer-agnostic diagram layer: `layout.ts` (`layoutGraph`, **async**; compound dagre level by level, or `layoutElk.ts` — ELK over the whole hierarchy, given an `ElkLoader` by the host, which is how elkjs stays out of both bundles), the React Flow node/edge components, `export.ts` (PNG/SVG), `edgePaint.ts`, `components/ModelFindings.tsx` (the model-check mark on a box, drawn outside its clip-path), and `edgePath.ts` (each line's
geometry, shared with the headless renderer). `glyphWidths.ts` is
**generated** by `scripts/measure-glyphs.mjs` — the font's measured
widths, which let `nodeMetrics.ts` wrap text without a DOM. Knows nothing about the API or app state — that is what lets the headless renderer and the embedded surfaces reuse it. |
| `packages/viewer/` | The viewer an interactive published site loads: dependency-free TypeScript built to a **committed** classic script, `src/c4studio/publish/assets/viewer.js` / `viewer.css`. No `fetch`, no URL but the SVG namespace, a size ceiling (`tests/test_publish/test_sitedata.py`). [Notes](docs/module-notes.md). |
| `packages/browser/` | c4studio in a page, with no server (PP-427): **a second reader** for the DSL and CALM, and a second view graph, in TypeScript, drawn by `diagram-core`. `tests/test_browser_reader.py` compares it with Python for every sample, starter, fixture and workspace in the docs and tests, and CI runs it, so **a change to what Python reads or to the graph is made here too, in the same pull request**, or refused here as `Unsupported`. It never fetches: a host gives files through `readFile`. Built to `dist/`, not committed and not in the wheel; it is the npm package `c4studio`, published by `browser-publish.yml` on a `browser-v<version>` tag (PP-429), and its README's examples are run by the tests. [Notes](docs/module-notes.md). |
| `frontend/src/` | The SPA. The canvas is `components/GraphPane.tsx` (shared state, loading a view, the React Flow element) over one hook per concern in `graph/` (PP-356). `highlight.ts` is **the one copy of the DSL vocabulary**; build from it, never restate it. `safeMarkdown.ts` is **the only way Markdown from a workspace reaches the page** (raw HTML is shown as text). `calmVocabulary.json` is **generated** by `scripts/calm_vocabulary.py`. Pure helpers (`fileTree.ts`, `lineDiff.ts`, `calmEdit.ts`, …) are kept free of the DOM so they can be tested without a page. [Notes](docs/module-notes.md). |
| `editors/vscode/` | VS Code extension (TypeScript, esbuild, packaged as `.vsix`). The preview renders **one view as an SVG** via `c4 render --view` (PP-170) — no server, no port, no iframe — with `Show View…` to switch, `Show Perspective…` to show one perspective, and `Open in Studio (browser)` for the full app, which is the only command that spawns `c4 webapp`. The webview CSP is `default-src 'none'` plus `img-src data:`, and dropping that `img-src` makes theme icons vanish silently; `e2e/svg-preview.spec.ts` pins it. |
| `samples/` | Sample workspaces used for live verification, one folder per format: `structurizr/` (DSL) and `calm/` (FINOS CALM), and `notation/` and `online-shop/`, one model in both. |
| `website/` | The project site (`build.py`, `templates/`, `assets/`, guide pages in `content/`), built from sources that cannot drift. `tests/test_website.py` checks links, that every command, option and `c4studio.*` key is documented, and that no page uses project shorthand: it is written for engineers outside the project. Screenshots come from `node scripts/doc-screenshots.mjs`. [Notes](docs/module-notes.md). |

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
  `playwright.config.ts`) and `samples/notation/` (port 8096,
  `NOTATION_URL`) themselves, so **move any local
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
  (`packages/viewer`) and the browser library (`packages/browser`).
- **Browser library:** after a build, open
  `packages/browser/dist/demo/github.html` (or `editor.html`,
  `document.html`) from disk. `uv run pytest tests/test_browser_reader.py`
  compares it with Python; it **skips** without a build, and
  `C4STUDIO_BROWSER_CHECK=1`, which CI sets, makes that a failure.
  `npm run test:browsers` drives it in Chromium, Firefox and WebKit, which
  need `npx playwright install chromium firefox webkit` once.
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
- **Tests:** Live in `tests/`, mirroring the source tree: a package's tests go
  in its folder (`test_languages/test_structurizr/`, `test_graph/`, `test_publish/`, …) and what
  `c4 render` draws goes in `test_renderer/`. At the top of `tests/` are only
  the tests of top-level modules (`test_sources.py`), of the repo itself
  (`test_website.py`, `test_encoding.py`), and of features that cross several
  packages. Use pytest fixtures for setup/teardown;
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
  threaded through each writer in `webapp/routes/layouts.py` — except `snapshots`,
  `sides` and `lineStyle`, which
  `layout_sidecar.write_document` keeps from disk unless given; a further section
  is better done that way than threaded. A new per-view section also belongs in
  `SNAPSHOT_SECTIONS`, or named layouts silently leave it out. Add new
  state as a new section, never by changing an existing one's shape.

## Verification

CI runs the standing gate on every PR (`.github/workflows/checks.yml`):
ruff, mypy, pytest, a rebuild of the frontend that **fails if the committed
bundle is stale**, the Playwright layout assertions, and `vsce package` for
the extension. A `platforms` job (PP-334) runs pytest on Windows (Python
3.13) and on Linux with Python 3.14, and on macOS (Python 3.13) **only on
pushes to `main`** (PP-389), because pull requests were waiting up to half an
hour for a macOS runner. So run pytest on a Mac before opening a PR, and look
at `main`'s run after a merge. Windows runs the tests in UTF-8 mode,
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
2. Live-check against the samples. Each is a folder with a `workspace.dsl`,
   grouped by purpose: `start-here/`, `features/`, `complete/` and
   `rendering-checks/` (PP-391). `samples/README.md` lists them all with their
   sizes, and `tests/test_samples/test_catalogue.py` fails until a new one is
   in it (PP-392). Under `samples/structurizr/`:
   - `complete/hedge-fund/` is the richest model (docs, ADRs, deployment,
     groups, themes); `start-here/internet-banking/` and
     `start-here/saas-monitoring/` cover the common cases.
   - `features/full-dsl-tour/` exercises the wide end of the DSL (groups,
     bulk `!…` directives, deployment groups, health checks, animation,
     branding) and is pinned keyword-by-keyword in `tests/test_samples/`.
   - `complete/c4studio/` models this codebase itself, down to component
     level — the fastest way to check a change against a model you can
     verify by reading the source next to it, and the only sample with
     component views for more than one container.
   - `rendering-checks/` (`shapes/`, `line-styles/`, `icons-and-groups/`,
     `deployment-flow/`, `sizes/`, `icon-positions/`) each stress one area where `c4 render` and the
     Studio could draw differently (PP-255): every shape, every
     relationship style, icons and groups, styles that set sizes, deployment and dynamic views.
     Render one and put it beside the Studio when touching `svg.ts`,
     `nodeMetrics.ts` or a node component.
   - `features/network-security/` is the reference for network policy on a
     deployment diagram — firewall rules and proxy routes as labels,
     perspectives and `fw.*`/`proxy.*`/`net.*` properties (PP-269) — and is
     pinned in `tests/test_samples/`. Its house rules are a schema,
     `network-security.schema.json` (PP-281), which CI's `c4 lint` over the
     samples checks.
   - `samples/notation/` (beside the two language folders, PP-415) uses
     every `c4studio.*` drawing setting (PP-388): `workspace.dsl` and
     `payments-hub.architecture.json` say the same in DSL and in CALM
     metadata, and share `notation.theme.json`. `tests/test_samples/test_notation.py` reads
     the settings from `graph/notation.py`, so a new one fails there until
     the samples show it.
   - `samples/online-shop/` is what the site's tutorials build, in both
     languages (PP-422). `tests/test_samples/test_online_shop.py` holds the
     tutorials' files and steps to it, so change them together.
   - `complete/insurance-claims/` is the sample for the `architecture-view`
     publish template: capabilities, data concepts, requirements and ADRs
     beside the workspace, so `c4 publish` on it fills every tab
     (`tests/test_samples/test_architecture_view.py`).
   - `complete/meridian-bank/` is a fictional retail bank written to show
     off the `architecture-portal` template, which its workspace names: a
     four-level capability map with descriptions, gaps and overlaps, data
     concepts, requirements at every status, ADRs with one superseded, and
     docs (`tests/test_samples/test_meridian_bank.py`, which also checks
     the site reaches nothing outside its folder). It is one of the
     site's live examples (`EXAMPLES` in `website/build.py`).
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
