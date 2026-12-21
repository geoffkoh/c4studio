# Plan: an interactive, themeable architecture portal for `c4 publish`

Status: **complete**, 21 December 2026: PP-313 … PP-317, PRs #377 …
#381. Follows `publish-templates-plan.md` (complete): templates, section
kinds, the `architecture-view` template.

The published site is functional and plain. This plan makes a template
that reads like a professional site, with **theme packs** to restyle it,
and diagrams you can **zoom, pan and click**: a click opens a **drawer**
with everything known about an element, including the business
capabilities it realises, and a **capability lens** colours a diagram by
capability. Dynamic views **play**, data flows **move**. A new sample model,
a retail bank, shows every feature.

## Decisions taken

| # | Question | Decision |
| --- | --- | --- |
| 1 | Self-contained | **Unchanged, and tested.** A published folder has no external reference: no CDN, no remote font, no network call. It works opened from `file://` on a machine with no network. Fonts, the viewer script and its data are files in the folder. A theme whose CSS reaches outside the folder (`url(https://…)`, a remote `@import`) is refused. |
| 2 | Script in the site | **Only when a template says `interactive: true`**, and only c4studio's own viewer: a template still cannot bring code. Every page still works without script; the script adds to what the HTML already shows. `default` and `architecture-view` stay script-free and byte-identical. |
| 3 | The viewer | **The SVG the site already has, made interactive**, not React Flow in the browser. A dependency-free TypeScript package, `packages/viewer`, built to a committed `src/c4studio/publish/assets/viewer.js`, as the Node renderer is. React Flow would bring React, React Flow and ELK (or layouts computed at publish time) for dragging nobody asked for, and a blank page without script. The graph payload (`graph/view_graph.py`) stays the JSON between models and drawings; publishing it as a documented format is a later question. |
| 4 | The viewer's data | One **`model.js`** per site (`window.C4STUDIO_SITE = {…}`): elements, relationships, capabilities, records, data concepts, views. A script, not JSON, because a browser refuses `fetch` on `file://`. Written with `json.dumps(ensure_ascii=True)`, so no character in a name can end the script. |
| 5 | SVG hooks | `svg.ts` wraps each box in `<g class="c4-node" data-c4-id>`, each boundary in `c4-boundary`, each line and label in `c4-edge` / `c4-edge-label` with `data-c4-id`, `data-c4-source`, `data-c4-target` and, in a dynamic view, `data-c4-order`. Always on: attributes only, nothing drawn changes. |
| 6 | Fonts | **Inter**, OFL-1.1, agreed 21 December 2026. Vendored from the `@fontsource-variable/inter` npm tarball (Latin and Latin Extended subsets, variable weight) by `scripts/vendor_inter.py`, integrity-checked as `vendor_tabler.py` does, with its licence beside it in the wheel and in every site that uses it. |
| 7 | Theme packs | A folder: `theme.yaml` (name, description, `mode: light/dark`, `fonts: [inter]`) and `theme.css`, which sets **design tokens** (CSS custom properties: colours, font, radius, shadow, header, eight capability colours), plus any files it references (a logo, its own fonts). Chosen by `c4 publish --theme`, then `c4studio.publish.theme`, then the template's `theme`. `--list-themes`, `--copy-theme`. Bundled: `corporate` (light, navy), `slate` (neutral, teal), `midnight` (dark). A theme only sets tokens and rules; element colours stay the model's, because they mean something. |
| 8 | The professional template | A new `portal` layout (an app bar with logo, title and search; tabs; a side list as a card; content in cards; breadcrumbs; a footer), a `dashboard` section kind (counts, capability coverage, requirement and decision status, key views), and a bundled **`architecture-portal`** template: interactive, `corporate` by default. |
| 9 | Capabilities in diagrams | When a template has a `capability-map` section, every interactive diagram gets a **capability lens** (colour boxes by level-1 capability, or highlight one capability's elements), the drawer lists each element's capabilities as paths, and each capability page draws the elements that realise it (a view built in memory, as data lineage does) with them highlighted. |
| 10 | Animation | Zoom eases; hovering a box makes its lines march (as the Studio does); dynamic views play and step, with each step's text as a caption; data-flow lines move in the direction the data goes. All of it off under `prefers-reduced-motion`. No dragging. |

## Code shape

- `packages/diagram-core/src/svg.ts`: the hooks (decision 5).
- `src/c4studio/publish/sitedata.py`: builds `model.js` from the site.
- `src/c4studio/publish/assets/`: `viewer.js` (built), fonts and licence.
- `src/c4studio/publish/themes/<name>/`: bundled theme packs;
  `publish/theme.py` loads and checks them.
- `template.yaml` gains `interactive` and `theme`; frames gain `$head` and
  `$scripts`, which built-in frames place so that empty values leave
  today's bytes alone.
- `packages/viewer/`: pan and zoom, drawer, hover, lens, playback, search.
  Tested by Playwright over a site published from a sample.

## Tickets, in order

1. **PP-313** SVG hooks, `model.js`, `interactive`, `$head`/`$scripts`.
2. **PP-314** `packages/viewer`: zoom, pan, drawer, hover, playback, data
   flow, capability lens, search. Playwright over a published site.
3. **PP-315** Theme packs and Inter.
4. **PP-316** The `portal` layout, the `dashboard` kind, capability
   highlight diagrams, and the bundled `architecture-portal` template.
5. **PP-317** The showcase model (a retail bank), the "Publishing a site"
   page, and a second live example on the project site.

## Risks

- **Bundle weight.** The viewer should stay in the tens of kilobytes; the
  build prints its size and a test holds a ceiling.
- **Zoom versus page scroll.** A plain wheel scrolls the page; zoom is
  pinch, ⌘/Ctrl + wheel, the buttons or the keyboard, and the diagram says
  so on first use.
- **Theme CSS is author-written.** It is copied, not run, but it can hide
  content; the self-containment check is the only check it gets.
