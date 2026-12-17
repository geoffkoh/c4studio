# FINOS CALM

[FINOS CALM](https://calm.finos.org/) (Common Architecture Language Model) is architecture as code in JSON. It describes an architecture as nodes, the relationships between them, the flows across them and the controls that apply. c4studio reads a CALM architecture the way it reads a Structurizr DSL model. It draws the architecture as C4 diagrams in the Studio, checks it, renders and publishes it, and compares it across git revisions. It can also write a Structurizr model out as CALM.

You do not need to know Structurizr to use c4studio with CALM. Keep your architectures as CALM files in git, and use c4studio to see them, review them and publish them.

```bash
c4 webapp architectures/                 # browse and arrange CALM files, beside any DSL ones
c4 check payments.architecture.json      # is it well formed? Each problem at its line
c4 render payments.architecture.json -o diagrams/
c4 publish payments.architecture.json -o site/
c4 lint payments.architecture.json --calm-pattern payments.pattern.json
```

c4studio recognises a CALM file by what is in it, not by its name: a `.json` file with `nodes` or `relationships` is a CALM architecture. CALM releases 1.0 to 1.4 are read. Patterns, standalone flow files and control files are not architectures, and the Studio lists them as JSON you can edit.

The pages in this section:

- [C4 mapping and views](calm-mapping.html): how node types become C4 elements, the views c4studio creates, and how to change both.
- [Checking and validating](calm-checks.html): `c4 check`, `c4 lint`, validation against a CALM pattern, and `c4 diff`.
- [Exporting to CALM](calm-export.html): turning a Structurizr model into a CALM architecture, and back.

## A first look

Any CALM architecture will do. Save this as `shop.architecture.json`:

```json
{
  "nodes": [
    { "unique-id": "customer", "node-type": "actor", "name": "Customer",
      "description": "Buys things" },
    { "unique-id": "shop", "node-type": "system", "name": "Shop",
      "description": "The online shop" },
    { "unique-id": "web", "node-type": "webclient", "name": "Web app",
      "description": "What the customer sees" },
    { "unique-id": "orders", "node-type": "database", "name": "Orders",
      "description": "Orders and their state" }
  ],
  "relationships": [
    { "unique-id": "shop-holds", "relationship-type": {
        "composed-of": { "container": "shop", "nodes": ["web", "orders"] } } },
    { "unique-id": "customer-uses-web", "description": "Places orders using",
      "relationship-type": { "interacts": { "actor": "customer", "nodes": ["web"] } } },
    { "unique-id": "web-writes-orders", "description": "Stores orders in",
      "relationship-type": { "connects": {
        "source": { "node": "web" }, "destination": { "node": "orders" } } } }
  ]
}
```

Then open it:

```bash
c4 webapp shop.architecture.json
```

You get a system landscape with the customer and the shop, and a container view of the shop with its web app and database, as C4 diagrams.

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

c4studio creates the standard C4 views for you, because CALM has none of its own. [C4 mapping and views](calm-mapping.html) has the detail, shows how to map node types your own way, and how to style diagrams with a [theme](calm-mapping.html#styling-with-a-theme-c4studiocalmtheme) shared with your Structurizr workspaces.

## In the Studio

Open a folder of CALM files with `c4 webapp`, and pick one in the file tree, where it carries a **CALM** tag. A CALM architecture is **read-only** in the Studio. The top bar says so, and the source opens as highlighted JSON that cannot be typed into: CALM's structural keys, each `unique-id` and the ids that refer to it, and each `node-type` stand out. Edit the file in your own editor and the Studio reloads it. Everything else works as it does for DSL:

- **Arranging.** Move boxes, re-route lines and save named layouts. The arrangement goes in the layout file beside the architecture, never in it.
- **Exploring.** The details card shows an element's metadata, interfaces and controls, double-clicking an element jumps to its line in the JSON, and impact shows what depends on it.
- **Controls as perspectives.** Each control is a perspective you can show over any view, so you can see at a glance what a control covers.
- **Detailed architectures.** A node whose `details` name a `detailed-architecture` file has an **Open** button in its card. The detailed architecture opens in place of the current one, and a back button in the top bar returns to it. A detailed architecture named by URL is shown as a link and is not downloaded.
- **Problems.** What `c4 check` and `c4 lint` would report is listed in the sidebar and marked on the diagram.

## Rendering and publishing

`c4 render`, `c4 publish`, `c4 generate` and `c4 list-views` take a CALM architecture as they take a `.dsl` file. The diagrams match the Studio's, including your saved arrangement. `c4 publish` writes a static site with a page per view and a page per node, where a node's diagram boxes link to the view that zooms into it, ready for GitHub Pages; see [CI and automation](ci.html) for doing that on every merge.

## What is not supported yet

- Editing a CALM architecture in the Studio. Use your own editor; the Studio reloads.
- The VS Code extension's preview, which draws Structurizr DSL only.
- Downloading anything a CALM file names by URL, other than through the CALM CLI when you ask `c4 lint` to run it.
