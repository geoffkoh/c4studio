# Plan: FINOS CALM as a native c4studio format

Status: **reviewed; all decisions taken**, ready to implement, 14 December 2026. Nothing
implemented yet. Revised after two reviews:

- a C4 modelling review, which checked the projection against
  `models/` and `graph/view_graph.py`;
- an implementation review, which checked every format-dispatch site, the
  Studio's write routes, the effect of the samples split, and CI.

## Decisions taken

| # | Question | Decision |
| --- | --- | --- |
| 1 | Native format or converter? | **Native**: a CALM architecture is a third input format beside DSL and Structurizr JSON. |
| 2 | Pattern validation | **Delegate to the CALM CLI** (`calm validate`) when installed. No new Python dependency. |
| 3 | Editing CALM in the Studio | **Read-only** to start: view, arrange, lint. Superseded: editing shipped by `docs/calm-editing-plan.md` (PP-321 to PP-326). |
| 4 | Test fixtures | **Official FINOS samples** (Apache-2.0), vendored with their licence and NOTICE. |
| 5 | Export to CALM | **In this run of work.** |
| 6 | Samples | Split into `samples/structurizr/` and `samples/calm/`. |
| 7 | Layout | The existing per-user `<stem>.layout.json` beside the file. |
| 8 | Docs | Each ticket documents its own options and keys, because `test_website` fails otherwise. Prose pages are updated at the end. |

## Decisions still open

| # | Question | Recommendation |
| --- | --- | --- |
| D1 ✅ | **Ecosystems** | **Groups**, decided on the evidence. Structurizr removed the `enterprise` keyword from its DSL (*"previously deprecated, and has now been removed - please use group instead"*), and its `Enterprise` model class is deprecated, so a group is the native construct. Nested ecosystems become nested groups via `structurizr.groupSeparator`. **Relationship endpoints:** neither Structurizr groups nor the enterprise can be one, so c4studio **extends** this: a relationship may end at a group, and is drawn to the group's boundary in the Studio and `c4 render`. Structurizr JSON export reports it as unsupported there. |
| D2 ✅ | **Install the CALM CLI on this machine** (`npm install -g @finos/calm-cli`, Node 22.18+, pixi Node is 26)? | **Yes, once.** We need it to record reference outputs: `calm docify --c4-mapping` C4 projections of the samples, and `calm validate -f json` results. Those outputs are committed. CI never needs the CLI. |
| D3 ✅ | **Other JSON files in the Studio's file tree** (lint config, model schemas, C4 mappings, CALM patterns). Today every `.json` is offered as a loadable workspace. | **List them as editable data, not workspaces**, so a schema can be edited beside the diagram whose findings it drives. |
| D4 ✅ | **VS Code extension** | **Deferred**, and recorded in next-steps. `c4 render --view` already renders a CALM view. |
| D5 ✅ | **`samples/calm/` in CI's `c4 lint` loop.** The FINOS samples will trip `missing-technology` and similar checks. | **Include them**, with a `samples/calm/c4studio.lint.json` that ignores what CALM cannot express. This tests CALM linting on every PR. |

## CALM in brief (as researched, 14 Dec 2026)

- **Format:** JSON validated by JSON Schema draft 2020-12 meta-schemas at
  `https://calm.finos.org/release/<v>/meta/{calm,core,interface,control,flow}.json`.
  The current release is **1.4**. The official samples declare 1.2.
  1.3 → 1.4 dropped the relationship `protocol` enum and added standalone
  flow documents.
- **Document:** `nodes`, `relationships`, `metadata`, `controls`, `flows`, `adrs`. None is required.
- **Node:**
  - required: `unique-id`, `node-type`, `name`, `description`;
  - optional: `details{detailed-architecture, required-pattern}`, `interfaces`, `controls`, `metadata`;
  - extra fields are allowed;
  - `node-type` is one of actor, ecosystem, system, service, database, network, ldap, webclient, data-asset, **or any string**.
- **Relationship:** `unique-id`, plus `relationship-type` holding exactly one of:
  - `interacts{actor, nodes[]}`;
  - `connects{source{node, interfaces[]}, destination{…}}`;
  - `deployed-in{container, nodes[]}`;
  - `composed-of{container, nodes[]}`;
  - `options[]`.

  Optional on every relationship: `description`, `metadata`, `controls`, and `protocol` (≤1.3 only).
- **Controls:**
  - shape: `{<id>: {description, requirements[{requirement-url, config | config-url}]}}`;
  - allowed on the document, nodes, relationships, flows and decisions.
- **Flows:**
  - shape: `{unique-id, name, description, transitions[{relationship-unique-id, sequence-number, description, direction?}]}`;
  - shared sequence numbers mean parallel steps.
