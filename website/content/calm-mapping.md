# C4 mapping and views

A CALM architecture has nodes and relationships, not C4 elements and views. This page covers how c4studio turns one into the other, and how to change the result without changing what the architecture says.

## The default mapping

c4studio uses FINOS's default C4 mapping, the one `calm docify` and CALM Hub use: actors are people, systems are software systems, services, databases and web clients are containers, ecosystems are groups and networks are deployment nodes. The full table is on the [FINOS CALM](calm.html#how-an-architecture-becomes-c4) page.

A few rules decide what goes where:

- **Nesting.** `composed-of` puts a node inside another. A node nested in another node of the same level is drawn one level down: a service composed of services draws them as its components.
- **The implicit system.** Containers that no system holds are gathered into one software system named after the architecture, so they still have a container view.
- **Ecosystems.** An ecosystem is drawn as a boundary around what it holds. When the architecture has any ecosystem, whatever lies outside every ecosystem is drawn as external. A relationship can end at an ecosystem, and is drawn to its boundary.
- **Deployment.** `deployed-in` places nodes on `network` hosts, drawn as one deployment environment.
- **Details.** Metadata, interfaces and controls appear in the element's properties, in the Studio's details card and in published pages.

Anything that cannot be drawn as written is reported and left out, never guessed: a node nested in two places, a relationship to a node type the mapping hides, a flow step on a relationship that is not drawn. `c4 check` lists each one at its line.

## The views

CALM has no views of its own, so c4studio creates the standard C4 set:

- the system landscape;
- a system context view for each system, when there is more than one;
- a container view for each system that has containers;
- a component view for each container with at least two components;
- a deployment view, when anything is deployed in anything;
- a dynamic view for each flow.

View keys come from node and flow ids, so an arrangement you save stays attached to its view when the file changes.

## Choosing views: `c4studio.calm.viewFamilies`

To have fewer views, list the ones you want in the architecture's top-level `metadata`, from `landscape`, `context`, `containers`, `components`, `deployment` and `flows`. All of them are created when the key is absent. CALM tools ignore metadata they do not know, so the file stays valid CALM.

```json
{
  "metadata": {
    "c4studio.calm.viewFamilies": ["landscape", "containers", "flows"]
  },
  "nodes": [ ... ]
}
```

## Views of your own: `c4studio.calm.views`

For what the standard views do not show, such as the path from a requirement to its test, or only what a project changes, define a view in the architecture's `metadata`:

```json
{
  "metadata": {
    "c4studio.calm.views": [
      {
        "key": "traceability",
        "type": "landscape",
        "title": "From requirement to test",
        "include": ["payments-hub", "tag:Requirement", "tag:Test"],
        "direction": "lr"
      },
      {
        "key": "change",
        "type": "containers",
        "scope": "payments-hub",
        "include": ["*", "tag:Retiring"],
        "properties": { "c4studio.glyphs.hide": "none" }
      }
    ]
  },
  "nodes": [ ... ]
}
```

| Field | What it is |
| --- | --- |
| `key` | Required. The view's name in the Studio, in file names and in links: letters, digits, `-` and `_`. |
| `type` | Required. `landscape`, `context`, `containers`, `components` or `deployment`. |
| `scope` | The node the view is of: a system for `context` and `containers`, a container for `components`. It can be left out when there is only one it could be. A landscape has none. |
| `include` | What to show: node ids, `tag:Name` for every node with that [tag](notation.html), `group:Name` for every node in that group, and `*` for what the standard view of that type shows. Left out, it is `*`. |
| `exclude` | What to leave out, written the same way. It also takes a relationship's `unique-id`, and `tag:Name` leaves out the relationships with that tag as well as the nodes. |
| `title`, `description` | Words for the view. The title is the key when you give none. |
| `direction` | `tb`, `bt`, `lr` or `rl`: which way the layout goes. |
| `properties` | [View properties](extensions.html), such as `c4studio.legend.mode`. |

A tag or a group finds only what the type of view shows, so a landscape of `tag:Payments` has the systems and not their containers. A node you name by its id is always drawn.

A relationship is drawn when both its ends are. To keep the two nodes and lose the line between them, exclude the relationship:

```json
"exclude": ["web-sends-metrics", "tag:Monitoring"]
```

A view with the key of a standard one takes its place, and keeps the arrangement you saved. To define them all yourself, set `c4studio.calm.viewFamilies` to an empty list. `c4 check` and the Studio report a definition that cannot be drawn, and draw the rest.

## Zones and other groups: `c4studio.group`

CALM has no word for a set of nodes that belong together inside a system. Name one in a node's `metadata`, and every node with the same name is drawn inside one boundary:

```json
{
  "unique-id": "payment-router",
  "node-type": "service",
  "name": "Payment router",
  "description": "Picks a scheme and sends the payment.",
  "metadata": { "c4studio.group": "Payments network" }
}
```

A `/` puts one group inside another: `Data centre/Payments network`. The boundary is a group like any other, so a theme's `Group` rule [styles it](notation.html#boundaries). `c4 export --format calm` writes a Structurizr model's groups this way.

