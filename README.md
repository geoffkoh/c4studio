# c4studio

**Architecture as code, drawn as C4 diagrams.** Keep your architecture in
text files in git, written in [Structurizr DSL](https://docs.structurizr.com/dsl)
or [FINOS CALM](https://calm.finos.org/), and c4studio draws them as C4
diagrams, checks them against your standards, shows what changed in a pull
request, and publishes them as a website. A local-first **Studio** puts the
diagram beside the text.

**Documentation: [geoffkoh.github.io/c4studio](https://geoffkoh.github.io/c4studio/)**
— guides, the DSL reference, and tutorials for
[Structurizr DSL](https://geoffkoh.github.io/c4studio/tutorial.html),
[FINOS CALM](https://geoffkoh.github.io/c4studio/tutorial-calm.html) and
[publishing a site](https://geoffkoh.github.io/c4studio/tutorial-publishing.html).
Published examples:
[a retail bank](https://geoffkoh.github.io/c4studio/example-bank/index.html),
[a payments hub in CALM](https://geoffkoh.github.io/c4studio/example-calm/index.html),
[the tutorials' shop](https://geoffkoh.github.io/c4studio/example-shop/index.html) and
[c4studio itself](https://geoffkoh.github.io/c4studio/example/index.html).

## Install
Published on PyPI as **`c4studio`**; the import package is `c4studio`
and the command is `c4`:

```bash
pipx install c4studio          # or: pip install c4studio
c4 new my-architecture.dsl     # start from a template
c4 webapp my-architecture.dsl  # edit it, and see it
c4 webapp architectures/       # or see the FINOS CALM files you already have

# or run without installing:
uvx --from c4studio c4 webapp my-architecture.dsl
```

Requires Python 3.13+ (uv/uvx can provision it automatically).

## Features

**Two architecture-as-code languages, one toolchain.** Every command, the
Studio and CI work the same on either:

- ✅ **Structurizr DSL and workspace JSON**: the full C4 metamodel, with
  deployment, dynamic views, styles, themes and perspectives
- ✅ **FINOS CALM architectures** (1.0–1.4): drawn as C4 by FINOS's own
  mapping, with views created for you, your own C4 mapping files, and
  validation against CALM patterns
- ✅ **Export either way**: Structurizr JSON, or a CALM architecture

**See it.**

- ✅ **The Studio**: a local web app with the diagram beside the text.
  Highlighting, autocomplete and live diagnostics for the DSL and for CALM
  JSON, where completion knows CALM's keys and your ids, F12 goes to a
  definition and F2 renames an id everywhere
- ✅ **Diagrams you can arrange**: drag, align, re-route lines and keep
  named layouts, saved beside the model and never in it
- ✅ **Two layout engines**: dagre, or ELK for right-angled lines routed
  around the boxes with labels beside them
- ✅ **Perspectives and impact**: show security, ownership or a CALM
  control over any diagram, or ask what one change touches
- ✅ **Headless SVG rendering** and **Mermaid** generation for
  docs-as-code, and a **published static site** of every view

**Keep it right.**

- ✅ **`c4 check`**: problems at their line, for DSL and CALM alike
- ✅ **`c4 lint`**: orphans, missing descriptions, duplicate relationships,
  styles that match nothing, and **model rules of your own** as a JSON
  schema ("every firewall rule has an id"), marked on the diagram
- ✅ **`c4 diff`**: what changed between two git revisions, and which views
  a reviewer should look at again
- ✅ **A GitHub Action** to render, diff and publish on every pull request
- ⚙️ Optional AI assistant — off by default, and the only feature that
  sends your model anywhere

## FINOS CALM

c4studio reads a [FINOS CALM](https://calm.finos.org/) architecture the way
it reads a DSL model, recognising it by its content:

```bash
c4 webapp architectures/                       # draw, arrange and edit CALM files
c4 check payments.architecture.json            # each problem at its line
c4 lint payments.architecture.json --calm-pattern payments.pattern.json
c4 publish payments.architecture.json -o site/
c4 export shop.dsl --format calm -o shop.architecture.json
```

Node types map to C4 by FINOS's default mapping, the one `calm docify` uses,
or by a mapping file of your own named in the architecture's metadata
(`c4studio.calm.mappingFile`). The Studio edits CALM as JSON, saving exactly
what you typed, and recolours it through a theme file
(`c4studio.calm.theme`); a file another tool generates can lock itself with
`c4studio.calm.readOnly`. Pattern validation runs the FINOS CALM CLI
when you ask for it; c4studio itself never downloads anything. See the
[FINOS CALM guide](https://geoffkoh.github.io/c4studio/calm.html).

## Studio — the web app
A React (Vite + TypeScript) single-page app, served by a FastAPI backend and
launched from the CLI. It loads DSL/JSON from disk, renders each view as an
interactive [React Flow](https://reactflow.dev/) graph, and — since 0.3.0 —
lets you write the DSL that produces them.

```bash
uv run c4 webapp samples/          # browse a directory
uv run c4 webapp file.dsl          # preload a single file
uv run c4 webapp samples/ --viewer # read-only, for a kiosk or an embed
# → opens http://127.0.0.1:8090 (use --no-browser to skip, --port to change)
```

[`samples/README.md`](samples/README.md) lists the samples by language and by what
they show.

![The Studio showing a fictional bank's card platform in context, with the
Card Platform selected and its details card open](https://raw.githubusercontent.com/geoffkoh/c4studio/main/website/assets/studio.jpg)

### Studio and Viewer

| | Command | Behaviour |
| --- | --- | --- |
| **Studio** | `c4 webapp <path>` | Browse, edit, save, create. **The default.** |
| **Viewer** | `c4 webapp <path> --viewer` | No DSL writes — the routes answer 403. Layout dragging and group collapse still persist. |

> **Upgrading from 0.2.0?** `c4 webapp` used to be read-only and is now
> writable. If you point it at anything public-facing, add `--viewer`. The
> guarantee lives on the server, so it holds against a crafted request and
> not merely a hidden button.

### Editing

The source editor is a [CodeMirror 6](https://codemirror.net/) panel that
opens beside the diagram — from the **Source** button at the right of the
top bar, the `e` key, the rail on the diagram's right edge, or *Open in
Source* on any element. The diagram stays put while it opens, and a ● on
the button marks unsaved work behind a closed editor.

- **Syntax highlighting and autocomplete** for DSL keywords, your own element
  identifiers, and view keys — drawn from the loaded workspace, so it knows
  what you have actually defined.
- **Diagnostics as you type**, from the same parser the CLI uses. Invalid DSL
  still saves: an editor that refuses to save mid-thought is unusable.
- **⌘S / Ctrl+S saves**, and the diagram re-renders from the text. Saving is
  the render trigger — the same live-reload loop an external editor drives.
- **Conflict detection.** If a file changed on disk since you opened it, the
  save stops and offers you both sides rather than overwriting.
- **A searchable file tree** covering every source under the root, including
  `!include` fragments, with right-click to create, rename or delete.
- **New workspaces from templates** — `minimal`, `system-context`, `full-c4`
  or `deployment`.

The diagram is a preview of the text, never the other way round: c4studio
never generates DSL from the model, so your comments, formatting and
`!include` structure are yours.

Select several nodes (Shift+drag, or ⌘/Ctrl+click) to align or distribute
them from the toolbar that appears, and nudge a selection with the arrow
keys — 10px with Shift. Everything persists to the layout file (`<workspace>.layout.json`).

Pass a directory to browse and load any DSL, workspace JSON or CALM file from the
in-app file picker, or a single file to preload it. The element tree and
per-view graph come from the parser and `graph/view_graph`;
`systemLandscape`, `systemContext`, `container`, `component`, `dynamic`
and `deployment` views all render as interactive graphs (other view
types are flagged "not renderable yet").

The **Explorer** tab renders the entire static model as one graph —
independent of any curated view — at a selectable abstraction level
(systems / containers / components), with search across every element
(press `/`), and a details panel showing an element's metadata,
relationships, the views it appears in (click to jump) and a
show-definition link that opens the source editor.

The built SPA ships inside the package (`c4studio/webapp/static/`),
so end users need no Node toolchain. To rebuild the frontend after
changes (requires Node 20.19+ or 22.12+, what Vite asks for — distinct
from the Node 18+ that `c4 render` needs at runtime, below):

The frontend is an npm workspace: `packages/diagram-core` holds the
diagram layer (layout, node/edge components, image export) and
`frontend/` is the SPA that consumes it, so build from the repo root.

```bash
npm install
npm run build          # diagram-core, then the SPA
                       # outputs to src/c4studio/webapp/static/
# dev loop: `npm run dev --workspace c4studio-frontend`
#           (Vite :5173, proxies /api → :8090) alongside
#           `uv run c4 webapp samples/ --no-browser`
```

> **Security**: the web app has no authentication and is intended for local
> use on `127.0.0.1`. It is local-first by design — single user, no server,
> no accounts — and sharing happens through git and generated artifacts.
> The one exception is the assistant, which is off unless you pass
> `--assistant`.

### Tests

```bash
uv run pytest                      # full suite
uv run pytest tests/test_webapp    # web app tests only
```

## Starter templates
```bash
uv run c4 new                             # workspace.dsl, minimal
uv run c4 new arch.dsl --template full-c4 --name "Acme Platform"
uv run c4 new arch.architecture.json      # the same starters in FINOS CALM
uv run c4 new --list                      # what is available
```

| Template | What it shows |
| --- | --- |
| `minimal` | One person, one system, one view — the smallest thing that renders |
| `system-context` | A system in its context: who uses it, what it depends on |
| `full-c4` | Context, containers and components, drillable in the viewer |
| `deployment` | Containers mapped onto the infrastructure that runs them |

Existing files are never overwritten without `--force`.

## Assistant (optional, off by default)
c4studio is local-first: your model stays on your machine unless you
switch the assistant on. The one thing it does over the network by itself
is fetch the theme, icon and logo URLs a workspace names, as Structurizr
does.

```bash
pip install 'c4studio[assistant]'
export ANTHROPIC_API_KEY=...
uv run c4 webapp samples/ --assistant
```

The **Assistant** button opens a chat window that floats over the Studio,
so you can ask about a diagram with the editor closed. Ask a question and
get an answer; ask for a change and the reply comes with a **diff**, which
you apply or reject. Applying only changes the editor — nothing is written
until you save.

**What leaves your machine:** the workspace source, including unsaved
changes; after the first message, only the files that changed. Each reply
says how many files were sent. Without `--assistant` the endpoints answer 403; the API key is
read from the environment at the moment of use and is never stored, logged
or sent back. A default install pulls in no extra dependency and behaves
exactly as it did before.

## Python API

c4studio is a library as well as an app: the parser, the model and the
generators are importable, and the web app is one consumer of them.

```python
from c4studio.models import Workspace, Person, SoftwareSystem, Container, Relationship, View, ViewType

# Create workspace
ws = Workspace(
    name="My Architecture",
    description="System architecture model"
)

# Define people and systems
user = Person(id="user", name="User")
system = SoftwareSystem(id="sys", name="System")
ws.people.append(user)
ws.software_systems.append(system)

# Add relationship
rel = Relationship(
    source_id="user",
    destination_id="sys",
    description="Uses"
)
ws.relationships.append(rel)

# Create view
view = View(type=ViewType.SYSTEM_CONTEXT, key="context")
ws.views.append(view)
```

## Parsing
Parse Structurizr DSL or JSON files:

```python
from c4studio.parser.dsl import parse_dsl_file
from c4studio.parser.json_parser import parse_json_file

# Parse DSL
ws = parse_dsl_file("architecture.dsl")

# Parse JSON
ws = parse_json_file("workspace.json")
```

## Diagram Generation
Two Mermaid targets, both rendering from the same view graph — so what they
show matches the web app's view semantics exactly:

| Target | Syntax | Covers |
| --- | --- | --- |
| `MermaidGenerator` | `C4Context` / `C4Container` / `C4Component` | system landscape, system context, container, component views |
| `FlowchartGenerator` | `flowchart` + `subgraph` | all of the above **plus** dynamic, deployment and filtered views |

Mermaid's C4 diagram types are experimental upstream and lay out poorly on
dense models, and GitHub pins its own Mermaid version — so prefer the
flowchart target for anything rendered on GitHub or in a wiki.

```python
from c4studio.generators import FlowchartGenerator, MermaidGenerator

for view_name, mermaid_code in MermaidGenerator(ws).generate_all().items():
    print(f"{view_name}:\n{mermaid_code}\n")

# Or the flowchart target, which renders every view type:
diagrams = FlowchartGenerator(ws).generate_all()
```

From the CLI:

```bash
uv run c4 generate architecture.dsl                     # C4 (default)
uv run c4 generate architecture.dsl -f flowchart        # flowchart
uv run c4 generate architecture.dsl -f flowchart -o out # one .mmd per view
```

## Perspectives
A perspective is a named annotation you hang on elements and
relationships — security, ownership, cost, anything — and then **show over
the diagram**. What carries it keeps its place and gets a badge with its
value; everything else fades. The legend follows, listing the values
rather than the element styles the diagram is no longer painted with.

```
api = container "Payments API" "Authorises and captures." "Python, FastAPI" {
    perspectives {
        "security" "mTLS to the ledger, PCI DSS scope." "High"
    }
}
```

![A Resilience perspective shown over a system context diagram: each
system badged Tier 1, Tier 2 or Tier 3 and coloured by tier, the external
payment scheme faded, and a legend of the values](https://raw.githubusercontent.com/geoffkoh/c4studio/main/docs/images/perspective-overlay.png)

Colour comes from ordinary styles, matched on the perspective and
optionally on its value:

```
element "Perspective:security[value==High]" {
    background #2e7d32
    color #ffffff
}
```

The same overlay is available everywhere the diagram is:

```bash
uv run c4 render architecture.dsl --perspective security -o diagrams/
```

and in the VS Code preview through **C4Studio: Show Perspective…**. A
perspective carrying a `url` instead of a value has that value **read
live** — off by default, because the addresses come from the workspace
file; `c4 webapp --dynamic-perspectives` turns it on.

## Publish a site
Turn the model into something people read without installing anything:

```bash
uv run c4 publish architecture.dsl -o site/
```

Every view becomes its own page — not one page with a switcher, so a link
to a diagram survives being pasted into a ticket — with the `!docs` prose
and the ADRs beside them and navigation between. The result is
**self-contained**: diagrams are inlined SVG and theme icons are embedded
as `data:` URIs, so it works from a `file://` path, on an air-gapped
machine, or on any static host.

Published diagrams follow the layout you arranged in the Studio
(`--no-layout` for a fresh one), and `--perspective security` draws the
whole site through one perspective.

What the site holds comes from a **template**: `default`, the sidebar
site; `architecture-view`, tabs from capabilities to decisions; and
`architecture-portal`, a dashboard, capability maps, requirements, data
flow and lineage, and diagrams you can zoom and click, with every detail
in a panel at the side. Themes restyle any of them, and a template of
your own is a few lines of YAML. See
[Publishing a site](https://geoffkoh.github.io/c4studio/publishing.html)
and the [portal example](https://geoffkoh.github.io/c4studio/example-bank/index.html).

![A published portal's front page: counts, capability coverage, the status
of requirements and decisions, and the key views](https://raw.githubusercontent.com/geoffkoh/c4studio/main/docs/images/publish-dashboard.jpg)

To publish on every merge, add the site to a Pages workflow (the
[complete workflow](https://geoffkoh.github.io/c4studio/ci.html#publish-the-model-to-github-pages),
with its permissions, is on the site):

```yaml
- uses: actions/checkout@v7
- uses: actions/setup-node@v7      # c4 publish draws SVG with Node
  with:
    node-version: 20
- uses: actions/setup-python@v7    # runners default to an older Python
  with:
    python-version: "3.13"
- run: pip install c4studio
- run: c4 publish architecture.dsl -o site/
- uses: actions/upload-pages-artifact@v5
  with:
    path: site/
- uses: actions/deploy-pages@v5
```

## What changed (`c4 diff`)
A pull request that changes the architecture should say what it changed:

```bash
uv run c4 diff architecture.dsl                     # working tree vs HEAD
uv run c4 diff architecture.dsl --from main --to HEAD --json
```

Elements and relationships added, removed and changed — and **the views a
reviewer has to look at again**. A comment-only edit produces nothing,
which is the signal worth having.

Renaming an element that has an alias is reported as a change. Renaming
one *without* an alias reads as a removal and an addition, because its id
comes from its name and nothing ties the two together; when a removal and
an addition share a name, the pair is flagged as a **possible** rename
rather than assumed. A diff that invents a rename hides a deletion.

### On every pull request

`c4 diff` needs no Node, so a short workflow can post the answer on each
pull request that touches the model, updating its own comment on every
push rather than adding one per push:

```yaml
name: Architecture diff

on:
  pull_request:
    paths:
      - "architecture/**"

permissions:
  contents: read
  pull-requests: write # to comment

jobs:
  diff:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
        with:
          fetch-depth: 0 # c4 diff reads the base revision from git history

      - uses: actions/setup-python@v7 # runners default to an older Python
        with:
          python-version: "3.13"

      - run: pip install c4studio # no Node needed: diff compares models

      - name: Diff the model against the target branch
        env:
          BASE: origin/${{ github.base_ref }}
        run: |
          {
            echo "### Architecture changes"
            echo
            echo '```text'
            # A failure is shown rather than failing the job: a workspace
            # the base branch does not have yet cannot be compared.
            c4 diff architecture/workspace.dsl --from "$BASE" --to HEAD 2>&1 \
              || echo "c4 diff could not compare these revisions (exit $?)"
            echo '```'
          } > architecture-diff.md
          # The job summary works where a comment cannot: a pull request
          # from a fork gets a read-only token.
          cat architecture-diff.md >> "$GITHUB_STEP_SUMMARY"

      - name: Comment on the pull request
        env:
          GH_TOKEN: ${{ github.token }}
          PR: ${{ github.event.pull_request.number }}
        run: gh pr comment "$PR" --body-file architecture-diff.md --edit-last --create-if-none
```

It reads the base branch from git history, hence `fetch-depth: 0`. A
workspace the base branch does not have yet cannot be compared, and the
comment says so instead of failing the job. `--edit-last` edits the
latest comment made with the workflow's token, so keep this the only
step that comments with it — or give it a token of its own. Diagrams are
the action's job (`mode: comment`); this posts the model change, which is
what a reviewer needs before looking at any of them.

## Impact analysis
What else is involved when one element changes — asked of the model
rather than of whoever remembers:

```bash
uv run c4 impact architecture.dsl paymentsApi
uv run c4 impact architecture.dsl paymentsApi --json --depth 2
```

Dependents (what reaches it, and so may break when it changes),
dependencies (what it reaches, and so may break it), each with how many
relationships away it is, plus **the views that draw it** — so a change
advisory board knows which diagrams to open.

Containment counts in both directions: a relationship declared against a
container is one its software system takes part in, which is the same
rule the views apply when they lift an edge to the nearest visible
ancestor. An answer that ignored the hierarchy would disagree with the
diagrams it is about.

The same answer is on the Diagrams page: select an element, open its
details (`i`), and choose **Show impact**. The view repaints — the element
and whatever contains it marked *Changed*, what depends on it and what it
depends on in their own colours, the rest faded — and the card gives the
model-wide counts and how many views draw it. It stays on as you move
between views; the chip in the toolbar clears it, and choosing a
perspective replaces it.

## Model standards (`c4 lint`)
Where `c4 check` asks whether a file parses, `c4 lint` asks whether it is
a good model — the review comments someone would otherwise have to make
every time:

```bash
uv run c4 lint architecture.dsl
```

Orphaned elements, missing descriptions and technologies, relationships
declared twice, and styles whose tag nothing carries (invisible
otherwise, because the legend only lists styles in use). Every finding is
a warning — a model that breaks a house style still parses and renders —
so the **exit code** is what gates CI: 1 on any finding, `--exit-zero` to
report without failing on a model nobody has linted before.

Configure it in `c4studio.lint.json` beside the workspace:

```json
{"ignore": ["missing-technology"], "naming": {"container": "^[A-Z]"}}
```

`--json` emits the same shape editors already read, so findings land in
the Studio's problems list and the VS Code Problems panel.

**Rules of your own.** A workspace can name a model schema, a JSON file of
house rules, with the `c4studio.schema` property: "every container has a
`team` property", "every line leaving a firewall carries `fw.ruleId`",
"everything listening on a port is reached through a firewall rule". A
rule marked `error` fails `c4 lint` even under `--exit-zero`, and the
Studio lists the findings and marks each element that fails. See
[Linting and model rules](https://geoffkoh.github.io/c4studio/linting.html).

## Headless SVG Rendering
`c4 render` draws diagrams as standalone SVG with no browser
and no server — for CI, docs-as-code pipelines and static sites. Layout is
the same code the web app runs, so positions match what you see in the
viewer, including any layout you have saved for a view. The Studio is the
reference for everything else too: box heights, shapes, lines, labels and
the legend are drawn as the canvas draws them, and a browser test holds
the two together on the samples built for it, in
`samples/structurizr/rendering-checks/`.

```bash
uv run c4 render architecture.dsl -o diagrams/   # one .svg per view
uv run c4 render architecture.dsl -v Containers  # one view to stdout
```

Each diagram carries its own title and a legend of the styles it actually
uses, so an exported file explains itself to someone who did not build it.
Pass `--no-title` or `--no-legend` to leave either out.
`--panels Today,Target` draws several views side by side as one SVG.

Auto-layout uses dagre unless a view or the workspace asks for ELK with
the `c4studio.layout.engine` property; `--layout-engine elk` (or `dagre`)
overrides that for one render. ELK also routes the lines around the boxes
and places their labels. It ships inside the package, so it needs nothing
extra installed.

The output is self-contained: no external fonts or stylesheets, and theme
icons (the AWS/Azure/GCP service logos) are fetched once and embedded as
`data:` URIs, so a file renders identically wherever it is opened — even
offline. An icon that cannot be fetched is simply left out.

> **This is the only command that needs [Node.js](https://nodejs.org) 18+**
> (the renderer is bundled into the wheel, so there is no `npm install`).
> Set `C4STUDIO_NODE` if `node` is not on your `PATH`. Parsing,
> Mermaid generation, JSON export and the web app all work without it.

## Workspace JSON Export
Export any workspace (DSL or JSON) back to Structurizr workspace JSON,
round-tripping with structurizr.com, Structurizr Lite, and this package's
own parser:

```bash
uv run c4 export workspace.dsl -o workspace.json
```

Or programmatically via `c4studio.generators.json_export.export_json`.

## GitHub Action
Render the diagrams on every push and pull request, so reviewers see the
architecture change alongside the code change:

```yaml
name: Diagrams
on: [push, pull_request]

jobs:
  render:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: geoffkoh/c4studio@v0.8.1
        id: diagrams
        with:
          workspace: docs/architecture.dsl
      - uses: actions/upload-artifact@v4
        with:
          name: diagrams
          path: ${{ steps.diagrams.outputs.diagrams-path }}
```

| Input | Default | What it does |
| --- | --- | --- |
| `workspace` | *required* | The `.dsl` or `.json` file to render |
| `output` | `diagrams` | Directory for the SVGs, one per view |
| `view` | *(all)* | Render a single view key |
| `mode` | `render` | `render`, `commit` (push the files back when they change) or `comment` (comment on the PR) |
| `version` | `c4studio` | pip requirement to install; `local` uses the checkout |
| `python-version` | `3.13` | Python to set up first — runners still default to an older one than this package needs. Empty string skips the step |

The action checks the workspace before rendering, so a parse error fails
the job with diagnostics rather than a traceback, and sets a `changed`
output. Because rendering is deterministic, `mode: commit` produces no
diff when the model has not changed.

## VS Code Extension
[`editors/vscode/`](./editors/vscode/) ships a VS Code extension with
Structurizr DSL syntax highlighting, problems as you type, and a preview
that draws one view as an SVG beside the editor (via `c4 render`, so no
server and no port), redrawn as you save. *Open in Studio (browser)*
starts the full Studio when you want it. Build and install it locally:

```bash
cd editors/vscode && npm install && npm run package
code --install-extension c4studio-vscode-*.vsix
```

## Diagrams in your own web page
The npm package, also called `c4studio`, draws C4 diagrams in a web page from
Structurizr DSL or FINOS CALM, with two script tags and no server:

```html
<script src="https://cdn.jsdelivr.net/npm/c4studio@0.2/dist/elk.bundled.js"></script>
<script src="https://cdn.jsdelivr.net/npm/c4studio@0.2/dist/c4studio.js"></script>
<script type="application/c4studio">
  ...your workspace, or a CALM architecture...
</script>
```

**[Diagrams in a web page](https://geoffkoh.github.io/c4studio/web-page.html)**
has a diagram you can edit there, and the whole guide. To get the `c4` command
and the Studio, install the Python package instead: `pipx install c4studio`.

## Documentation
The full guide is at **[geoffkoh.github.io/c4studio](https://geoffkoh.github.io/c4studio/)**:
a [Structurizr tutorial](https://geoffkoh.github.io/c4studio/tutorial.html),
[custom properties](https://geoffkoh.github.io/c4studio/extensions.html),
[linting and model rules](https://geoffkoh.github.io/c4studio/linting.html)
and the [upgrade guide](https://geoffkoh.github.io/c4studio/migration.html).
In this repository:

- **[DSL Reference](./docs/dsl-reference.md)** - **How to write DSL for c4studio**: every construct, the `c4studio.*` extensions, and what is ignored. Every example is checked against the parser
- **[DSL Language Support](./docs/dsl-support.md)** - Every keyword in the Structurizr DSL and whether c4studio supports it
- **[Getting Started](./docs/README.md)** - Workflow and common patterns
- **[Studio Editor Plan](./docs/studio-editor-plan.md)** - How the editor was designed and built, and the decisions behind it
- **[Upgrade Guide](./docs/MIGRATION.md)** - What changes between releases, and whether you need to do anything
- **[Compatibility](./docs/compatibility.md)** - What each release promises to keep working, and how something is retired
- **[Changelog](./CHANGELOG.md)** - The headlines of each release
- **[Security](./SECURITY.md)** - How to report a vulnerability, and what c4studio is designed to protect against
- **[Enterprise Roadmap](./docs/roadmap.md)** - The staged forward plan