- **Patterns:**
  - a JSON Schema with a `calm.finos.org` `$schema`;
  - it has **`properties`/`prefixItems` and no `nodes` array**;
  - an architecture generated from a pattern often names the *pattern's* URL as its `$schema`.
- **Official C4 mapping:**
  - **Node types:** actor→person; system→software-system; service, database, webclient, data-asset, ldap→container; ecosystem→enterprise-boundary; network→deployment-node.
  - **Kinds:** also `component` and `hidden`.
  - **`nesting: demote`:** a node is shown one level below its parent.
  - **Hierarchy:** only `composed-of` sets it.
  - **Implicit system:** parentless containers go into one software system named after the architecture.
  - **Other rules:** external rules E1–E4, conflicts reported, and `extends` for layering mappings.
  - **Who uses it:** CALM Hub's C4 lens and `calm docify --c4-mapping`.

## Design

### Where formats are decided: `src/c4studio/sources.py`

Today the format is decided by file suffix in at least eight places, and
some of those work on text:

- `webapp/loader.py` (`load_workspace`, `watched_files`);
- `cli/main.py`: `check` (file and stdin), `lint`, and `element_locations`;
- `server.py`: `_classify`, `POST /api/check` (always DSL), `GET /api/source`, `POST /api/style`, `_model_checks`;
- `parser/locations.py`: `_DSL_SUFFIXES`.

The CLI importing from `webapp/` is already a layering smell, so a neutral module replaces all of these:

- `detect_format(path, text=None) -> Format | None` **identifies each format by its own shape**:
  - Structurizr JSON is an object with `model` or `views`;
  - a CALM architecture has a `nodes` or `relationships` array and no `model`;
  - `$schema` is only a hint;
  - anything else, including `*.layout.json`, lint configs, model schemas, C4 mappings, CALM patterns and standalone flow files, is **not a workspace**;
  - a CALM pattern gets a specific message ("this is a pattern; use `c4 lint --calm-pattern`");
  - files are read in full with `json.loads` under a size cap, with results cached by the existing stat cache.
- `load_source(path, overlay=None) -> LoadedSource(workspace, format, watched_files, locations)`:
  - a CALM source's `watched_files` includes its mapping file;
  - every site above goes through it;
  - `webapp/loader.py` stays as a re-export shim.

### Package `src/c4studio/calm/`

It depends only on `models/` and `diagnostics`, never on `webapp`.

| Module | Job |
| --- | --- |
| `document.py` | Typed dataclasses, 1.0–1.4. The version comes from the `$schema` release path, and 1.4 is assumed otherwise. An unknown version is a warning. |
| `locator.py` | Maps a JSON pointer to (line, column) using a hand-written scanner over the text; values are parsed by `json.loads`. Duplicate keys are last-wins, matching `json.loads`. Any mismatch degrades to `line=None`. Property-tested. |
| `reader.py` | Structural checks, each naming its place (`relationships[3].connects.source.node: unknown node 'db'`). Unknown fields are kept. |
| `mapping.py` | The C4 mapping: the vendored, version-pinned default (a test notices drift), or a file with `extends`. |
| `project.py` | CALM → `Workspace`, as described below. |
| `views.py` | The created views. |
| `writer.py` | `Workspace` → CALM 1.4. |
| `cli_bridge.py` | Runs `calm validate` and returns findings. |

### Projection rules

**Ids.** CALM unique-ids are arbitrary strings, so the scheme is written down:

- static element = `unique-id`;
- deployment node = `unique-id` when the node maps to deployment-node, otherwise `deploy:<id>` beside the static element;
- instance = `<child>@<container>`;
- every id is checked for collisions, and a collision is reported as a diagnostic.

**Relationships.**

- `connects` gives one relationship with id `<rel-id>`.
- `interacts` with several targets gives `<rel-id>/<node>` per target.
- Each carries `calm.relationship-id` and `calm.relationship-type` properties.

**Technology.** Taken from `protocol` (≤1.3), else `metadata.technology`, else empty. Interface ids are not used as technology; they are kept in `calm.interfaces`.

**Hierarchy.**

- Only `composed-of` sets it, with demotion. Past component level, nodes flatten, with a `calm.composed-in` property and a diagnostic.
- When a node has two `composed-of` parents, the first in document order wins and a conflict is reported.
- The implicit system has the fixed id `calm:architecture`, and its name comes from `metadata.name`, else the file stem. Adding an explicit system later re-keys its views; this is documented.

**Ecosystems.** Become groups, nested through `structurizr.groupSeparator`.
A relationship to or from an ecosystem is kept as a relationship to a
**group endpoint**, a c4studio extension (D1):

