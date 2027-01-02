# Your own notation

Many teams draw architecture to a house notation: the colour says which layer a thing belongs to, the fill says whose it is, the weight says what is in scope. This page covers the properties that let a **theme file** and a few properties in the model draw one, beyond what Structurizr's styles can say.

Everything here is an ordinary property with a name starting `c4studio.`, so other Structurizr tools ignore it and draw the standard style beneath. Keep a standard value alongside, such as `strokeWidth 2` beside `"c4studio.strokeWidth" "1.5"`, and the workspace looks sensible in both.

The Studio, `c4 render`, a published site and the VS Code preview all draw these the same way.

For a complete notation to start from, see the payments hub in c4studio's repository, and the one theme file that styles both: [one folder](https://github.com/geoffkoh/c4studio/tree/main/samples/notation) with the same model in Structurizr DSL and in CALM.

## Where each property goes

- **In a style**, in its `properties` block. In a theme file, that is the `properties` object of an entry under `elements` or `relationships`.
- **On an element or relationship**, in its `properties` block. In a [FINOS CALM architecture](calm-mapping.html#tags-and-settings-of-your-own-c4studiotags), that is the `metadata` of a node or relationship.

A value c4studio cannot use is ignored, and [`c4 lint`](linting.html) reports it as `invalid-notation`. The Studio lists the same finding.

## Widths that are not whole numbers

Structurizr's `strokeWidth` and `thickness` take whole numbers. For a width between them, use these:

| Property | Goes in | What it does |
| --- | --- | --- |
| `c4studio.strokeWidth` | Element style | The outline's width in pixels, such as `1.5`. |
| `c4studio.thickness` | Relationship style | The line's width in pixels, such as `1.5`. |

```dsl
workspace "Weights" {
    model {
        user = person "User" "Orders things."
        shop = softwareSystem "Shop" "Sells things." {
            tags "In scope"
        }
        user -> shop "Orders from"
    }
    views {
        systemContext shop Context {
            include *
        }
        styles {
            element "Element" {
                stroke #5b6474
                strokeWidth 1
                properties {
                    "c4studio.strokeWidth" "1.5"
                }
            }
            element "In scope" {
                strokeWidth 4
            }
            relationship "Relationship" {
                thickness 1
                properties {
                    "c4studio.thickness" "1.5"
                }
            }
        }
    }
}
```

Styles apply in the usual order, so the later rule wins whichever way it is written: here the shop's outline is 4 pixels.

## A hatched fill: `c4studio.fill.pattern`

`hatch` lays thin lines at 45 degrees over a box's colour, clipped to its shape: a way to mark what is going away, or not built yet, that does not depend on colour.

```dsl
workspace "Hatch" {
    model {
        old = softwareSystem "Nightly batch" "Switched off in July." "Retiring"
    }
    views {
        systemLandscape Now {
            include *
        }
        styles {
            element "Retiring" {
                background #d4d8de
                color #111827
                properties {
                    "c4studio.fill.pattern" "hatch"
                }
            }
        }
    }
}
```

The text keeps its full strength, where `opacity` would fade it with the box. `none` takes the lines off again in a later style. The key's swatch shows them too, and a boundary can have them.

## Dotted lines

`border Dotted` on a box or a boundary, and `style Dotted` on a line, are drawn as round dots as wide as the line, one dot's width apart. They look the same at any width, and the key's swatches match.

## Boundaries

A boundary is what c4studio draws around things: a software system around its containers, a group, a deployment node, the enterprise. Unless a style says otherwise it is a dashed grey line. Style one with a rule for a tag it goes by:

| Tag | Which boundaries |
| --- | --- |
| `Boundary` | Every system, container and enterprise boundary. |
| `Boundary:SoftwareSystem`, `Boundary:Container`, `Boundary:Enterprise` | Those of one type. |
| `Group` | Every group. |
| `Group:Payments` | The group named Payments. For a group inside another, its path works too, such as `Group:Bank/Payments`. |
| `Group:BA-PRC-*` | Every group whose name, or path, starts with `BA-PRC-`. |
| A tag you gave the element | That system's, container's or deployment node's boundary. |

The names are Structurizr's own. The `*` is c4studio's: it goes at the end of a `Group:` rule, for groups named by a scheme. It wins over `Group`, and a rule for the group's full name wins over it. Rules for `Element` and for a type, such as `Software System`, are written for boxes and do not reach boundaries.

The usual style settings apply: `background`, `stroke`, `strokeWidth`, `border`, `color` for the label, and `opacity`. An outline is solid unless `border` says dashed or dotted. Two properties go further:

| Property | Goes in | What it does |
| --- | --- | --- |
| `c4studio.fill.opacity` | Element style | How strong the fill is, from `0` for none to `1` for solid. A boundary's background is drawn at `0.16` unless you set this, so that what is inside stays readable. It works on ordinary elements too, and fades only the fill, never the text. |
| `c4studio.boundary.label` | Element style | `bottom-left`, the default, or `top-left`, which also shows the description on a second line. |

```dsl
workspace "Boundaries" {
    model {
        shop = softwareSystem "Shop" "Sells things." {
            group "Office network" {
                web = container "Web" "The storefront." "React"
            }
            db = container "Orders" "Every order." "PostgreSQL"
        }
        web -> db "Reads"
    }
    views {
        container shop Containers {
            include *
        }
        styles {
            element "Boundary" {
                background #93abee
                stroke #2443aa
                strokeWidth 4
                color #2443aa
                properties {
                    "c4studio.fill.opacity" "0.16"
                    "c4studio.boundary.label" "top-left"
                }
            }
            element "Group" {
                stroke #9aa3b2
            }
        }
    }
}
```

### Zones: `c4studio.boundary.style`

Set `c4studio.boundary.style` to `zone` for a boundary that is a place rather than a part: a network segment, a security zone, a cloud account. It is drawn with a thin solid line and its name in capitals on a filled tab at the top left, with its type and description beside it. The tab takes the outline's colour, or the one in `c4studio.boundary.tab`, with white or dark letters, whichever can be read. `outline` is the ordinary boundary, for a rule that has to undo another's.

```dsl
workspace "Zones" {
    model {
        shop = softwareSystem "Shop" "Sells things." {
            web = container "Web" "The storefront." "React"
        }
        live = deploymentEnvironment "Live" {
            deploymentNode "Payments account" "Where it runs." "Cloud account" "Zone" {
                containerInstance web
            }
        }
    }
    views {
        deployment shop "Live" Live {
            include *
        }
        styles {
            element "Zone" {
                stroke #9aa3b2
                background #f3f4f6
                properties {
                    "c4studio.boundary.style" "zone"
                    "c4studio.boundary.tab" "#e5e7eb"
                    "c4studio.fill.opacity" "1"
                }
            }
        }
    }
}
```

A label colour that could not be read on the boundary's fill, such as white chosen for a solid box, is replaced with one that can. The legend has a row for each style of boundary in the view, named by its tag or its [`c4studio.legend`](extensions.html#legend-labels-c4studiolegend) label.

### A label without its type: `c4studio.boundary.type`

A boundary says what it is after its name: `[Group]`, `[Deployment Node: Kubernetes]`. Where the name is enough, leave that out:

```dsl
// in: views
styles {
    element "Group" {
        properties {
            "c4studio.boundary.type" "false"
        }
    }
}
```

The rule for `Group` covers every group, `Boundary` every system and container boundary, and a deployment node goes by its own tags. `true` puts the type back for a rule that has to undo another's. To use other words instead, see [`c4studio.type`](#your-own-words-for-the-type-c4studiotype).

## More shapes: `c4studio.shape`

A style can draw a shape Structurizr has no keyword for:

| Value | What it draws |
| --- | --- |
| `Pill` | A box with round ends. It grows wider to keep a long name on one line, up to 320 pixels. |
| `Chevron` | A block arrow pointing right, notched on the left: one step of a process. |
| `Document` | A page with its top right corner folded: a contract, a file, a form. |
| `Parallelogram` | A box leaning to the right: an input, a requirement. |
| `Card` | A square-cornered card with a line down its left side: a record, a test. |
| `Node` | A box seen from its corner, with a top and a side: a machine. It works on a deployment node with things inside it too. |

```dsl
workspace "Shapes" {
    model {
        balance = element "Available balance" "Data concept" "What a customer can spend." "Concept"
        limit = element "Limit" "Data concept" "The most one payment may be." "Concept"
        balance -> limit "Checked against"
    }
    views {
        custom Concepts {
            include *
        }
        styles {
            element "Concept" {
                shape RoundedBox
                background #0e7c66
                color #ffffff
                properties {
                    "c4studio.shape" "Pill"
                }
            }
        }
    }
}
```

Give the style a plain `shape` too: Structurizr draws that one, and c4studio draws the other. Borders, outline colours and widths work as they do on any shape, and lines end on the outline itself. A Mermaid export uses the nearest shape Mermaid has. The value can also be any shape Structurizr knows, and a later style that sets `shape` wins it back.

## Small shapes: `c4studio.label.position`

A box grows to hold its text. A `Circle`, an `Ellipse` or a `Diamond` can have a size of its own instead: the `width` and `height` of its style, in pixels. A diamond is 56 by 56 without them, the size of a decision in a business process. A name that does not fit inside then goes under the shape.

`c4studio.label.position` puts it there whether or not it fits, for any shape. That is how a business process draws its events:

```dsl
// in: views
styles {
    element "Event" {
        shape Circle
        width 40
        height 40
        metadata false
        properties {
            "c4studio.label.position" "below"
        }
    }
}
```

| Value | What it does |
| --- | --- |
| `below` | The identifier, name, type, tags and description are under the shape, in a readable colour. An icon stays in it. Lines end on the shape. |
| `inside` | They stay inside a circle or diamond that has a size, which grows taller if it must. |

Any other shape is that exact size only when its text is `below`; without a `width` and `height` it is 72 by 48.

## Larger boxes and text: `width`, `height` and `fontSize`

These are Structurizr's own style properties, and c4studio reads them in proportion to Structurizr's defaults: a `width` of 450 and a `fontSize` of 24 are what every box has without a style. So `width 900` is a box twice as wide, and `fontSize 36` is text half as large again. A `height` is on the same scale as the `width`.

```dsl
// in: views
styles {
    element "Gateway" {
        width 700
        height 400
        fontSize 30
    }
    relationship "Main flow" {
        fontSize 30
        width 300
    }
}
```

A box is never smaller than its text needs, nor narrower than usual, whatever its style says. Resizing a box in the Studio wins over its style. On a relationship, `fontSize` is the label's text, and `width` is how wide the label grows before it wraps, where 200 is usual.

## Arrowheads: `c4studio.arrowhead`

Set `c4studio.arrowhead` in a relationship style to choose how its lines end:

| Value | What is drawn |
| --- | --- |
| `filled` | A solid triangle, much like the one a line has when nothing is set. |
| `open` | An unfilled V. |
| `hollow` | A white triangle with an outline, as UML draws a realisation. |
| `none` | No head. |

```dsl
workspace "Arrowheads" {
    model {
        shop = softwareSystem "Shop" "Sells things."
        ledger = softwareSystem "Ledger" "Records sales."
        rule = element "Every sale is recorded" "Requirement" "From the auditors."
        shop -> ledger "Records sales in" "" "Data flow"
        ledger -> rule "Meets" "" "Realises"
    }
    views {
        systemLandscape Heads {
            include *
        }
        styles {
            relationship "Data flow" {
                style solid
                properties {
                    "c4studio.arrowhead" "filled"
                }
            }
            relationship "Realises" {
                style solid
                thickness 1
                properties {
                    "c4studio.arrowhead" "hollow"
                }
            }
        }
    }
}
```

The head takes the line's colour, and the legend's row shows it.

## Badges: `c4studio.badges`

Give an element or a relationship short texts to carry, such as the ids of open questions, risks or decisions:

```dsl
workspace "Badges" {
    model {
        user = person "User" "Orders things."
        shop = softwareSystem "Shop" "Sells things." {
            properties {
                "c4studio.badges" "OPN-002, ASM-008"
            }
        }
        user -> shop "Orders from" {
            properties {
                "c4studio.badges" "RSK-011"
            }
        }
    }
    views {
        systemContext shop Context {
            include *
        }
    }
}
```

On a box they are pills on the top right edge, so they never take room from its text. On a line they follow the first line of the label, or stand alone where there is none. Three or more are drawn as the first and a count, such as `OPN-002 +2`; the tooltip and the Studio's details card list them all. Exported images include them. An instance in a deployment diagram shows its container's badges unless it has its own, and a line drawn for several relationships shows none.

They are red unless a style sets `c4studio.badges.color` to another hex colour, for elements or for relationships.

One kind of record can have its own colour. Name the letters its ids start with, on their own or beside the colour for the rest:

| `c4studio.badges.color` | What it does |
| --- | --- |
| `#7a1fa2` | Every badge is purple. |
| `ASM: #e8741c` | Badges starting `ASM` are orange. The others keep the colour they had. |
| `#b3261e, ASM: #e8741c, DEC: #2443aa` | Badges starting `ASM` are orange, `DEC` blue, and the rest red. |

The letters are white or dark, whichever can be read. Badges in the plain colour come first, then the others in the order you list them, so the one shown before a count such as `+2` is never an assumption while a red one is hidden behind it.

Colour alone is lost in a black-and-white print, and some readers cannot tell red from orange. `c4studio.badges.style` changes how the pill is drawn, and is written the same way:

| `c4studio.badges.style` | What it does |
| --- | --- |
| `solid` | A filled pill, which is what you get without it. |
| `outline` | A white pill with a line in the badge's colour. |
| `dashed` | The same with a dashed line. |
| `ASM: outline, OPN: dashed` | Assumptions are outlined and open points dashed. The others stay as they were. |

The text of an outlined badge is in the badge's colour, or dark where that colour is too pale to read on white. The two properties are independent, so a kind of record can have a colour, a style or both.

## Views side by side

A change is easier to follow when its steps are next to each other. `c4 render` draws several views as one SVG, with each view's title over it:

```bash
c4 render workspace.dsl --panels Today,Interim,Target -o diagrams/
```

Give a set a name in the workspace to use it again:

```dsl
workspace "Panels" {
    model {
        batch = softwareSystem "Payments batch"
        hub = softwareSystem "Payments hub"
    }
    views {
        properties {
            "c4studio.panels.Migration" "Today, Target"
        }
        systemLandscape Today {
            title "Today"
            include batch
        }
        systemLandscape Target {
            title "From July"
            include hub
        }
    }
}
```

`c4 render workspace.dsl --panels Migration` then draws it, and `c4 publish` adds a page for it after the views, with each heading linked to the view's own page. A saved layout, `--perspective`, `--no-title` and `--no-legend` apply to every panel. `c4 lint` reports a key that is not a view.

### A CALM timeline

A FINOS CALM timeline is already such a set: each of its moments names an architecture file. Give the timeline itself to `c4 render`, and it draws one panel for each moment, headed by the moment's name and its `valid-from` date:

```bash
c4 render calm.timeline.json --view containers-architecture -o diagrams/
```

`--view` says which view of each architecture to draw, the first one by default; a moment whose architecture has no such view is left out. To choose it in the file, set `"c4studio.timeline.view"` in the timeline's `metadata`. `--panels calm-1,calm-4` draws only those moments.

`c4 publish calm.timeline.json` publishes the architecture of the `current-moment`, with a page showing every moment side by side. The files must be on disk: c4studio downloads nothing a CALM file names. The Studio opens the architectures one at a time, not the timeline.

## A title from properties

A set of views that show one thing at different moments can share a title pattern. `${name}` in a title is replaced by the property of that name:

```dsl
workspace "Titles" {
    model {
        hub = softwareSystem "Payments hub"
        batch = softwareSystem "Payments batch"
    }
    views {
        properties {
            "scope" "Payments"
        }
        systemLandscape Today {
            title "${scope}: ${moment}"
            include batch
            properties {
                "moment" "Today"
            }
        }
        systemLandscape Target {
            title "${scope}: ${moment}"
            include hub
            properties {
                "moment" "From July"
            }
        }
    }
}
```

The titles read *Payments: Today* and *Payments: From July*. The view's own properties are looked in first, then those of the `views` block, then the workspace's. A `!const` with the same name is filled in when the file is read, so it wins over all of them. `c4 lint` reports a name that nothing sets.

## One row per rule: `c4studio.legend.mode`

By default the key has a row for each different look in the view. When styles are meant to be combined, one for the layer, one for what is new, one for what is in scope, that repeats every caption. `cues` gives each rule one row, and draws only what that rule sets:

```dsl
workspace "Cues" {
    model {
        hub = softwareSystem "Payments hub" {
            tags "New" "In scope"
        }
        core = softwareSystem "Core banking"
        core -> hub "Sends instructions"
    }
    views {
        systemLandscape Cues {
            include *
            properties {
                "c4studio.legend.mode" "cues"
            }
        }
        styles {
            element "New" {
                background #93abee
                properties {
                    "c4studio.legend" "Introduced by this change"
                }
            }
            element "In scope" {
                properties {
                    "c4studio.strokeWidth" "4"
                    "c4studio.legend" "In scope"
                }
            }
        }
    }
}
```

A rule has a row when it has a [`c4studio.legend`](extensions.html#legend-labels-c4studiolegend) text and something in the view uses it. Rows follow the order of the rules, a theme's first. On the workspace, the property applies to every view that does not set its own.

No two rows say the same thing. When several rules share a caption, such as "In scope" for a box and for a line, they share a row, with a swatch for each.

## Numbered lines: `c4studio.ref`

Some lines have more to say than a label has room for. Give one a number, and the key lists what the relationship says, with its technology and its properties:

```dsl
workspace "References" {
    model {
        router = softwareSystem "Payment router"
        ledger = softwareSystem "Payment ledger"
        router -> ledger "Books payments" "SQL" {
            properties {
                "c4studio.ref" "1"
                "volume" "40 a second"
            }
        }
    }
    views {
        systemLandscape Numbered {
            include *
        }
    }
}
```

The key reads *Payment router → Payment ledger: Books payments [SQL] (volume: 40 a second)* beside the number. Relationships that share a number are listed under it together. Collapsing a group numbers its merged lines as well; those numbers carry on after yours, so no number means two things.

## A line's label: `c4studio.label.color`

A relationship's label is grey whatever its line looks like. `line` gives it the line's own colour, so that the two read as one; a colour gives it that colour:

```dsl
workspace "Label colour" {
    model {
        router = softwareSystem "Payment router"
        ledger = softwareSystem "Payment ledger"
        router -> ledger "Books payments"
    }
    views {
        systemLandscape Booked {
            include *
        }
        styles {
            relationship "Relationship" {
                color #111827
                properties {
                    "c4studio.label.color" "line"
                }
            }
        }
    }
}
```

## Who starts it: `c4studio.initiator`

An arrow shows which way the data goes. Who opens the connection can be the other end: a system that polls a queue receives what it asked for. `source` or `target` puts a dot on the line near that end:

```dsl
workspace "Initiator" {
    model {
        core = softwareSystem "Core banking"
        hub = softwareSystem "Payments hub"
        core -> hub "Sends instructions" "MQ" {
            properties {
                "c4studio.initiator" "target"
            }
        }
    }
    views {
        systemLandscape Exchange {
            include *
        }
    }
}
```

The dot is the line's colour, with a white ring, and stays on the line whichever way it is routed.

## The smaller text's colour: `c4studio.color.secondary`

Structurizr's `color` paints all of a box's text, and the type and description are drawn a little fainter than the name. On a coloured box, that can be too faint to read. Choose their colour yourself:

```dsl
workspace "Secondary colour" {
    model {
        ledger = softwareSystem "Ledger" "Every payment and its state."
    }
    views {
        systemLandscape Plain {
            include *
        }
        styles {
            element "Software System" {
                background #e8b33a
                color #111827
                properties {
                    "c4studio.color.secondary" "#2f3744"
                }
            }
        }
    }
}
```

It is drawn exactly as you give it, with nothing faded. A boundary uses it too, where it can be read.

## Your own words for the type: `c4studio.type`

Under a name is what the element is in C4: `[Software System]`, `[Container: Java]`. When the boxes stand for something else, such as the levels of a function map, say so:

```dsl
// in: views
styles {
    element "L4" {
        properties {
            "c4studio.type" "L4 function"
        }
    }
}
```

Everything tagged `L4` now reads `[L4 function]`. It takes the place of the whole line, technology included, on boxes and on boundaries. The same property on an element wins over its styles. A style with `metadata false` still removes the line. The details card goes on saying what the element is in the model.

## Not agreed yet: `c4studio.proposed`

`true` draws a small ring just after the element's name, for something suggested and not yet decided:

```dsl
workspace "Proposed" {
    model {
        contract = softwareSystem "Payment event contract" "Fields, owner and freshness." {
            properties {
                "c4studio.proposed" "true"
            }
        }
    }
    views {
        systemLandscape Ideas {
            include *
        }
    }
}
```

The ring stays with the last word when the name wraps, and it is drawn after a boundary's name too.

## An identifier above the name: `c4studio.label.id`

`true` prints the element's own identifier in small fixed-width letters above its name: the one the DSL gives it, or a CALM node's `unique-id`. Any other text is printed as you wrote it, for an identifier that lives in another system:

```dsl
workspace "Identifiers" {
    model {
        ledger = softwareSystem "Ledger" "Every payment and its state." {
            properties {
                "c4studio.label.id" "true"
            }
        }
        cutoff = softwareSystem "Same-day clearing" "Every payment is cleared the day it arrives." {
            properties {
                "c4studio.label.id" "REQ-014"
            }
        }
        ledger -> cutoff "Meets"
    }
    views {
        systemLandscape Traced {
            include *
        }
    }
}
```

An element written without an identifier in the DSL is given one from its name, and that is what `true` prints. A container in a deployment view prints its container's. A boundary drawn around its parts prints none.

## Tags in the box: `c4studio.tags.show`

One or two short facts, drawn as outlined pills under the element's type:

```dsl
workspace "Tags" {
    model {
        ledger = softwareSystem "Ledger" "Every payment and its state." {
            properties {
                "c4studio.tags.show" "SaaS, eu-west-1"
            }
        }
    }
    views {
        systemLandscape Hosting {
            include *
        }
    }
}
```

The box grows to hold them. What you write is what is drawn: it does not have to match the element's own tags, and adding it changes no style. A pair too long for the box is cut short, with the full text on hover.

### Tags that always show: `c4studio.tags.protected`

Some facts are not for each element to leave out: that a system uses AI, that a spreadsheet does its work, that its data is secret. List those tags on the workspace:

```dsl
workspace "Protected tags" {
    properties {
        "c4studio.tags.protected" "AI, EUC, Secret"
    }
    model {
        scoring = softwareSystem "Fraud scoring" "Scores each payment." "AI" {
            properties {
                "c4studio.tags.show" "SaaS, eu-west-1"
            }
        }
    }
    views {
        systemLandscape Hosting {
            include *
        }
    }
}
```

Every element tagged with one shows it, without a `c4studio.tags.show` of its own. They come first, in the order you list them, and do not count towards the one or two an element may choose, so *Fraud scoring* shows `AI`, `SaaS` and `eu-west-1`. When they do not fit on one row, they take another.

## Signs in the corners: `c4studio.glyph`

An element can carry a small sign for the state it is in, and another for how it changed:

| Value | Where | What it stands for |
| --- | --- | --- |
| `?` | Disc, top right | Not yet named. |
| `hourglass` | Disc, top right | Interim. |
| `cross` | Disc, top right | Retiring. |
| `+` | Square, top left | Added. |
| `~` | Square, top left | Changed. |
| `-` | Square, top left | Removed. |

```dsl
workspace "Signs" {
    model {
        old = softwareSystem "Nightly batch" "Sends payments once a night." {
            properties {
                "c4studio.glyph" "cross"
            }
        }
        new = softwareSystem "Payments hub" "Sends payments as they arrive." {
            properties {
                "c4studio.glyph" "+, hourglass"
            }
        }
        old -> new "Hands over to"
    }
    views {
        systemLandscape Change {
            include *
        }
    }
}
```

Write one, or one for each corner. They sit inside the outline whatever the shape; an ellipse and a hexagon, which have no corners to hold them, have them at the sides. Badges move over for a sign in the same corner, and a long name wraps a little sooner. An icon stays where it was.

A relationship takes the same property and the same signs. They follow the words of its label, or sit on the line alone when it has none:

```dsl
workspace "Signs on lines" {
    model {
        hub = softwareSystem "Payments hub"
        batch = softwareSystem "Nightly batch"
        hub -> batch "Copies payments" "SFTP" {
            properties {
                "c4studio.glyph" "cross"
            }
        }
    }
    views {
        systemLandscape Retiring {
            include *
        }
    }
}
```

### A sign for everything with a tag

`c4studio.glyph` works in a style too, for elements and for relationships, so everything retiring has its cross without writing it on each one:

```dsl
// in: views
styles {
    element "Retiring" {
        properties {
            "c4studio.glyph" "cross"
        }
    }
    relationship "Retiring" {
        properties {
            "c4studio.glyph" "cross"
        }
    }
}
```

What is written on an element or a relationship itself wins, corner by corner: `-` on a retiring element adds its square beside the cross, `hourglass` takes the cross's place, and `none` leaves the element with no sign at all.

### Leaving signs out of a view: `c4studio.glyphs.hide`

What changed matters in the view that shows the change, and is noise in the one that shows where things run. A view can leave signs out:

```dsl
// in: views
systemLandscape Now {
    include *
    properties {
        "c4studio.glyphs.hide" "+, ~, -"
    }
}
```

List the signs to hide. On the workspace it is for every view, and a view with a list of its own, or `none`, goes by that instead. A sign left out is not in the key either.

## What a view is about: `c4studio.highlight`

A view can point at part of itself. What the property names keeps its look, and everything else is drawn faint:

```dsl
workspace "Highlight" {
    model {
        core = softwareSystem "Core banking"
        batch = softwareSystem "Payments batch" "" "Retiring"
        hub = softwareSystem "Payments hub"
        core -> batch "Queues payments" "" "Retiring"
        core -> hub "Sends instructions"
    }
    views {
        systemLandscape Retiring {
            include *
            properties {
                "c4studio.highlight" "tag:Retiring"
            }
        }
    }
}
```

Write one or more, separated by commas:

| Term | What it names |
| --- | --- |
| `tag:Retiring` | Every element and every line with that tag. |
| `batch` | One element, by its identifier or its name. |
| `group:Payments network` | A group. |

A named group, or a system or container drawn as a boundary, keeps everything in it. A line is kept when it is named, and its two ends with it, or when both its ends are. The key says that the faint things are not highlighted.

It looks the same in the Studio, in an image exported from it, in `c4 render` and on a published site. A perspective or an impact you open in the Studio is shown instead. On the workspace the property is for every view, and a view undoes it with `none`. When nothing in a view goes by the names you gave, the view is drawn as usual, and `c4 lint` reports it.
