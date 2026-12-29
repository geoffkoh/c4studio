# Linting and model rules

An architecture model is only useful while it is accurate and complete. `c4 lint` checks a model against a set of standards, both c4studio's built-in ones and rules you write yourself, so a gap is caught in review instead of discovered in an incident.

```bash
c4 lint architecture.dsl
c4 lint payments.architecture.json      # a FINOS CALM architecture is checked the same way
```

This page covers:

- what the built-in checks look for, and how to switch them on and off;
- how to write your own rules, such as "every container names its owning team" or "everything that listens on a port is behind a firewall";
- how the results appear in the Studio and in CI.

## `c4 check` and `c4 lint`

The two commands answer different questions:

| Command | Question | Fails when |
| --- | --- | --- |
| `c4 check` | Does the file parse? | The DSL has an error. With `--strict`, also when it uses something c4studio skips, such as `!script`. |
| `c4 lint` | Is it a good model? | It breaks a built-in standard or one of your rules. |

Both print one finding per line, with the file and line number, and exit with status 1 when they find something, so either can fail a CI job.

## The built-in checks

| Check | What it reports |
| --- | --- |
| `orphan-element` | An element nothing relates to. A system whose containers have relationships is not an orphan, because the diagrams show those relationships on the system. |
| `missing-description` | An element with no description. |
| `missing-technology` | A container or component with no technology. People and systems have none by design, so they are not reported. |
| `duplicate-relationship` | The same relationship declared twice. |
| `unused-style` | A style whose tag no element carries. Such a style is easy to miss, because the legend lists only the styles in use. Styles that come from a theme are not reported. |
| `invalid-badge-colour` | A [`c4studio.badge`](extensions.html#badge-colour-c4studiobadge) value that is not a hex colour. |
| `invalid-icon-tint` | A [`c4studio.iconTint`](extensions.html#icon-tint-c4studioicontint) value that is not `true`, `false` or a hex colour. |
| `invalid-layout-engine` | A [`c4studio.layout.engine`](extensions.html#layout-engine-c4studiolayoutengine) value that is not `dagre` or `elk`. |
| `invalid-notation` | A [drawing property](notation.html) with a value c4studio cannot use, such as a `c4studio.strokeWidth` that is not a number. Your theme files are checked too. |
| `naming-convention` | An element whose name does not match the pattern you configured for its type. Off until you configure one. |
| `unbacked-dependency` | Something in scope that relies on something planned, with [no assumption or risk recorded](#relying-on-what-is-not-there-yet). |

The built-in checks are **warnings**. A model that breaks them still draws, and how much each one matters is for your team to decide.

## Choosing which checks run: `c4studio.lint.json`

Put a file named `c4studio.lint.json` beside the workspace, and `c4 lint` reads it:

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
| `ignore` | Checks to skip, by name. |
| `select` | When not empty, run only these checks. |
| `naming` | Element type (`person`, `softwareSystem`, `container`, `component`) to a regular expression its names must match. This switches `naming-convention` on. |
| `unbacked-dependency` | The tags and badges [that check](#relying-on-what-is-not-there-yet) goes by. |

The same settings are available as options for a single run: `c4 lint --ignore missing-technology`, `--select orphan-element`, or `--config other.json` for a file somewhere else.

## Relying on what is not there yet

A change often leans on something another project has still to deliver. `unbacked-dependency` checks that somebody wrote that down. It looks at every relationship from an element tagged `In scope` to one tagged `planned`, and reports it unless the relationship or the planned element has a [badge](notation.html#badges-c4studiobadges) that starts with `ASM-` or `RSK-`:

```dsl
// in: model
router = softwareSystem "Payment router" "Sends each payment." {
    tags "In scope"
}
directory = softwareSystem "Scheme directory" "Due in June." {
    tags "planned"
}
router -> directory "Looks up the bank" "HTTPS" {
    properties {
        "c4studio.badges" "ASM-012"
    }
}
```

What is inside an element in scope is in scope too, and what is inside a planned one is planned. A model that does not use the two tags gets no findings. To use your own tags and badges, name them in `c4studio.lint.json`; leave out what you do not change:

```json
{
  "unbacked-dependency": {
    "inScope": "In scope",
    "planned": "planned",
    "badges": ["ASM-", "RSK-"]
  }
}
```

## Your own rules: a model schema

The built-in checks know nothing about your organisation. A **model schema** is a file of your own rules, for example:

- every container names the team that owns it;
- every database says how sensitive its data is;
- every firewall states its default policy;
- every line leaving a firewall carries a rule id;
- everything that listens on a port is reached through a firewall.

A schema is a JSON file beside the workspace. The workspace names it with a property:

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

The path is relative to the workspace file, so one schema can sit in a shared folder and serve several workspaces. `c4 lint --schema other.json` uses a different file for one run.

### A first schema

Rules mostly read the **properties** on your elements: the key-value pairs in a `properties` block. Here are two containers with properties:

```dsl
// in: model
shop = softwareSystem "Acme Shop" {
    api = container "Orders API" "Takes orders" "Python"
    db = container "Orders Database" "Orders and stock" "PostgreSQL" {
        tags "Database"
        properties {
            "team" "orders"
            "data.classification" "secret"
        }
    }
}
```

And a schema with two rules:

```json
{
  "$schema": "https://geoffkoh.github.io/c4studio/model-schema.json",
  "rules": [
    {
      "id": "container-owner",
      "description": "every container names the team that owns it",
      "severity": "error",
      "match": { "kind": "container" },
      "require": { "properties": { "team": true } }
    },
    {
      "id": "data-classified",
      "description": "every database says how sensitive its data is",
      "match": { "tags": ["Database"] },
      "require": {
        "properties": {
          "data.classification": { "enum": ["public", "internal", "confidential"] }
        }
      }
    }
  ]
}
```

Each rule has two halves:

- **`match`** picks what the rule applies to: here, every container, and every element tagged `Database`.
- **`require`** says what each of those must have: here, a `team` property, and a `data.classification` property with one of three values.

`c4 lint` reports both problems:

```text
shop.dsl:13: container 'Orders API': no property 'team' (container-owner: every container names the team that owns it)
shop.dsl:14: container 'Orders Database': property 'data.classification' is 'secret', expected one of 'public', 'internal', 'confidential' (data-classified: every database says how sensitive its data is)
2 findings: schema:container-owner (1), schema:data-classified (1)
```

Each finding names the element and quotes the rule's description, so whoever reads it learns why the rule exists, not only that it failed.

### Warnings and errors

A rule is a **warning** unless it says `"severity": "error"`. The difference matters in CI:

- warnings fail `c4 lint`, but `c4 lint --exit-zero` reports them and still succeeds, which suits a model you are only starting to tidy up;
- an **error** fails `c4 lint` even with `--exit-zero`. Use it for the rules your team has agreed must always hold.

### Matching elements

`match` takes any of these keys. An element must satisfy all the ones you give, and `{}` matches every element.

| Key | The element… |
| --- | --- |
| `kind` | is of this kind, or one of a list: `person`, `softwareSystem`, `container`, `component`, `deploymentNode`, `infrastructureNode`, `softwareSystemInstance`, `containerInstance`, or `element` (a custom element). |
| `tags` | carries every one of these tags. A container instance also carries the tags of its container. |
| `properties` | has each of these properties, passing its test (see [Testing a value](#testing-a-value)). |
| `environment` | is a deployment element in this deployment environment, such as `"Live"`. |
| `inside` | is nested in something that matches this. That can be a parent system or container, or a deployment node anywhere above it. |

For example, every container instance running anywhere inside a node tagged `DMZ`:

```json
{ "kind": "containerInstance", "inside": { "tags": ["DMZ"] } }
```

### Matching relationships

To make a rule about relationships (the arrows) instead, wrap the match in `relationship`:

```json
{ "relationship": { "from": { "tags": ["Firewall"] }, "to": { "kind": "containerInstance" } } }
```

| Key | The relationship… |
| --- | --- |
| `from` | starts at an element matching this (any of the element keys above). |
| `to` | ends at an element matching this. |
| `tags` | carries every one of these tags. |
| `properties` | has each of these properties, passing its test. |
| `derived` | `true` to include relationships Structurizr creates for you: the copies on container instances, and the ones implied on a parent system. Off by default, so a rule applies only to the relationships someone wrote. |

### What a rule can require

| Key | The element or relationship must… |
| --- | --- |
| `properties` | have each of these properties, passing its test. |
| `tags` | carry every one of these tags. |
| `description` | `true`: have a description. |
| `technology` | `true`: have a technology. |
| `incoming` | *(elements only)* have relationships coming in that match. |
| `outgoing` | *(elements only)* have relationships going out that match. |

`incoming` and `outgoing` say which relationships an element must have. Each takes `from` (or `to`) for the element at the other end, plus `tags`, `properties` and `min`, the number of such relationships needed (1 if left out). Give a list to require several different relationships:

```json
{
  "id": "api-reached-safely",
  "description": "an API is reached through the proxy and a firewall rule",
  "match": { "kind": "containerInstance", "tags": ["API"] },
  "require": {
    "incoming": [
      { "from": { "tags": ["Proxy"] } },
      { "from": { "tags": ["Firewall"] }, "tags": ["Firewall rule"] }
    ]
  }
}
```

### Testing a value

Wherever a rule names a property, it gives a test for its value:

| Test | Passes when the property… |
| --- | --- |
| `true` | is present, with any value. |
| `"deny"` | is exactly `deny`. |
| `{ "equals": "deny" }` | is exactly `deny`. |
| `{ "enum": ["allow", "deny"] }` | is one of the listed values. |
| `{ "pattern": "^FW-\\d{3}$" }` | matches the regular expression. Anchor it with `^` and `$` to match the whole value; without them, a match anywhere in the value passes. |
| `{ "format": "port" }` | has a recognised form: `integer`, `port` (1 to 65535), `ipv4`, `cidr` (a network such as `10.0.0.0/24`) or `url` (`http` or `https`). |

An object can combine tests, and all of them must pass: `{ "format": "integer", "pattern": "^[1-9]" }`.

### Catching misspelt properties: `namespaces`

A rule that requires `fw.ruleset` does not notice a model that writes `fw.rulset`, and the misspelt property quietly does nothing. A **namespace** closes a prefix: every property starting `fw.` must be one of the names you list.

```json
{
  "namespaces": {
    "fw": ["defaultPolicy", "ruleset", "ruleId", "action"],
    "net": { "keys": ["cidr", "port"], "severity": "error" }
  },
  "rules": []
}
```

Any other `fw.` property, on any element or relationship, is reported. Use the longer form, as for `net` above, to make it an error.

### When the schema itself is wrong

A mistake in the schema stops `c4 lint`, and the message says exactly where the mistake is:

```text
rules[1].require.properties["fw.ruleId"].pattern: invalid regex: unterminated character set at position 0
```

Unknown keys, unknown element kinds, a rule without an `id` and two rules sharing one are all reported this way. A typo in a rule would otherwise mean the rule never runs, and nobody would notice.

### Help from your editor

The first line of the schema above, `"$schema": "https://geoffkoh.github.io/c4studio/model-schema.json"`, is optional. With it, VS Code and other editors that understand JSON Schema suggest the keys as you type, describe each one on hover, and underline a mistake before you run `c4 lint`.

### Rule ids

Every rule needs an `id` made of letters, digits, `.`, `_` and `-`. Findings from it are named `schema:<id>`, and findings from a namespace are named `schema:namespace-<prefix>`. Those names work everywhere a built-in check's name does:

```json
{ "ignore": ["schema:data-classified"] }
```

## FINOS CALM architectures

`c4 lint` takes a FINOS CALM architecture as it takes a DSL model, and applies the same checks and schema to the diagrams it draws. With `--calm-pattern` it also validates the architecture against a CALM pattern, by running the CALM CLI. See [Checking and validating](calm-checks.html).

## In the Studio

The Studio runs the same checks while you work. The left sidebar's **Model checks** section lists every finding, from the built-in checks and your schema together. It opens by itself when any finding is an error. Click a finding to jump to the element in the editor.

On the diagram, each element with a finding is ringed and badged: **!** for an error, **?** for a warning. Hover over the badge to read the findings. The marks are never included in an exported image.

Edit the schema file and the findings update; there is no need to reload.

## In CI

```yaml
- run: pip install c4studio
- run: c4 lint architecture/workspace.dsl
```

On a model nobody has linted before, start with `c4 lint --exit-zero`. You see everything, the build still passes, and only rules marked `error` can fail it. Then fix or `ignore` the rest, and drop `--exit-zero`. [CI and automation](ci.html) has a complete workflow.

`c4 lint --json` prints the findings as JSON for other tools, in the same shape the Studio and the VS Code extension read.

## A complete example

c4studio's repository includes a network security model with a schema for its firewall rules and proxy routes: [workspace.dsl](https://github.com/geoffkoh/c4studio/blob/main/samples/structurizr/features/network-security/workspace.dsl) and [network-security.schema.json](https://github.com/geoffkoh/c4studio/blob/main/samples/structurizr/features/network-security/network-security.schema.json).