- **Model:** the relationship's source or destination names the group (`group:<name>`).
- **`view_graph`:** turns it into an edge whose end is the group's boundary node, in every view that draws the group, and lifts it like any other edge where the group is not drawn.
- **`diagram-core`:** draws it to the boundary in the Studio and `c4 render`.
- **Other tools:** `lint`, `impact` and `diff` treat the group as an endpoint. `c4 export` to Structurizr JSON reports these relationships as unsupported there and leaves them out.

**Networks.** Become deployment nodes. Any `connects` or `composed-of` relationship that this drops from static views is reported as a diagnostic.

**Deployment.**

- `deployed-in` becomes deployment nodes and instances in one environment.
- The environment is named from `metadata.environment`, else "Default", never from the document name.
- No `deployed-in` means no deployment view.

**Implied relationships.** The projected model runs through `parser/implied.py`, as DSL does, so actor→container interactions show on context views.

**External elements.** Rules E1–E4 set `Location.EXTERNAL`, so the existing external styling applies.

**Controls** are carried in three forms, because properties alone are too weak for compliance checks:

- a tag `CALM:control:<id>`, which schemas and styles can match ("every `CALM:database` has tag `CALM:control:encryption-at-rest`");
- a **perspective** per control (name = id, value = requirement URLs), so the Studio's perspective toggle shows coverage;
- flattened scalar properties `calm.control.<id>.requirement-url` and `calm.control.<id>.config.<path>`.

Document- and flow-level controls go on the workspace and the view. Ids containing dots are escaped in keys. The docs warn against closing the `calm` namespace in a model schema.

**Other carried data.**

- Interfaces become `calm.interface.<id>.<key>`.
- Node tags: `CALM:<node-type>`.
- Metadata becomes `calm.metadata.<key>`, and top-level `metadata` becomes `Workspace.properties`, so `c4studio.schema`, `c4studio.layout.engine` and the mapping key work in a CALM document.
- `adrs` become decision links.
- `options` in an architecture becomes an info diagnostic, not a property, because it is a pattern-time construct.

**Flows** become dynamic views:

- a transition is a step that refers to the model relationship;
- `destination-to-source` becomes a `dst__src` response step, which `_dynamic_data` already supports;
- a transition to a fanned-out `interacts` becomes parallel steps;
- a transition to `composed-of`, `deployed-in` or `options` is a warning diagnostic. Today it would be dropped silently.

**Reference outputs.** `calm docify --c4-mapping` output for the vendored samples is committed (D2). Projection tests compare against it, and each deliberate deviation is listed in `structurizr-parity.md`.

### Views

- **Keys** are slugged to `[A-Za-z0-9_-]` with a deterministic collision suffix. `c4 render` writes `<key>.svg` and the API routes on `/api/views/{key}`, so a raw CALM id would allow path traversal. Hostile-id tests cover this.
- **Which views are created:**
  - the landscape;
  - a context view per system, except when there is only one system;
  - a containers view per system that has containers;
  - a components view only for containers with at least 2 components;
  - deployment, if there is any `deployed-in`;
  - one dynamic view per flow.
- **Switching view families off:** since read-only users cannot delete views. Done in PP-292 as the architecture metadata key `c4studio.calm.viewFamilies`, **not** a `views` section in the mapping file: FINOS's tools reject any mapping field they do not know (`calm docify` fails on `"views" is not a mapping field`), so the section would have made c4studio mappings unusable elsewhere.
- **Visibility** is left to `view_graph` (`include_all`).

### Studio, read-only

*Historical: the Studio has edited CALM since PP-322; see `docs/calm-editing-plan.md`. What follows is the read-only design it started from.*

- **Capability belongs to the source, not the server.** `GET /api/capabilities` is unchanged. `/api/load` and `/api/workspace` report `format` and `modelEditable`.
- **Server guards:**
  - `PUT /api/source` refuses CALM targets and layout files, decided by looking at the target's contents (today `_safe_resolve` accepts any `.json`);
  - `/api/source` returns `editable: false` for CALM;
  - `/api/check` dispatches on format, which also fixes Structurizr JSON being checked as DSL today.
- **SPA:**
  - `modelReadOnly = readOnly || !modelEditable` gates style editing, the icon and logo pickers, and the card's edit controls;
  - plain text (not DSL) highlighting for JSON;
  - a CALM badge in the file tree;
  - `/api/files` gains an additive `format` field.
- **Layout saves** are unchanged, because they depend only on the loaded state.
- **`detailed-architecture`:** a relative file drills down through `_safe_resolve`. A URL is shown as a link and never fetched.

### Export

