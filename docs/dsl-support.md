# Structurizr DSL: language support

Which parts of the Structurizr DSL c4studio understands, keyword by
keyword, measured against Structurizr's published
[language reference](https://docs.structurizr.com/dsl/language).

Each entry was established by parsing a small example of the keyword and
inspecting the resulting model, not by reading the code. The sample
workspace `samples/structurizr/features/full-dsl-tour/workspace.dsl` in c4studio's repository uses
most of the supported keywords at once, and is checked on every change.

| | Meaning |
| --- | --- |
| ✅ | Parsed, and it changes the model as documented |
| ◐ | Partially supported — see the note |
| ⛔ | Skipped, and recorded as a diagnostic you can see |
| 🚫 | Deliberately unsupported and staying that way |

**Comments:** `//`, `/* … */` and full-line `#` are all supported. A `#`
only starts a comment when nothing but whitespace precedes it on the line
— mid-line it is a hex colour (`background #1a2b3c`), the same rule as
Structurizr's own parser.

**Multi-line strings:** `"""` text blocks and a trailing `\` for line
continuation are both supported, read the way Structurizr reads them.

Anything marked ⛔ is skipped safely: the construct and any `{ … }` body
are skipped whole, never half-applied, and reported as a diagnostic, which
`c4 check` prints and the Studio and VS Code show as a problem. The rest of
the file still loads.

## Workspace

| Keyword | Support | Notes |
| --- | --- | --- |
| `workspace [name] [description]` | ✅ | |
| `workspace extends <file\|url>` | ◐ | A local DSL file is extended as Structurizr does: the base's identifiers, constants, model and views are in scope, and declaring a person, software system, container or component the base already has, by name, means that element. Unlike Structurizr, an argument left out keeps the base's value instead of resetting it. The base's `!docs`, `!adrs` and theme paths resolve from its own directory, and editing it live-reloads. A URL is not fetched and a JSON base is not read: both are reported (`unsupported-extends`) and the file is parsed on its own |
| `!identifiers hierarchical\|flat` | ✅ | As Structurizr: in the workspace or model block, from that line on, an alias is registered under its parent's (`shop.api`; a top-level deployment node under its environment's), and a reference inside an element's block is tried against it and its ancestors before the top level. An instance's reference skips a scoped match of the wrong kind. Relationship aliases stay flat |
| `!impliedRelationships <true\|false>` | ✅ | |
| `properties { … }` (workspace level) | ✅ | Exported at the top level of the workspace JSON, as Structurizr does |
| `configuration { … }` | ✅ | `scope`, `visibility`, `users` all parse |
| `!include <file\|directory>` | ✅ | Paths are relative to the including file |
| `!docs <path> [fqn] [{ exclude … }]` | ✅ | Scoped to where it is written: at workspace level it documents the workspace, in an element body that element. An `exclude` block leaves files out by name or whole-name regex. A custom importer class is not run (`unsupported-importer`) |
| `!adrs <path> [importer] [{ exclude … }]` | ✅ | Same scoping and `exclude`. Importers `adrtools` (default), `madr` and `log4brains`, by short name or upstream's class name; any other class is not run (`unsupported-importer`). A MADR record without a `date:` has no date, where upstream uses the file's modification time |
| `!decisions <path> [importer] [{ exclude … }]` | ✅ | Structurizr's newer name for `!adrs`; the same in every respect |
| `!script` | 🚫 | **Never executed.** Skipped whole, with a diagnostic. Executing arbitrary Groovy/Kotlin/Ruby from a parsed file is not something this tool will do |
| `!plugin` | 🚫 | Same reasoning — arbitrary JVM classes |
| `!components` | ⛔ | Component discovery by classpath scanning; a JVM feature with no equivalent here |

## Model

| Keyword | Support | Notes |
| --- | --- | --- |
| `model { … }` | ✅ | |
| `group "<name>" { … }` | ✅ | Model level, element bodies, and nested; renders as a boundary |
| `person <name> [description] [tags]` | ✅ | |
| `softwareSystem <name> [description] [tags]` | ✅ | |
| `container <name> [description] [technology] [tags]` | ✅ | |
| `component <name> [description] [technology] [tags]` | ✅ | |
| `element <name> [metadata] [description] [tags]` | ✅ | Drawn in a `custom` view, and in any other view that names it; `include *` adds none to the built-in views, as upstream. The bracketed line is its metadata |
| `<identifier> -> <identifier> [description] [technology] [tags]` | ✅ | Including `this ->` and implicit-source forms |
| `<identifier> -/> <identifier>` | ⛔ | Relationship removal is not implemented |
| `archetypes { … }` | ⛔ | A newer Structurizr feature; the whole block is skipped |
| `deploymentEnvironment <name> { … }` | ✅ | Both forms, including the aliased `prod = deploymentEnvironment "Production" { … }`, whose alias can name the environment in a deployment view |
| `deploymentGroup <name>` | ✅ | Declarations and instance membership |
| `deploymentNode <name> […] [instances] { … }` | ✅ | Positional `instances` supported, including ranges like `"0..N"` |
| `infrastructureNode <name> […]` | ✅ | |
| `softwareSystemInstance <identifier> […]` | ✅ | |
| `containerInstance <identifier> […]` | ✅ | |
| `instanceOf <identifier> […]` | ⛔ | Skipped with a diagnostic (`'instanceOf' is not valid inside deploymentnode`). Structurizr shorthand that picks software-system vs container instance from the referenced element; use `softwareSystemInstance` / `containerInstance` explicitly |
| `healthCheck <name> <url> […]` | ✅ | Valid **inside a container or software system instance only**, as in Structurizr; on a `deploymentNode` or `infrastructureNode` it is skipped with `unexpected-token`. Parsed and round-tripped; not evaluated — the only feature that makes HTTP calls is a dynamic perspective, and only behind `--dynamic-perspectives` |

## Element and relationship bodies

| Keyword | Support | Notes |
| --- | --- | --- |
| `tags "<a,b>"` | ✅ | |
| `description "<text>"` | ✅ | |
| `technology "<text>"` | ✅ | |
| `url "<url>"` | ✅ | |
| `properties { … }` | ✅ | |
| `perspectives { … }` | ✅ | Both Structurizr forms: `<name> <description> [value]` and `perspective <name> { description … value … url … }`. Parsed and round-tripped. Shown in the Studio as a perspective overlay; a perspective's `url` can supply its value live behind `c4 webapp --dynamic-perspectives`, off by default. A malformed line, an unknown property in a block, a block without the `perspective` keyword, and a duplicate name are reported as diagnostics and skipped |
| `instances "<n>"` as a body keyword | ⛔ | Only the positional form on `deploymentNode` is understood |
| `tag` (archetype-related) | ◐ | Accepted without error; no archetype support behind it |

## Bulk operations and references

| Keyword | Support | Notes |
| --- | --- | --- |
| `!element <identifier> { … }` | ✅ | |
| `!elements <expression> { … }` | ✅ | Applies the body to every matching element |
| `!relationship <alias> { … }` | ✅ | Applies `tags`, `url`, `properties` and `perspectives`, everything a relationship block accepts in Structurizr. `technology` and `description` are positional on the `->` line. Anything else in the block, and an alias that resolves to nothing, are reported |
| `!relationships <expression> { … }` | ✅ | Tag and property expressions, plus the wildcard forms: `*` (read as `*->*`, as Structurizr does), `"*->*"`, and half-wildcards like `a -> *` and `"*->c"`. An expression matching nothing is reported |
| `!extend <identifier> { … }` | ⛔ | |
| `!ref <identifier> { … }` | ⛔ | |

## Views

| Keyword | Support | Notes |
| --- | --- | --- |
| `systemLandscape [key] { … }` | ✅ | Enterprise boundary included |
| `systemContext <system> [key] { … }` | ✅ | |
| `container <system> [key] { … }` | ✅ | |
| `component <container> [key] { … }` | ✅ | |
| `dynamic <scope> [key] { … }` | ✅ | Ordered steps, animated in the viewer |
| `deployment <scope> <environment> [key] { … }` | ✅ | |
| `custom [key] [title] [description] { … }` | ✅ | Holds custom elements only, as upstream; naming anything else warns (`not-in-custom-view`) and leaves it out |
| `image <scope> [key] { … }` | ◐ | Parses and round-trips; **not drawn**, with a warning (`view-not-drawn`) |
| `filtered <baseKey> <include\|exclude> <tags>` | ✅ | |
| `include` / `exclude` | ✅ | Wildcards, identifiers, relationship expressions and `element.tag==` predicates |
| `autoLayout [rankDirection] [rankSep] [nodeSep]` | ✅ | Direction *and* separations are honoured by the viewer and by `render` |
| `default` | ✅ | The default view opens first |
| `animation { … }` | ✅ | |
| `parallel { … }` (dynamic views) | ✅ | Steps inside share one step number, as Structurizr numbers them |
| `paperSize <size>` | ◐ | Parsed and exported; nothing is drawn to a page size. An unknown value warns with `unknown-paper-size` |
| `title` / `description` / `properties` | ✅ | Per view. Distinct from `views { properties … }`, the views configuration's own properties, which are supported too |

## Styles, themes and terminology

| Keyword | Support | Notes |
| --- | --- | --- |
| `styles { element … }` | ✅ | Every property parses. Painted: `background`, `color`, `shape`, `icon`, `border`, `stroke`, `strokeWidth`, `opacity`, `metadata`, `description`, `fontSize`, `width` and `height` (see *How much text a node shows*), and `iconPosition`, where the default is `Top` and Structurizr's is `Bottom`. An unrecognised property name warns (`unknown-style-property`) |
| `styles { relationship … }` | ◐ | Every property parses and exports. Painted: `color`, `style` / `dashed` (solid/dashed/dotted; `style` wins when both are set), `thickness`, `opacity`, `metadata`, `description`, `fontSize` and `width` (the label's text, and how wide it grows before it wraps). `routing Orthogonal` draws the line with the step router, on the canvas and in `c4 render`, whatever the toolbar's line style; `Direct` and `Curved` leave the toolbar's style in charge, and a later rule overrides an earlier one. Parsed and exported but **not** painted: `jump` and `position`, which warn (`ignored-style-property`). Unstyled relationships render dashed, 2px, `#707070` (slightly lighter than Structurizr's `#444444`), so mark special edges with `style dotted`/`style solid` or a colour, not `dashed true`. Every styled tag in use becomes a legend row named after it, so the tag is the wording the reader sees — or the `c4studio.legend` property when the tag is not enough |
| `styles { … properties { … } }` | ✅ | Valid in both element and relationship styles, and round-tripped through JSON. c4studio reads its own keys here, such as `c4studio.legend` for a style's legend label; Structurizr ignores them |
| `light { … }` / `dark { … }` | ◐ | Colour-scheme variants parse; the viewer renders one scheme |
| `theme <url\|default\|file>` | ✅ | A URL is fetched, cached and merged; workspace styles win. A file is read relative to the workspace and inlined at parse time, icons as `data:` URIs, so it needs no network. Structurizr lets declaration order decide between a file theme and the workspace's styles; here the workspace always wins, the same rule as a URL theme |
| `themes <url\|file> <url\|file…>` | ✅ | URLs and files mix freely |
| `branding { … }` | ◐ | **Deprecated**: read and exported, not drawn, and warns (`deprecated`). Structurizr removed it in 6.0.0. Use an `element "Workspace:Icon"` style for a logo |
| `terminology { … }` | ◐ | Parsed and exported; nothing drawn uses it, so a box still says `[Container]` |

### How much text a node shows

Boxes are 200px wide unless you resize one in the Studio, and **as tall as
their own text needs**, so a wordy element grows downward rather than
clipping. The Studio, `c4 render` and the VS Code preview measure text the
same way, so every surface draws the same box.

Each field still has a ceiling, past which text is ellipsised and shown in
full on hover: **4 lines** for the name, **2** for the `[Kind: technology]`
line, **4** for the description. Those are generous enough that no node in
any bundled sample clips, but a diagram is a poor place for prose — put the
long version in `!docs` and keep the description to a sentence.

Width is deliberately not part of this: equal-width boxes are most of what
makes rows easy to scan. An element style's `width` and `height` make a box
larger, never smaller than that, and its `fontSize` scales the text. All three
are in proportion to Structurizr's defaults, 450, 300 and 24: `width 900` is a
box twice as wide as the usual one, and `width 450` changes nothing. Text
larger than usual widens its box to match, so its lines end where they did.
A `Circle`, `Ellipse` or `Diamond`, and any shape with its text below it, takes
its `width` and `height` as pixels instead. A boundary's label keeps its size.

### Per-boundary layout hints (`c4studio.autolayout`)

`autoLayout` sets one rank direction for the whole view. To lay a single
boundary's interior out differently, c4studio reads a **property** — not a
DSL extension, so the file stays valid for every Structurizr tool, which
simply carries the property through untouched:

```text
softwareSystem "Platform" {
    properties {
        "c4studio.autolayout" "lr"    // this boundary's children flow left-to-right
    }
    ...
}

views {
    container platform Containers {
        include *
        autoLayout tb                  // the view itself stays top-to-bottom
        properties {
            // groups have no properties of their own, so a group
            // boundary's hint is keyed by group name on the view
            "c4studio.autolayout.Core Services" "lr"
        }
    }
}
```

Values are `tb`, `bt`, `lr`, `rl` (case-insensitive); anything else is
ignored. The hint applies wherever that element renders as a boundary — the
view's own scope, an element expanded in place, a deployment node — and is
purely local: the boundary still sits in its parent's flow. It steers
auto-layout only; positions saved in a layout file still win.
See [Custom properties](../website/content/extensions.md) for more.

### Marking elements as new, existing or deprecated

There is no lifecycle keyword in the DSL. The only styling axis is the
**tag**: tag the elements, style the tag, and the legend follows — c4studio
derives one row per visually distinct combination of colour, shape and
border, labelled by the most specific style tag that matched.

```text
container "Fraud Check" "" "Go" { tags "New" }
...
styles {
    element "Existing"   { background #4b7bb5 }
    element "New"        { background #2e7d32 border dashed strokeWidth 3 }
    element "Deprecated" { background #90a4ae border dotted opacity 55 }
}
```

Three things that are easy to get wrong:

- **Tag the unchanged elements too.** An untagged element falls back to its
  C4 kind, so you get "New" vs "Container" rather than "New" vs "Existing".
- **The last matching rule names the row.** Every matching rule contributes
  its own properties, but the legend label comes from the one declared last.
  Put the rule you want as the label after the others.
- **The swatch carries colour, shape and border — not opacity.** Two greys
  separated only by a fade are one row apart in the diagram and
  indistinguishable in the legend; give one of them a border.

`samples/structurizr/features/marking-change/workspace.dsl` in c4studio's repository is a complete worked
example, including tag composition and the ordering rule.

## Configuration

| Keyword | Support | Notes |
| --- | --- | --- |
| `scope` | ✅ | |
| `visibility` | ✅ | |
| `users { … }` | ✅ | Parsed and round-tripped. c4studio runs on your own machine and has no user accounts, so it is not applied |

## When something is not supported

Nothing parses silently and does nothing. Whatever c4studio cannot apply
is reported as a diagnostic: `c4 check` lists it, and the Studio and VS
Code show it as a problem. If a construct you rely on is missing here and
does *not* appear in `c4 check` output, please
[open an issue](https://github.com/geoffkoh/c4studio/issues).

## What will not be supported

`!script` and `!plugin` execute arbitrary code — Groovy, Kotlin, Ruby or a
JVM class — named by the file being parsed. c4studio reads DSL from
files you may not have written, in a CLI, a web app and an editor, so it
skips both and says so. This is a deliberate boundary, not a missing feature.
