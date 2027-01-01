/**
 * Writes `dist/demo/`, three pages to open from disk, using the online shop:
 * `editor.html` (type a model, see it drawn), `document.html` (blocks on an
 * ordinary page) and `github.html` (each block alone in a sandboxed frame, with
 * no network, as a site such as GitHub would draw it).
 */
import { copyFileSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

const at = (path) => fileURLToPath(new URL(path, import.meta.url));
const read = (path) => readFileSync(at(path), "utf8").replaceAll("\r\n", "\n");
const shop = (name) => read(`../../../samples/online-shop/${name}`);
const template = (name, parts) => read(`../demo/${name}`).replace(/\{\{(\w+)\}\}/g, (_, part) => parts[part]);
const html = (text) => text.replace(/[&<>"]/g, (c) => `&#${c.charCodeAt(0)};`);
/** JSON that cannot end the script element it is written in. */
const json = (value) => JSON.stringify(value).replaceAll("<", "\\u003c");

const out = at("../dist/demo/");
mkdirSync(out, { recursive: true });
copyFileSync(at("../dist/c4studio.js"), `${out}c4studio.js`);
for (const name of ["elk.bundled.js", "elkjs-LICENSE.md"]) copyFileSync(at(`../../../src/c4studio/renderer/${name}`), out + name);

const dsl = shop("workspace.dsl"), calm = shop("shop.architecture.json"), theme = shop("shop.theme.json");
writeFileSync(`${out}editor.html`, template("editor.html", { SAMPLES: json({ dsl, calm, theme }) }));

const header = (...lines) => `---\n${lines.join("\n")}\n---\n`;
const block = (...lines) => `<script type="application/c4studio">\n${header(...lines)}</script>`;
const files = { "docs/workspace.dsl": dsl, "docs/shop.architecture.json": calm, "docs/shop.theme.json": theme };
writeFileSync(`${out}document.html`, template("document.html", {
  FILES: Object.entries(files).map(([name, text]) => `<script type="application/c4studio-file" data-name="${name}">${text.replaceAll("</", "<\\/")}</script>`).join("\n"),
  CONTEXT: block("source: docs/workspace.dsl", "view: Context"),
  CONTAINERS: block("source: docs/workspace.dsl", "view: Containers"),
  CALM: block("source: docs/shop.architecture.json", "view: inside, flow-checkout"),
}));

// The styles in a file of their own, so the page shows an include being found.
const styles = /^ {8}styles \{[\s\S]*?^ {8}\}\n/m.exec(dsl)?.[0];
if (!styles) throw new Error("the online shop's styles block has moved");
const repository = {
  "docs/workspace.dsl": dsl.replace(styles, "        !include ../shared/styles.dsl\n"),
  "shared/styles.dsl": styles,
  "docs/calm/shop.architecture.json": calm,
  "docs/calm/shop.theme.json": theme,
};
const signup = `workspace "Signup" {
    model {
        visitor = person "Visitor"
        signup = softwareSystem "Signup" {
            form = container "Form" "Collects details" "React"
            store = container "Accounts" "Keeps accounts" "PostgreSQL"
        }
        visitor -> form "Fills in"
        form -> store "Saves to" "SQL"
    }
    views {
        systemContext signup "Context" "Who uses signup" {
            include *
            autoLayout lr
        }
        container signup "Inside" "What signup is made of" {
            include *
            autoLayout lr
        }
    }
}`;
const blocks = [
  ["h1", "Acme Shop"],
  ["p", "A document as its author would write it. Every diagram below is one code block."],
  ["h2", "The model in the block"],
  ["p", "Nothing but the block's own text is needed, as for Mermaid. With no view named, there is a tab for each."],
  ["block", signup],
  ["p", "The same model, showing one view."],
  ["block", header("view: Inside") + signup],
  ["h2", "The model in a file"],
  ["p", "Structurizr DSL. The file includes another, for its styles."],
  ["block", header("source: docs/workspace.dsl", "view: Context")],
  ["p", "Further down the page, a different view of the same file."],
  ["block", header("source: docs/workspace.dsl", "view: Containers")],
  ["p", "FINOS CALM, with two of its five views. It names a theme beside it."],
  ["block", header("source: docs/calm/shop.architecture.json", "view: inside, flow-checkout")],
  ["h2", "A mistake"],
  ["p", "A view that does not exist."],
  ["block", header("source: docs/workspace.dsl", "view: Contaners")],
].map(([kind, text]) => kind !== "block" ? `<${kind}>${html(text)}</${kind}>`
  : `<details class="src"><summary>The block</summary><pre>\`\`\`c4studio\n${html(text.trim())}\n\`\`\`</pre></details>
<iframe sandbox="allow-scripts" title="Diagram" data-block="${html(text)}"></iframe>`);
// Chrome lets no sandboxed frame load a script from disk, so each one holds the library.
const library = ["elk.bundled.js", "c4studio.js"].map((name) => `<script>${readFileSync(out + name, "utf8").replaceAll("</script", "<\\/script")}</script>`).join("");
writeFileSync(`${out}github.html`, template("github.html", {
  BLOCKS: blocks.join("\n"), FRAME: json(template("frame.html", { LIBRARY: library })), REPOSITORY: json(repository),
}));