- `c4 export --format [structurizr|calm]`, defaulting to `structurizr`. The writer is `generators/calm_export.py`, beside `json_export.py`.
- **A workspace loaded from CALM** writes its original document back.
- **A DSL workspace:**
  - Node type, chosen in order: the `calm.node-type` property; a `CALM:*` tag; the shape (Cylinder → database; WebBrowser/Mobile → webclient); otherwise service.
  - Deployment nodes export as `system`, with the technology in metadata.
  - One environment is exported, chosen with `--environment` (default the first, with a warning if there are more).
  - Relationship technology goes in metadata, since 1.4 has no `protocol`.
  - Relationships without an id get stable synthesised ids.
  - Implied relationships are skipped.
  - A dynamic step on an implied relationship resolves to a concrete relationship, or is dropped with a diagnostic.
- **Round-trip tests** compare normalised meaning, not bytes.

### `calm validate` bridge

- **Finding and checking the CLI:** `shutil.which("calm")`, then `calm --version` to make sure it is the right `calm`.
- **Running it:** `subprocess.run` with a 60 s timeout.
- **Reading the result:** a non-zero exit with JSON output is still a result. Findings map, via the locator, to `Diagnostic`s coded `calm:<rule>`.
- **Errors:** a `CalmCliError` for a missing CLI, a timeout or unreadable output.
- **Where it runs:** `c4 lint --calm-pattern <file|url>` only, never the Studio's status polling.
- **Tests** use a fake `calm` script on `PATH` that replays recorded real outputs (version noted), plus a real-CLI test that is skipped when the CLI is absent.
- **The docs** note that `calm validate` may fetch remote meta-schemas.

### Layout

There is no new mechanism. CALM views use the existing layout files, and stable view keys let an arrangement survive edits. As for DSL and JSON today, `arch.json` and `arch.dsl` in one folder would share `arch.layout.json`; this is documented.

### `c4 diff`

The older revision is extracted as the file's folder only. A mapping file outside that folder is resolved against the extracted tree, and its absence is reported clearly.

## Tickets, in order

1. **Split `samples/`** into `structurizr/` and `calm/`. No behaviour change.
   - **Repoint:** Playwright's server root to `samples/structurizr/`, so the ~90 relative paths in `e2e/` stay as they are; `icons/` and `brand/` move with it; the ~15 test modules' `SAMPLES` constants; the CI lint loop; `diagrams.yml`; `pages.yml`; `action.yml`; `website/build.py` (`EXAMPLE_WORKSPACE`, `BLOB_URL`); `test_lint_schema_json.py`; skills and agents; CLAUDE.md; README; docs.
   - **New guard test:** sample lists are non-empty. A non-recursive glob would otherwise skip and stay green.
   - **Note in next-steps:** local layout files don't move with `git mv`.
2. **`sources.py`**: `detect_format`, `LoadedSource`, every dispatch site routed through it, other JSON listed as data (D3), and the `/api/check` JSON fix. CALM is detected but answers "not yet supported".
3. **CALM document, locator, reader and structural checks.**
   - `c4 check` reports CALM errors with lines.
   - FINOS samples, licence and NOTICE vendored into `samples/calm/`.
   - Recorded `calm` outputs (D2).
4. **Projection with the default mapping, and the created views.**
   - Ids, safe keys, metadata → properties, controls in three forms, flows.
   - Diagnostics for everything dropped.
   - Golden comparison against `docify`.
   - `samples/calm` lint config (D5).
   - A pytest that every created view of every CALM sample has nodes.
   - `lint`, `render`, `publish`, `diff`, `impact` and `list-views` work end to end.
4b. **Group endpoints** (D1): model, `view_graph`, `diagram-core` (Studio and `c4 render`), lint/impact/diff, Structurizr export diagnostic, bundles rebuilt.
5. **Studio read-only**: server guards, SPA gating, badge, go-to-definition, a CALM Playwright spec (read-only editor, layout saved), bundle rebuilt.
6. **Export `--format calm`**, with round-trip tests and docs. Independent of 5.
7. **Custom mapping files**: the mapping key and option documented, mapping file watched, `views` section, `diff` handling.
8. **`detailed-architecture` drill-down** in the SPA.
9. **`calm validate` bridge** and `c4 lint --calm-pattern`.
10. **Prose docs**:
    - a "CALM" site page and getting-started mention;
    - the upgrade guide and parity notes;
    - CLAUDE.md and next-steps.

    The VS Code extension is deferred (D4) and recorded there.

## Where CI could go green over a broken app

Each of these is guarded by a ticket above:

- An empty sample glob (ticket 1).
- An editable CALM buffer, or DSL errors shown on CALM (ticket 5's spec).
- CALM views that build but draw nothing. The Python job has no Node, so render tests skip (ticket 4's graph-payload test).
