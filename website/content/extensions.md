# Custom properties

c4studio reads the standard Structurizr DSL. This page covers what it adds on top: a handful of properties that change how diagrams are laid out and drawn, files that sit beside the workspace, and the few places where c4studio behaves differently from Structurizr's own tools.

**Nothing here changes the grammar.** Every addition is either an ordinary Structurizr `properties` entry, which other tools ignore, or a file beside the workspace. A workspace that uses them still opens in structurizr.com, Structurizr Lite or the Structurizr CLI.

## At a glance

| Addition | Kind | What it does |
| --- | --- | --- |
| `c4studio.autolayout` | Element property | Lays out the children of a boundary in their own direction. |
| `c4studio.autolayout.<group>` | View property | The same, for a group inside a view. |
| `c4studio.layout.engine` | View or workspace property | Picks the auto-layout engine: `elk` (default) or `dagre`. |
| `c4studio.legend` | Style property | Replaces the legend label for elements or relationships with that style. |
| `c4studio.badge` | Element style property | Colours the properties badge for elements with that tag. |
| `c4studio.iconTint` | Element style property | Draws a one-colour icon in the box's text colour, or a colour you name. |
| `c4studio.strokeWidth`, `c4studio.thickness` | Style property | Outline and line [widths that are not whole numbers](notation.html#widths-that-are-not-whole-numbers). |
| `c4studio.fill.opacity`, `c4studio.boundary.label`, `c4studio.boundary.style`, `c4studio.boundary.tab` | Style property | How strong a fill is, where a [boundary](notation.html#boundaries)'s label sits, whether it is drawn as a zone, and the colour of a zone's tab. |
| `c4studio.fill.pattern` | Element style property | `hatch` draws [thin slanted lines](notation.html#a-hatched-fill-c4studiofillpattern) over the fill; `none` takes them off. |
| `c4studio.shape` | Element style property | Draws a [shape Structurizr does not have](notation.html#more-shapes-c4studioshape): `Pill`, `Chevron`, `Document`, `Parallelogram`, `Card` or `Node`. |
| `c4studio.arrowhead` | Relationship style property | Which [arrowhead](notation.html#arrowheads-c4studioarrowhead) a line ends in: `filled`, `open`, `hollow` or `none`. |
| `c4studio.tags.show` | Element property | One or two [tags to show in the box](notation.html#tags-in-the-box-c4studiotagsshow), under its type, such as `SaaS, on-prem`. |
| `c4studio.label.id` | Element property | Prints an [identifier above the name](notation.html#an-identifier-above-the-name-c4studiolabelid): `true` for the element's own, or the text to print. |
| `c4studio.proposed` | Element property | `true` draws a [small ring after the name](notation.html#not-agreed-yet-c4studioproposed). |
| `c4studio.color.secondary` | Element style property | The [colour of the smaller text](notation.html#the-smaller-texts-colour-c4studiocolorsecondary): the type, the description and an identifier. |
| `c4studio.initiator` | Relationship property | `source` or `target`: a [dot at the end that starts the exchange](notation.html#who-starts-it-c4studioinitiator). |
| `c4studio.label.color` | Relationship style property | The [colour of a line's label](notation.html#a-lines-label-c4studiolabelcolor): `line` for the line's own, or a colour. |
| `c4studio.ref` | Relationship property | A [number on the line](notation.html#numbered-lines-c4studioref), from 1 to 99, listed in the key with what the relationship says. |
| `c4studio.legend.mode` | View or workspace property | `cues`: the key has [one row per style rule](notation.html#one-row-per-rule-c4studiolegendmode) in use, not one per combination. |
| `${name}` in a view's `title` | View title | Filled in from the [view's or the workspace's properties](notation.html#a-title-from-properties). |
| `c4studio.panels.<name>` | Workspace or `views` property | Names a [set of views to show side by side](notation.html#views-side-by-side), by key, such as `c4studio.panels.Migration`. |
| `c4studio.timeline.view` | CALM timeline metadata | The view to draw of [each moment](notation.html#a-calm-timeline), by key. |
| `c4studio.badges` | Element or relationship property | Short texts, such as record ids, drawn as [badges](notation.html#badges-c4studiobadges). |
| `c4studio.glyph` | Element, relationship or style property | A [small sign](notation.html#signs-in-the-corners-c4studioglyph) for an element's state or change: `?`, `hourglass`, `cross`, `+`, `~` or `-`. |
| `c4studio.glyphs.hide` | View or workspace property | Signs to [leave out of a view](notation.html#leaving-signs-out-of-a-view-c4studioglyphshide), so change markers show only where they matter. |
| `c4studio.type` | Element or style property | [Your own words](notation.html#your-own-words-for-the-type-c4studiotype) for the line under a name: `[L4 function]` for `[Software System]`. |
| `c4studio.boundary.type` | Style property | `false` leaves `[Group]` and the like [off a boundary's label](notation.html#a-label-without-its-type-c4studioboundarytype). |
| `c4studio.tags.protected` | Workspace property | Tags that [every element carrying one shows](notation.html#tags-that-always-show-c4studiotagsprotected), whatever else it shows. |
| `c4studio.highlight` | View or workspace property | [What a view is about](notation.html#what-a-view-is-about-c4studiohighlight): a tag or a list of elements. Everything else is drawn faint. |
| `c4studio.badges.color` | Style property | The colour of those badges, or [colours by prefix](notation.html#badges-c4studiobadges). |
| `c4studio.badges.style` | Style property | Whether they are [filled, outlined or dashed](notation.html#badges-c4studiobadges), for all or by prefix. |
| `c4studio.label.position` | Element style property | `below` puts an element's text [under its shape](notation.html#small-shapes-c4studiolabelposition), as for the events of a business process. |
| Theme files | `theme` with a path | Inlined at parse time, so they work offline. Icons become `data:` URIs. |
| `c4studio.lint.json` | File beside the workspace | Which built-in checks `c4 lint` runs. See [Linting and model rules](linting.html). |
| `c4studio.schema` | Workspace property | Names a model schema: your own rules, such as "every firewall rule has an id", checked by `c4 lint` and marked in the Studio. See [Linting and model rules](linting.html#your-own-rules-a-model-schema). |
| `c4studio.publish.template` | Workspace property | The template `c4 publish` builds the site with: which sections, in what order, in a sidebar or under tabs. |
| `c4studio.publish.theme` | Workspace property | The theme `c4 publish` styles the site with: its colours, type and finish. |
| `c4studio.publish.dataFlow` | Dynamic view property | `"true"` gives the view a page in a published site's data-flow tab. |
| `<workspace>.layout.json` | File beside the workspace | Your arrangement of each view: per-user, never committed. |
| Dynamic perspectives | Behaviour | A perspective's `url` supplies its value live, when you allow it. |
| `c4studio.calm.mappingFile` | CALM architecture metadata | Draws a FINOS CALM architecture with your own C4 mapping file instead of FINOS's default. |
| `c4studio.calm.viewFamilies` | CALM architecture metadata | Which of the created views a CALM architecture gets. |
| `c4studio.calm.views` | CALM architecture metadata | [Views of your own](calm-mapping.html#views-of-your-own-c4studiocalmviews), beside the created ones. |
| `c4studio.group` | CALM node metadata | The [zone or other group](calm-mapping.html#zones-and-other-groups-c4studiogroup) a node is drawn in. |
| `c4studio.calm.theme` | CALM architecture metadata | Styles a CALM architecture with Structurizr theme files, such as a house theme shared with your DSL workspaces. |
| `c4studio.tags` | CALM node or relationship metadata | Gives a node or relationship [tags](calm-mapping.html#tags-and-settings-of-your-own-c4studiotags) for theme rules to match. |
| `c4studio.calm.docs`, `c4studio.calm.adrs`, `c4studio.calm.adrsFormat` | CALM architecture metadata | Adds Markdown documentation and decision records to a CALM architecture. |
| `c4studio.calm.readOnly` | CALM architecture metadata | `true` keeps a generated CALM architecture from being edited in the Studio. |

## Layout direction per boundary: `c4studio.autolayout`

A view's `autoLayout` sets one direction for the whole diagram. A software system or container drawn as a boundary can set its own direction for its children with this property: `tb` (top to bottom), `bt`, `lr` (left to right) or `rl`.

Groups have no properties of their own, so a group's direction goes in the **view's** `properties`, keyed by the group's name.

```dsl
workspace "Layout hints" {
    model {
        user = person "User"
        shop = softwareSystem "Shop" {
            properties {
                "c4studio.autolayout" "lr"
            }
            web = container "Web" "Storefront" "React"
            group "Backend" {
                api = container "API" "Orders" "Python"
                worker = container "Worker" "Fulfilment" "Python"
                db = container "Database" "Orders and stock" "PostgreSQL"
            }
        }
        user -> web "Shops using"
        web -> api "Calls"
        api -> db "Reads and writes"
        worker -> db "Polls"
    }
    views {
        container shop Containers {
            include *
            autoLayout tb
            properties {
                "c4studio.autolayout.Backend" "tb"
            }
        }
    }
}
```

The diagram as a whole runs top to bottom, the Shop boundary arranges its children left to right, and the Backend group stacks its three containers vertically.

## Layout engine: `c4studio.layout.engine`

When a view says `autoLayout`, or you have not arranged it yet, c4studio decides where every box and line goes. It can do that with either of two layout engines, both open-source libraries:

- **ELK** (the Eclipse Layout Kernel), the default, lays out the whole nesting in one pass. It routes each line around the boxes at right angles and places each label beside its line rather than on top of it, which keeps busy views readable, deployment views with deeply nested nodes and long labels such as firewall rules most of all.
- **dagre** lays out one boundary at a time. It is quick and gives compact diagrams for small context and container views. Earlier releases used it by default.

The quickest way to compare them is the Studio's **Reset layout** menu: **With dagre** and **With ELK** redraw the current view with that engine. To make the choice permanent, set the property.

Set the engine for every view in the workspace's `properties`, and override it in a view's own:

```dsl
workspace "Engines" {
    properties {
        "c4studio.layout.engine" "dagre"
    }
    model {
        u = person "User"
        s = softwareSystem "Shop" {
            web = container "Web"
            api = container "API"
        }
        u -> web "Browses"
        web -> api "Calls"
    }
    views {
        systemContext s "Context" {
            include *
            properties {
                "c4studio.layout.engine" "elk"
            }
        }
        container s "Containers" {
            include *
        }
    }
}
```

- `autoLayout` direction and spacing apply under either engine, and so do `c4studio.autolayout` hints.
- Both engines order boxes by the relationships between them. A view where nothing is joined, such as a map of capabilities or a list of systems, is laid out as a grid instead, in the order the model has them, and so is each group in it. Up to three boxes stay in a line, and a boundary with `c4studio.autolayout` keeps to its direction.
- The engine only places what has no saved position. To see a view you have already arranged under the other engine, use **Reset layout → With dagre** (or **With ELK**) in the Studio, or `c4 render --no-layout --layout-engine dagre`.
- A value other than `dagre` or `elk` falls back to ELK, and `c4 lint` reports it.
- ELK's lines are saved with the layout, and `c4 render` draws them too. A line keeps ELK's route until you move or resize a box at either end of it; it then follows the toolbar's line style again. Choosing a line style hands every line back to that style. A route you drag into shape yourself is yours, and stays.
- A line into a boundary with its own `c4studio.autolayout` direction keeps the automatic line, because ELK lays that boundary out on its own and its route stops at the boundary.

## Legend labels: `c4studio.legend`

Every diagram c4studio draws carries a legend of the styles it actually uses. By default a row is labelled with the style's tag. `c4studio.legend` replaces that label with a sentence, which helps when a tag such as `Legacy` or `PCI` means something specific to your organisation.

```dsl
// in: views
styles {
    element "Container" {
        background #438dd5
        color #ffffff
        properties {
            "c4studio.legend" "Something we build and run"
        }
    }
    relationship "Relationship" {
        properties {
            "c4studio.legend" "Synchronous call"
        }
    }
}
```

Elements that share such a text and differ only in shape share a row, drawn as a plain box. Lines that share one and differ only in dash pattern or arrowhead do too.

## Badge colour: `c4studio.badge`

In the Studio, an element that has `properties` shows a small ⓘ badge in its corner. Click it to open the element's details. The badge takes the element's text colour by default. `c4studio.badge` on an **element style** sets it per tag, as `#rgb` or `#rrggbb`. The "i" is drawn black or white, whichever is readable on the colour you choose.

```dsl
// in: views
styles {
    element "Database" {
        shape Cylinder
        properties {
            "c4studio.badge" "#ffcc00"
        }
    }
}
```

A value that is not a hex colour is ignored on the diagram, and `c4 lint` reports it as `invalid-badge-colour`.

## Icon tint: `c4studio.iconTint`

A one-colour glyph, the kind in Tabler or Font Awesome, is drawn black whatever the box, which disappears on a dark fill. `c4studio.iconTint` paints the icon in one colour and keeps its shape:

- `true` uses the element's text colour, so the glyph matches the label;
- a hex colour, such as a brand colour, uses that colour;
- `false` turns off a tint a broader style set.

```dsl
// in: views
styles {
    element "Message Bus" {
        icon "icons/outline/Queue.svg"
        properties {
            "c4studio.iconTint" "true"
        }
    }
}
```

It is opt-in because a multi-colour icon, such as a cloud vendor's, would flatten to a silhouette. The exception is an SVG that paints only in `currentColor`, as Tabler, Lucide and Feather icons do: that colour means "the colour around me", which an image cannot otherwise get, so such an icon is tinted to the text colour without being asked. `false` still turns it off. Exports, `c4 render` and the VS Code preview draw it the same way. Upstream Structurizr ignores the property and draws the icon as it is. Any other value is ignored on the diagram, and `c4 lint` reports it as `invalid-icon-tint`.

## Theme files that work offline

Structurizr themes are usually URLs. c4studio fetches and caches those, and also accepts a **path to a theme file**, resolved against the workspace file:

```dsl
// in: views
theme "themes/corporate.json"
```

A theme file is inlined when the workspace is parsed, and every relative `icon` in it becomes a `data:` URI. Icon paths are relative to the *theme* file, so a theme folder can be copied around whole. Nothing is fetched, so a file theme works offline in the Studio, `c4 render`, `c4 publish` and the VS Code preview.

As with fetched themes, the workspace's own styles always win, whatever order the lines are in. A missing or malformed theme file is a warning (`theme-not-found` or `invalid-theme`) and the diagram renders without it. `c4 lint` does not report a theme's unused tags, because a theme is a library.

## Lint configuration and model rules: `c4studio.lint.json` and `c4studio.schema`

Two files beside the workspace control `c4 lint`:

- **`c4studio.lint.json`** switches the built-in checks on and off, and sets naming conventions.
- **A model schema**, named by the workspace property `c4studio.schema`, holds your own rules: properties, tags and relationships that kinds of element must have, such as "every container names its owning team".

```dsl
workspace "Acme Shop" {
    properties {
        "c4studio.schema" "shop.schema.json"
    }
    model {
        shop = softwareSystem "Acme Shop"
    }
}
```

Both are covered step by step in [Linting and model rules](linting.html).

## Site templates: `c4studio.publish.template`

`c4 publish` builds its site from a template: which sections the site has, in what order, and whether the navigation runs down the side or across the top as tabs. Name one for a workspace with this property, or for one run with `c4 publish --template`, which wins:

```dsl
workspace "Shop" {
    properties {
        "c4studio.publish.template" "architecture-view"
    }
}
```

The value is a template that comes with c4studio or a template folder, relative to the workspace's folder. [Publishing a site](publishing.html) describes templates, the sections they can hold, and the files and properties those sections read: `capability`, `data`, `data.owns` and `c4studio.publish.dataFlow`.

## Site themes: `c4studio.publish.theme`

A theme sets how a published site looks, apart from what it holds: colours, type, corners and shadows. Name one for a workspace with this property, or for one run with `c4 publish --theme`, which wins; without either, the site uses its template's theme, if it names one:

```dsl
workspace "Shop" {
    properties {
        "c4studio.publish.theme" "corporate"
    }
}
```

The value is a theme that comes with c4studio (`corporate`, `slate` or `midnight`) or a theme folder, relative to the workspace's folder. [Publishing a site](publishing.html#themes) describes theme folders.

## Layout files: `<workspace>.layout.json`

The DSL describes the model. It does not describe where you dragged each box. When you arrange a view in the Studio, the positions go in a file beside the workspace, `shop.layout.json` for `shop.dsl`, together with the size of any box you resized, each view's line style, line routes, label offsets, collapsed and expanded elements, moved titles and legends, and named layouts.

- The file is **per-user UI state**, so add `*.layout.json` to `.gitignore`.
- `c4 render`, `c4 publish` and the VS Code preview honour it, so your exports match what you arranged. `--no-layout` ignores it, which gives the same output on any machine.
- It is keyed by view key, so give every view an explicit key.

Structurizr keeps layout inside workspace JSON instead. c4studio keeps your DSL free of coordinates, which keeps diffs readable.

A workspace `.json` file that Structurizr has laid out is drawn the way Structurizr drew it, in the Studio, `c4 render` and `c4 publish`. That covers element positions, line bend points, and box sizes, which are 450×300 unless an element style sets `width` or `height`. Text in those boxes is Structurizr's size too: 24px descriptions unless a style sets `fontSize`, with the name larger and the metadata smaller, centred in the box. Boundaries are fitted around their contents, because Structurizr stores no position for them. A view with `automaticLayout`, or with every element at 0,0, which is what Structurizr writes for a view nobody arranged, is laid out afresh, as Structurizr itself does. A `.layout.json` file beside the JSON still wins over the layout inside it. `c4 export` writes element positions and bend points back out.

## Dynamic perspectives

A [perspective](dsl-reference.html#9-perspectives) can carry a `url`. In c4studio, a perspective with a `url` has its value **read from that URL**, so a badge can show live data such as an on-call team or a security rating.

```dsl
// in: model
api = softwareSystem "Payments API" {
    perspectives {
        perspective "On call" {
            description "The team paged for this service"
            url "https://status.example.com/oncall/payments"
        }
    }
}
```

This is **off by default**. Start the Studio with `c4 webapp <path> --dynamic-perspectives` to allow it. Only `http` and `https` are followed, at most 50 distinct URLs per refresh, with a 10-second timeout, refreshed every 60 seconds. A failed request shows its HTTP status, so a badge reads `503` rather than going stale. `c4 render` and `c4 publish` never fetch.

## FINOS CALM architectures: `c4studio.calm.mappingFile` and `c4studio.calm.viewFamilies`

Seven keys in a CALM architecture's top-level `metadata` change how it is drawn or edited. CALM tools ignore metadata they do not know, so the file stays valid CALM.

| Key | What it does |
| --- | --- |
| `c4studio.calm.mappingFile` | Names a C4 mapping file, in FINOS's own format, that maps node types your own way. |
| `c4studio.calm.viewFamilies` | Lists the views to create, from `landscape`, `context`, `containers`, `components`, `deployment` and `flows`. |
| `c4studio.calm.views` | Defines [views of your own](calm-mapping.html#views-of-your-own-c4studiocalmviews): a list of `{key, type, scope, include}`. |
| `c4studio.calm.theme` | Names a Structurizr theme file, or a list of them, whose styles match the `CALM:<node-type>` and `CALM:control:<id>` tags. |
| `c4studio.calm.docs` | Names a folder of Markdown documentation, or a list of them, as `!docs` does in DSL. |
| `c4studio.calm.adrs` | Names a folder of decision records, or a list of them, as `!adrs` does in DSL. |
| `c4studio.calm.adrsFormat` | How the records are written: `adrtools` (the default), `madr` or `log4brains`. |
| `c4studio.calm.readOnly` | `true` locks the architecture in the Studio, for a file another tool generates. |

The first three are described, with examples, in [C4 mapping and views](calm-mapping.html); the next three in [Documentation and decisions](calm.html#documentation-and-decisions); the lock in [FINOS CALM](calm.html#keeping-a-generated-file-read-only).

## Where c4studio differs from Structurizr

| Construct | Structurizr | c4studio |
| --- | --- | --- |
| `!script`, `!plugin`, `!components` | Executed | **Never executed.** Skipped whole and reported as `unsupported-directive`. |
| Unknown blocks and directives | A parse error | Skipped, brace-balanced, and reported, so the rest of the file still loads. |
| `workspace extends` | Local file or URL; an argument left out resets the value | **Local DSL file only.** An argument left out keeps the base's value. |
| `archetypes { … }` | Supported | Skipped with `unsupported-block`. |
| `!docs`, `!adrs`, `!decisions` with a Java importer class | The class is run | **Never run.** The built-in `adrtools`, `madr` and `log4brains` importers are read; any other class reads nothing and is reported as `unsupported-importer`. |
| `terminology` | Applied to diagrams | Parsed and exported, but not drawn. |
| `branding` | Removed in 6.0.0 | **Deprecated.** Parsed and exported, not drawn, and reported as `deprecated`; it will be removed in 1.0. For a logo, style the tag `Workspace:Icon`. |
| `routing Orthogonal` | Orthogonal lines | Drawn with c4studio's own step router. `Direct` and `Curved` are not painted. |
| Layout | Stored in workspace JSON | Stored in a per-user `.layout.json` file beside the workspace. A layout inside workspace JSON is drawn too. |

Every skipped construct is recorded as a diagnostic with a file, line and column. `c4 check` prints them, the Studio and VS Code show them as problems, and the rest of the model still renders. The full list of codes is in [Diagnostic codes](dsl-reference.html#diagnostic-codes), and [Keyword coverage](dsl-support.html) maps every keyword in the Structurizr language reference to what c4studio does with it.
