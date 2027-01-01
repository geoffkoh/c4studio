import { copyFileSync, existsSync, readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { defineConfig, type Plugin } from "vite";

const at = (path: string) => fileURLToPath(new URL(path, import.meta.url));

/**
 * Ends the library with the licence of every package bundled in it, as they
 * ask, found from what was bundled so that a new one cannot be forgotten. In
 * the file itself, because people copy that one file.
 */
const licences = (): Plugin => ({
  name: "c4studio-licences",
  enforce: "post",
  generateBundle(_, bundle) {
    for (const chunk of Object.values(bundle)) {
      if (chunk.type !== "chunk") continue;
      const folders = new Map<string, string>();
      for (const id of Object.keys(chunk.modules)) {
        const found = /^\0?(.*\/node_modules\/((?:@[^/]+\/)?[^/]+))\//.exec(id.replaceAll("\\", "/"));
        if (found) folders.set(found[2], found[1]);
      }
      const texts = [["c4studio", at(".")] as const, ...[...folders].sort()].map(([name, folder]) => {
        const file = ["LICENSE", "LICENSE.md", "LICENSE.txt"].map((f) => `${folder}/${f}`).find(existsSync);
        if (!file) throw new Error(`${name} is bundled and has no licence file`);
        return `${name}\n\n${readFileSync(file, "utf8").replaceAll("\r\n", "\n").replaceAll("*/", "* /").trim()}`;
      });
      chunk.code += `\n/*!\n${texts.join(`\n\n${"-".repeat(60)}\n\n`)}\n*/\n`;
    }
  },
  writeBundle() {
    for (const name of ["elk.bundled.js", "elkjs-LICENSE.md"]) copyFileSync(at(`../../src/c4studio/renderer/${name}`), at(`dist/${name}`));
  },
});

/**
 * Two builds into `dist/`, neither committed:
 *
 * - `c4studio.js`, the library, a classic script with the global `c4studio`,
 *   and beside it `elk.bundled.js`, which a page loads first. These are what
 *   the npm package holds.
 * - `reader.mjs` (`--mode reader`), the readers alone for Node, which
 *   `tests/test_browser_reader.py` compares with Python's.
 */
export default defineConfig(({ mode }) =>
  mode === "reader"
    ? {
        build: {
          emptyOutDir: false,
          minify: false,
          lib: { entry: at("src/read.ts"), formats: ["es"], fileName: () => "reader.mjs" },
        },
      }
    : {
        plugins: [licences()],
        define: {
          // dagre takes graphlib from `require` only when there is one, and
          // otherwise from a global no page has.
          "typeof require": '"function"',
          "process.env.NODE_ENV": '"production"',
        },
        build: {
          lib: { entry: at("src/browser.ts"), name: "c4studio", formats: ["iife"], fileName: () => "c4studio.js" },
        },
      },
);
