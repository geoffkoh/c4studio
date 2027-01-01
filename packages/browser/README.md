# c4studio

Draws [C4](https://c4model.com/) architecture diagrams in a web page, from
[Structurizr DSL](https://docs.structurizr.com/dsl) or
[FINOS CALM](https://calm.finos.org/). There is no server: the page reads the
model and draws it.

It is the browser half of [c4studio](https://geoffkoh.github.io/c4studio/),
which also has a command line, an editor and site publishing (`pip install
c4studio`). The two draw the same pictures.

> **Experimental.** Until 1.0, a minor version may change the block format or
> the functions below. Name a version in your links, as the examples do.

## Draw a model

Load two scripts, ELK first, and write the model in the page:

```html
<script src="https://cdn.jsdelivr.net/npm/c4studio@0.2.0/dist/elk.bundled.js"></script>
<script src="https://cdn.jsdelivr.net/npm/c4studio@0.2.0/dist/c4studio.js"></script>

<script type="application/c4studio">
workspace {
    model {
        customer = person "Customer"
        shop = softwareSystem "Shop" {
            web = container "Web App" "Takes orders" "React"
            db = container "Database" "Keeps orders" "PostgreSQL"
        }
        customer -> web "Buys from"
        web -> db "Saves to"
    }
    views {
        systemContext shop "Context" "Who uses the shop" {
            include *
            autoLayout lr
        }
        container shop "Containers" "Inside the shop" {
            include *
            autoLayout lr
        }
    }
}
</script>
```

The diagram appears where the last script is. This model has two views, so it
has two tabs. A CALM architecture goes in the same place as the DSL.

To host the files yourself, run `npm install c4studio` and copy
`node_modules/c4studio/dist/` to your site, `elkjs-LICENSE.md` included.

## Choose the views

Start the block with a header. `view` names one view, or several:

```html
<script src="https://cdn.jsdelivr.net/npm/c4studio@0.2.0/dist/elk.bundled.js"></script>
<script src="https://cdn.jsdelivr.net/npm/c4studio@0.2.0/dist/c4studio.js"></script>

<script type="application/c4studio">
---
view: People
---
workspace {
    model {
        customer = person "Customer"
        shop = softwareSystem "Shop"
        customer -> shop "Buys from"
    }
    views {
        systemLandscape "Everything" {
            include *
        }
        systemContext shop "People" "Who uses the shop" {
            include *
        }
    }
}
</script>
```

One view is a picture, several are tabs, and with no `view` you get them all.

## Draw from a file

`source` names a file in place of a model. The library never fetches anything
itself, so `mount` takes a function that gives it a file's text, or `null`
when there is no such file:

```html
<script src="https://cdn.jsdelivr.net/npm/c4studio@0.2.0/dist/elk.bundled.js"></script>
<script src="https://cdn.jsdelivr.net/npm/c4studio@0.2.0/dist/c4studio.js"></script>

<div id="diagram"></div>
<script>
  const block = `---
source: docs/workspace.dsl
view: Containers
---`;
  c4studio.mount(document.getElementById("diagram"), block, {
    readFile: async (path) => {
      const reply = await fetch("/models/" + path);
      return reply.ok ? reply.text() : null;
    },
  });
</script>
```

This reads `/models/docs/workspace.dsl`. Files the model names, such as an
`!include` or a theme, are asked for in the same way. A page opened from disk
cannot `fetch`, so this needs a web server.

## Show the source

Readers can see and copy the model behind a diagram, if you let them. Add
`data-show-source` to the block:

```html
<script src="https://cdn.jsdelivr.net/npm/c4studio@0.2.0/dist/elk.bundled.js"></script>
<script src="https://cdn.jsdelivr.net/npm/c4studio@0.2.0/dist/c4studio.js"></script>

<script type="application/c4studio" data-show-source>
workspace {
    model {
        customer = person "Customer"
        shop = softwareSystem "Shop"
        customer -> shop "Buys from"
    }
    views {
        systemContext shop "People" "Who uses the shop" {
            include *
        }
    }
}
</script>
```

With `mount`, pass `showSource: true`. For a block with `source`, it shows that
file, and not the files it includes. It cannot be edited: for that, use the
Studio (`c4 webapp`).

## Functions

| | |
|---|---|
| `c4studio.mount(element, block, { readFile, showSource })` | Draws a block into an element. A mistake is shown there as a message. |
| `c4studio.load(block, { readFile })` | Resolves to `{ views, warnings, source }`. `source` has the model's `text`, and its `path` when it came from a file. Each view has a `key`, a `title` and `svg()`, which resolves to the SVG text. Rejects on a mistake. |
| `c4studio.run()` | Draws the blocks on the page that are not drawn yet. It runs by itself when the page loads; call it after adding blocks. |

## What it does not do

- **Import as a module.** It is a classic script with a global, `c4studio`.
- **Everything the DSL has.** Icons kept as image files, `workspace extends`,
  custom and image views, and Structurizr JSON are refused with a message.
- **Load themes from the web.** They are left out with a warning. A theme file
  that `readFile` gives works.

It is tested in Chromium, Firefox and WebKit, which is Safari's engine. A page
with a content security policy must allow `img-src blob:` and inline styles.

## Licence

MIT, and the licences of what is bundled are at the end of `c4studio.js`.
`elk.bundled.js` is [elkjs](https://github.com/kieler/elkjs), unchanged, under
EPL-2.0 (`elkjs-LICENSE.md`).