## Your own mapping: `c4studio.calm.mappingFile`

When your architectures use node types of their own, such as `message-queue` or `partner`, name a C4 mapping file in the architecture's `metadata`, by a path relative to the architecture:

```json
{
  "metadata": {
    "c4studio.calm.mappingFile": "mappings/acme.c4-mapping.json"
  },
  "nodes": [ ... ]
}
```

The file is FINOS's own format, checked by the same rules, so `calm docify --c4-mapping` accepts the same file:

```json
{
  "unique-id": "acme-c4-mapping",
  "extends": "https://calm.finos.org/standards/c4/1.1/calm-default.c4-mapping.json",
  "node-types": {
    "message-queue": "container",
    "partner": { "kind": "software-system", "external": true },
    "monitoring": "hidden"
  },
  "nesting": "demote"
}
```

Each entry maps a node type to `person`, `software-system`, `container`, `component`, `deployment-node`, `enterprise-boundary` or `hidden`; `external: true` draws that type outside the enterprise.

- **`extends`.** A mapping that extends FINOS's default only lists what differs from it. One that does not names every type it maps, and any other type is a software system, as in FINOS's tools. `extends` can also name another mapping file, by a `file:` URI or, in c4studio only, a relative path.
- **Nothing is downloaded.** A URL other than FINOS's default is reported, not fetched.
- **It stays live.** The Studio reloads when the mapping file changes, and `c4 diff` reads the mapping as it was at each revision, even when it is kept elsewhere in the repository.

A mapping file that cannot be used is reported by `c4 check`, each mistake at its line, and the architecture is drawn with the default mapping meanwhile.

## Styling with a theme: `c4studio.calm.theme`

CALM describes an architecture, not how it looks, so it has no styles of its own. To give your diagrams house colours, shapes and icons, name a Structurizr theme file in the architecture's `metadata`, by a path relative to the architecture. Name several with a list; they apply in order.

```json
{
  "metadata": {
    "c4studio.calm.theme": "../house/theme.json"
  },
  "nodes": [ ... ]
}
```

A theme matches elements by tag, and every element drawn from CALM carries two kinds:

| Tag | On |
| --- | --- |
| `CALM:<node-type>` | Every element, by its node type: `CALM:database`, `CALM:service`, `CALM:actor`, or one of your own such as `CALM:message-queue` |
| `CALM:control:<id>` | Every element and relationship a control applies to, such as `CALM:control:pci` |

The theme is the same JSON file a Structurizr workspace names with `theme <file>`, so one house theme can style both. Give it an entry for each language's tag:

```json
{
  "name": "House",
  "elements": [
    { "tag": "Database", "shape": "Cylinder", "background": "#1168bd", "color": "#ffffff" },
    { "tag": "CALM:database", "shape": "Cylinder", "background": "#1168bd", "color": "#ffffff" },
    { "tag": "CALM:service", "background": "#438dd5", "color": "#ffffff", "icon": "icons/service.svg" },
    { "tag": "CALM:control:pci", "border": "Dashed", "stroke": "#d9480f" }
  ],
  "relationships": [
    { "tag": "CALM:control:pci", "color": "#d9480f" }
  ]
}
```

- An `icon` is relative to the theme file and embedded into the diagram, so a theme folder can be copied around as a unit and diagrams need no network.
- The theme is a file. A theme named by URL is not downloaded, like everything else a CALM file names by URL; save it beside your architectures instead.
- A theme file that is missing or is not a valid theme is a warning from `c4 check`, at its line, and the diagrams draw without it.
- The Studio reloads when the theme file changes, and `c4 diff` reads the theme as it was at the older revision.

### Tags and settings of your own: `c4studio.tags`

CALM has no tags, so a rule above reaches every node of a type or under a control. To style one node or relationship differently, give it tags in its `metadata`, and write a theme rule for the tag:

```json
{
  "unique-id": "payments-gateway",
  "node-type": "service",
  "name": "Payments gateway",
  "description": "Takes card payments",
  "metadata": {
    "c4studio.tags": ["Third party", "Critical"]
  }
}
```

A list or comma-separated text both work. The tags follow the ones in the table, so a rule for one of yours wins over `CALM:service`.

Any other [`c4studio.*` property](extensions.html) a DSL workspace can give an element or a relationship goes in `metadata` the same way, under its own name. `{"c4studio": {"tags": "Critical"}}` means the same as `{"c4studio.tags": "Critical"}`.

### Recolouring from the Studio

The details card's **Edit style** writes to the theme, never to the architecture: CALM tools reject fields they do not know. Pick an element and change its background, text, border or icon, and the change applies to every element of its node type (`CALM:service`) or to the rule that already paints it. The rule goes in the last theme file that has one for that tag, or else the last theme file named. With no theme named, the Studio creates `<name>.theme.json` beside the architecture and adds `c4studio.calm.theme` to its `metadata`.

A theme file can be shared with other workspaces, DSL or CALM, so the card names the file it edits and says that the change shows wherever that theme is used. One element cannot be recoloured on its own, because CALM has no tags to give it; a theme file outside the folder the Studio serves is edited where it lives.
