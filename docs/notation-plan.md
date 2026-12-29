# Plan: a house notation c4studio can draw

Status: **complete** (PP-362 … PP-388, agreed 28 December, finished
29 December 2026).

A house notation (hue for the layer, fill for the owner, line weight for
scope, badges for records) drawn from a theme file and per-element
properties. Everything is a general feature any workspace can use; nothing
here knows the notation itself.

## Rules every ticket keeps

- `c4 render` and the Studio draw the same thing. What is new is drawn from
  one description both share (`packages/diagram-core/src/drawing.ts`),
  rather than once in SVG and once in CSS.
- A workspace still opens in Structurizr: new things are `c4studio.*`
  properties, which it ignores, over standard values it draws instead.
- A diagram that uses none of this is unchanged.
- A value c4studio cannot use is ignored and reported by `c4 lint`, and so
  in the Studio's model checks: the way `c4studio.iconTint` already works.

## Decisions

- **Which styles reach a boundary.** Rules for `Boundary`,
  `Boundary:<type>`, `Group` and `Group:<name>`, which are Structurizr's
  names, and rules for the element's own written tags. Rules for `Element`
  or a whole kind do not: 17 deployment-node boundaries in the samples
  would have changed. A background with no opacity set draws as a wash.
- **Names** follow the existing keys: camelCase, dots for a family.
  `c4studio.badge` already colours the "i" button, so the new colour key is
  `c4studio.badges.color`.
- **Fractional widths** need keys of their own, because Structurizr takes
  whole numbers.
- **CALM** has no tags; `c4studio.tags` in a node's or relationship's
  metadata gives it some.

## Tickets

| # | Ticket | What |
| --- | --- | --- |
| 1 | PP-362 | `c4studio.*` keys and tags from CALM metadata |
| 2 | PP-363 | Fractional widths |
| 3 | PP-364 | Themable boundaries |
| 4 | PP-365 | Zones |
| 5 | PP-366 | Arrowhead kinds |
| 6 | PP-367 | Badges |
| 7 | PP-368 | Corner glyphs |
| 8 | PP-369 | Shared outlines, and `Pill` |
| 9 | PP-370 | `Chevron` |
| 10 | PP-371 | `Document` |
| 11 | PP-372 | `Parallelogram` and `Card` |
| 12 | PP-373 | `Node` |
| 13 | PP-374 | Hatch fill |
| 14 | PP-375 | Tag row |
| 15 | PP-376 | ID line |
| 16 | PP-377 | Proposed marker |
| 17 | PP-378 | Secondary text colour |
| 18 | PP-379 | Initiator dot |
| 19 | PP-380 | Mid-line glyph |
| 20 | PP-381 | Label colour |
| 21 | PP-382 | Numbered references |
| 22 | PP-383 | A key with one row per cue |
| 23 | PP-384 | Titles from properties |
| 24 | PP-385 | Transition panels |
| 25 | PP-386 | CALM timelines |
| 26 | PP-387 | Greyscale and colour-vision preview |
| 27 | PP-388 | The samples, complete and pinned |

## The extension

A second brief, done one ticket at a time by the same rules.

| Ticket | What |
| --- | --- |
| PP-399 | Dotted lines are round dots |
| PP-400 | Badge colours by how the identifier starts |
| PP-401 | Circles at their style's size, and the text below a shape |
| PP-402 | `Diamond` |
| PP-403 | `c4studio.glyph` in a style |
| PP-404 | A view can hide glyphs |
| PP-405 | `c4studio.type` replaces the type line |
| PP-406 | The key never repeats a caption |
| PP-407 | The proposed ring keeps clear of the name and the fold |
| PP-408 | Boundary labels without their type |
| PP-409 | A view with no relationships is a grid |
| PP-410 | CALM: groups and views of the architecture's own |
| PP-411 | `Group:BA-PRC-*` styles every group whose name starts so |
| PP-412 | Protected tags |
| PP-413 | A highlighted view |
| PP-414 | The `unbacked-dependency` check |
| PP-415 | One sample folder for both languages, with one theme |
| PP-416 | `c4studio.badges.style` |
