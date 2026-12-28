# Your own notation

Many teams draw architecture to a house notation: the colour says which layer a thing belongs to, the fill says whose it is, the weight says what is in scope. This page covers the properties that let a **theme file** and a few properties in the model draw one, beyond what Structurizr's styles can say.

Everything here is an ordinary property with a name starting `c4studio.`, so other Structurizr tools ignore it and draw the standard style beneath. Keep a standard value alongside, such as `strokeWidth 2` beside `"c4studio.strokeWidth" "1.5"`, and the workspace looks sensible in both.

The Studio, `c4 render`, a published site and the VS Code preview all draw these the same way.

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
