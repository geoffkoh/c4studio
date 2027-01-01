# Diagrams in a web page

`c4studio.js` draws C4 diagrams inside a web page of your own, from Structurizr DSL or FINOS CALM. There is nothing to install and no server: the page holds the model, or a link to it, and the reader's browser draws it. The pictures are the ones `c4 render` makes.

Try it. Change a name or add a relationship, and the diagram follows:

{{live-diagram}}

## Which c4studio to install

Two packages share the name, and do different jobs:

| Package | Get it with | What it is for |
| --- | --- | --- |
| [c4studio on npm](https://www.npmjs.com/package/c4studio) | two `<script>` tags, or `npm install c4studio` | Drawing diagrams in your own web page. This guide. |
| [c4studio on PyPI](https://pypi.org/project/c4studio/) | `pipx install c4studio` | The `c4` command: the Studio, checking, rendering, and [publishing a whole site](publishing.html). [Getting started](getting-started.html) covers it. |

Each has its own version number. You do not need one to use the other.

If you want a site with a page for every diagram, and your documents beside them, `c4 publish` makes one for you. Use `c4studio.js` when the page is already yours: a blog, a wiki, a handbook.

{{browser-guide}}
