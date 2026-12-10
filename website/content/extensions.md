# Beyond Structurizr

c4studio reads the standard Structurizr DSL. This page covers what it adds on top, and the few places where it behaves differently from the Java Structurizr tools.

**Nothing here changes the grammar.** Every addition is either an ordinary Structurizr `properties` entry, which other tools ignore, or a file beside the workspace. A workspace that uses them still opens in structurizr.com, Structurizr Lite or the Structurizr CLI.

## At a glance

| Addition | Kind | What it does |
| --- | --- | --- |
| `c4studio.autolayout` | Element property | Lays out the children of a boundary in their own direction. |
| `c4studio.autolayout.<group>` | View property | The same, for a group inside a view. |
| `c4studio.layout.engine` | View or workspace property | Picks the auto-layout engine: `dagre` (default) or `elk`. |
| `c4studio.legend` | Style property | Replaces the legend label for elements or relationships with that style. |
| `c4studio.badge` | Element style property | Colours the properties badge for elements with that tag. |
| `c4studio.iconTint` | Element style property | Draws a one-colour icon in the box's text colour, or a colour you name. |
| Theme files | `theme` with a path | Inlined at parse time, so they work offline. Icons become `data:` URIs. |
| `c4studio.lint.json` | File beside the workspace | Your model standards, read by `c4 lint`. |
| `c4studio.schema` | Workspace property | Names a [model schema](#model-schema-c4studioschema): house rules such as "every firewall rule has an id", checked by `c4 lint` and marked in the Studio. |
| `<workspace>.layout.json` | File beside the workspace | Your arrangement of each view: per-user, never committed. |
| Dynamic perspectives | Behaviour | A perspective's `url` supplies its value live, when you allow it. |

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

c4studio can lay a diagram out with either of two engines:

- **dagre**, the default, lays out one boundary at a time.
- **ELK** lays out the whole nesting in one pass, routes each line around the boxes in right angles, and places each label beside its line. It suits deployment views with deeply nested nodes and long labels, such as firewall rules.

Set the engine for every view in the workspace's `properties`, and override it in a view's own:

```dsl
workspace "Engines" {
    properties {
        "c4studio.layout.engine" "elk"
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
                "c4studio.layout.engine" "dagre"
            }
        }
        container s "Containers" {
            include *
        }
    }
}
```

- `autoLayout` direction and spacing apply under either engine, and so do `c4studio.autolayout` hints.
- The engine only places what has no saved position. To see a view you have already arranged under the other engine, use **Reset layout → With ELK** (or **With dagre**) in the Studio, or `c4 render --no-layout --layout-engine elk`.
- A value other than `dagre` or `elk` falls back to dagre, and `c4 lint` reports it.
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

## Model standards: `c4studio.lint.json`

`c4 lint` reads this file from beside the workspace, if it is there:

```json
{
  "ignore": ["missing-technology"],
  "select": [],
  "naming": {
    "softwareSystem": "^[A-Z]",
    "container": "^[A-Z][A-Za-z ]+$"
  }
}
```

| Key | Meaning |
| --- | --- |
| `ignore` | Rule codes to skip. |
| `select` | When not empty, run only these rules. |
| `naming` | Element type to a regular expression its names must match. The `naming-convention` rule is off until this has an entry. |

The rules are listed in [Lint rules](cli.html#lint-rules).

## Model schema: `c4studio.schema`

`c4studio.lint.json` switches the built-in lint rules on and off. A model schema adds your own: house rules about the properties, tags and relationships your model must have. An example is "every firewall states its default policy", or "every line leaving a firewall is one identified rule". The schema is a JSON file. The workspace names it with a property, and the path is relative to the workspace file:

```dsl
workspace "Network" {
    properties {
        "c4studio.schema" "network.schema.json"
    }
    model {
        system = softwareSystem "Claims"
    }
}
```

`c4 lint` checks the model against it, and `c4 lint --schema <file>` names one for a single run. A schema with a mistake in it, such as an unknown key, a bad regular expression or a duplicate rule id, stops `c4 lint` with the place it is wrong (`rules[1].require.properties["fw.ruleId"].pattern: invalid regex …`). A schema that silently checks nothing would be worse than none.

```json
{
  "$schema": "https://geoffkoh.github.io/c4studio/model-schema.json",
  "namespaces": {
    "fw": ["defaultPolicy", "ruleset", "ruleId", "action"]
  },
  "rules": [
    {
      "id": "firewall-policy",
      "description": "a firewall states its default policy and rule set",
      "severity": "error",
      "match": { "kind": "infrastructureNode", "tags": ["Firewall"] },
      "require": {
        "technology": true,
        "properties": {
          "fw.defaultPolicy": { "enum": ["deny", "allow"] },
          "fw.ruleset": true
        }
      }
    },
    {
      "id": "firewall-rule",
      "description": "every line leaving a firewall is one identified rule",
      "match": { "relationship": { "from": { "tags": ["Firewall"] } } },
      "require": {
        "properties": {
          "fw.ruleId": { "pattern": "^(EDGE|CORE)-\\d{3}$" },
          "fw.action": { "enum": ["allow", "deny"] }
        }
      }
    },
    {
      "id": "listener-behind-firewall",
      "description": "anything that listens is reached through a firewall rule",
      "severity": "error",
      "match": { "kind": "containerInstance", "properties": { "net.port": true } },
      "require": {
        "incoming": { "from": { "tags": ["Firewall"] }, "tags": ["Firewall rule"] }
      }
    }
  ]
}
```

The `$schema` line is optional. With it, VS Code and other editors complete the keys as you type and underline a wrong one before `c4 lint` sees it.

### A rule

| Key | Meaning |
| --- | --- |
| `id` | Required and unique. Findings are coded `schema:<id>`, so `ignore`, `select` and `--ignore` can switch a rule off like any other. |
| `description` | Why the rule exists. Every finding quotes it. |
| `severity` | `"warning"` (the default) or `"error"`. An error fails `c4 lint` even under `--exit-zero`. |
| `match` | Which elements the rule applies to, or `{"relationship": {…}}` for relationships. |
| `require` | What each of them must have. |

### `match`

For elements, every condition given must hold, and `{}` matches every element.

| Key | Meaning |
| --- | --- |
| `kind` | One kind or a list: `person`, `softwareSystem`, `container`, `component`, `deploymentNode`, `infrastructureNode`, `softwareSystemInstance`, `containerInstance`, or `element` for a custom element. |
| `tags` | It carries every one of these tags. An instance also carries its element's tags. |
| `properties` | Each named property passes its test (see below). |
| `environment` | A deployment element in this environment. |
| `inside` | Something it is nested in matches this: a parent system or container, or a deployment node above it. |

A relationship match is `{"relationship": {…}}` with `from` and `to` (each an element match as above), `tags` and `properties`. It sees only the relationships someone wrote. Set `"derived": true` to include the implied ones and the copies made on instances too.

### `require`

| Key | Meaning |
| --- | --- |
| `properties` | Each named property is present and passes its test. |
| `tags` | It carries every one of these tags. |
| `description`, `technology` | `true`: it has one. |
| `incoming`, `outgoing` | Elements only. Relationships it must have: `from` (or `to`) the element at the far end, with `tags`, `properties`, and `min` for how many (default 1). Give a list to require several. |

A property test is `true` for "present", a string for "exactly this value", or an object whose every key must hold: `equals`, `enum` (one of a list), `pattern` (a regular expression, searched, so anchor it with `^…$`), and `format`, one of `integer`, `port`, `ipv4`, `cidr` or `url`.

### `namespaces`

A namespace closes a property prefix. With `"fw": ["defaultPolicy", "ruleset"]`, any `fw.*` property on any element or relationship must be one of those keys, so a misspelt `fw.rulset` is reported rather than ignored. The finding is coded `schema:namespace-fw`. Write `{"keys": […], "severity": "error"}` to make it an error.

### In the Studio

The Studio runs the same check as you edit. The left sidebar's **Model checks** section lists every finding: lint rules and schema rules together, opened when any is an error. Click one to go to the element's definition. On the diagram, each failing element is ringed and badged: `!` for an error, `?` for a warning, with the messages on hover. The marks never appear in an exported image. Edit the schema file and the findings follow, without reloading the model.

`samples/network_security.dsl` and its `network_security.schema.json` are a complete example.

## Layout files: `<workspace>.layout.json`

The DSL describes the model. It does not describe where you dragged each box. When you arrange a view in the Studio, the positions go in a sidecar file beside the workspace, `shop.layout.json` for `shop.dsl`, together with the size of any box you resized, each view's line style, line routes, label offsets, collapsed and expanded elements, moved titles and legends, and named layouts.

- The file is **per-user UI state**, so add `*.layout.json` to `.gitignore`.
- `c4 render`, `c4 publish` and the VS Code preview honour it, so your exports match what you arranged. `--no-layout` ignores it, which gives the same output on any machine.
- It is keyed by view key, so give every view an explicit key.

Structurizr keeps layout inside workspace JSON instead. c4studio keeps your DSL free of coordinates, which keeps diffs readable.

A workspace `.json` file that Structurizr has laid out is drawn the way Structurizr drew it, in the Studio, `c4 render` and `c4 publish`. That covers element positions, line bend points, and box sizes, which are 450×300 unless an element style sets `width` or `height`. Text in those boxes is Structurizr's size too: 24px descriptions unless a style sets `fontSize`, with the name larger and the metadata smaller, centred in the box. Boundaries are fitted around their contents, because Structurizr stores no position for them. A view with `automaticLayout`, or with every element at 0,0, which is what Structurizr writes for a view nobody arranged, is laid out afresh, as Structurizr itself does. A sidecar beside the JSON still wins over the layout inside it. `c4 export` writes element positions and bend points back out.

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

## Where c4studio differs from Structurizr

| Construct | Structurizr | c4studio |
| --- | --- | --- |
| `!script`, `!plugin`, `!components` | Executed | **Never executed.** Skipped whole and reported as `unsupported-directive`. |
| Unknown blocks and directives | A parse error | Skipped, brace-balanced, and reported, so the rest of the file still loads. |
| `workspace extends` | Local file or URL; an argument left out resets the value | **Local DSL file only.** An argument left out keeps the base's value. |
| `!identifiers hierarchical` | Hierarchical identifiers | Accepted, but identifiers always resolve flat. |
| `archetypes { … }` | Supported | Skipped with `unsupported-block`. |
| `!decisions` | An alias for `!adrs` | Not supported; use `!adrs`. |
| `branding`, `terminology` | Applied to diagrams | Parsed and exported, but not drawn. |
| `routing Orthogonal` | Orthogonal lines | Drawn with c4studio's own step router. `Direct` and `Curved` are not painted. |
| Layout | Stored in workspace JSON | Stored in a per-user `.layout.json` sidecar. A layout inside workspace JSON is drawn too. |

Every skipped construct is recorded as a diagnostic with a file, line and column. `c4 check` prints them, the Studio and VS Code show them as problems, and the rest of the model still renders. The full list of codes is in [Diagnostic codes](dsl-reference.html#diagnostic-codes), and [Keyword coverage](dsl-support.html) maps every keyword in the Structurizr language reference to what c4studio does with it.
