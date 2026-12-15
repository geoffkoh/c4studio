# FINOS CALM

[FINOS CALM](https://calm.finos.org/) (Common Architecture Language Model) describes an architecture as JSON: nodes, the relationships between them, the flows across them, and the controls that apply. c4studio reads a CALM architecture the way it reads a Structurizr workspace. It draws the architecture as C4 diagrams in the Studio, renders and publishes it, checks it, and can export a Structurizr model to CALM.

```bash
c4 webapp architectures/                 # browse and arrange CALM files beside DSL ones
c4 render payments.architecture.json -o diagrams/
c4 check payments.architecture.json
c4 lint payments.architecture.json --calm-pattern payments.pattern.json
c4 export shop.dsl --format calm -o shop.architecture.json
```

c4studio recognises a CALM file by what is in it, not by its name: a `.json` file with `nodes` or `relationships` is a CALM architecture. CALM releases 1.0 to 1.4 are read. Patterns, standalone flow files and control files are not architectures, and the Studio lists them as editable JSON.

## How an architecture becomes C4

c4studio uses FINOS's default C4 mapping, the one `calm docify` and CALM Hub use, so an architecture draws the same here as in FINOS's own tools.

| CALM | C4 |
| --- | --- |
| `actor` node | Person |
| `system` node | Software system |
| `service`, `database`, `webclient`, `data-asset`, `ldap` node | Container |
| `ecosystem` node | Group, drawn as a boundary around what it holds |
| `network` node | Deployment node, or an infrastructure node when it hosts nothing |
| Any other node type | Software system |
| `composed-of` | Containment: a container inside its system, a component inside its container |
| `deployed-in` | Deployment: what runs on which host |
| `connects`, `interacts` | Relationships, labelled with their description |
| Flow | Dynamic view, one step per transition |
| Control | A tag and properties on the element, and a perspective you can show |

A node nested in another node of the same level is drawn one level down: a service composed of services draws them as its components. Containers that no system holds are gathered into one software system named after the architecture. When the architecture has any ecosystem, whatever lies outside every ecosystem is drawn as external. A relationship can end at an ecosystem, and is drawn to its boundary. Metadata, interfaces and controls appear in the element's properties in the Studio's details card.

Anything that cannot be drawn as written is reported and left out, never guessed: a node nested in two places, a relationship to a node type the mapping hides, a flow step on a relationship that is not drawn.

### The views

CALM has no views of its own, so c4studio creates the standard C4 set:

- the system landscape;
- a system context view for each system, when there is more than one;
- a container view for each system that has containers;
- a component view for each container with at least two components;
- a deployment view, when anything is deployed in anything;
- a dynamic view for each flow.

View keys come from node and flow ids, so an arrangement you save stays attached to its view when the file changes. To have fewer views, list the ones you want in the architecture's metadata with `c4studio.calm.viewFamilies`. To map node types your own way, name a C4 mapping file with `c4studio.calm.mappingFile`. Both are described in [Custom properties](extensions.html#finos-calm-architectures-c4studiocalmmappingfile-and-c4studiocalmviewfamilies).

## In the Studio

Open a folder of CALM files with `c4 webapp`, and pick one in the file tree, where it carries a **CALM** tag. A CALM architecture is **read-only** in the Studio. The top bar says so, and the source opens as highlighted JSON that cannot be typed into: CALM's structural keys, each `unique-id` and the ids that refer to it, and each `node-type` stand out. Edit the file in your own editor and the Studio reloads it. Everything else works as it does for DSL:

- **Arranging.** Move boxes, re-route lines and save named layouts. The arrangement goes in the layout file beside the architecture.
- **Exploring.** The details card shows an element's metadata, interfaces and controls, double-clicking an element jumps to its line in the JSON, and impact shows what depends on it.
- **Detailed architectures.** A node whose `details` name a `detailed-architecture` file has an **Open** button in its card. The detailed architecture opens in place of the current one, and a back button in the top bar returns to it. A detailed architecture named by URL is shown as a link and is not downloaded.

## Checking an architecture

`c4 check` reads an architecture and reports what is wrong with it, each problem at its line: missing fields, ids used twice, relationships to nodes that do not exist, flow steps on unknown relationships, a C4 mapping file that cannot be used. It also reports what the diagrams leave out. It exits non-zero on an error, so it can gate CI.

`c4 lint` applies the usual model checks to the architecture, configured by `c4studio.lint.json` beside it. With `--calm-pattern` it also validates the architecture against a CALM pattern, by running the CALM CLI. See [FINOS CALM patterns](linting.html#finos-calm-patterns---calm-pattern).

`c4 diff` compares an architecture at two git revisions, as it does a DSL model, including a C4 mapping file kept elsewhere in the repository.

## Rendering and publishing

`c4 render`, `c4 publish`, `c4 generate` and `c4 list-views` take a CALM architecture as they take a `.dsl` file. The diagrams match the Studio's, including your saved arrangement.

## Exporting to CALM

`c4 export --format calm` writes a Structurizr model as a CALM architecture that the CALM CLI accepts. See [Exporting to FINOS CALM](cli.html#exporting-to-finos-calm) for how the model is mapped and what is left out. Exporting a file that is already CALM writes it out unchanged.

`c4 export` without `--format` turns a CALM architecture into Structurizr workspace JSON, for Structurizr's own tools. Structurizr cannot end a relationship at a group, so relationships to an ecosystem are left out, with a warning.

## What is not supported yet

- Editing a CALM architecture in the Studio. Use your own editor; the Studio reloads.
- The VS Code extension's preview, which draws Structurizr DSL only.
- Downloading anything a CALM file names by URL, other than through the CALM CLI when you ask `c4 lint` to run it.
