import { fileURLToPath } from "node:url";
import { defineConfig } from "vite";

const src = (name: string) => fileURLToPath(new URL(`src/${name}`, import.meta.url));

/**
 * Two builds into `dist/`, neither committed:
 *
 * - `c4studio.js`, the library, a classic script with the global `c4studio`.
 *   ELK is not in it: a page loads `elk.bundled.js` first.
 * - `reader.mjs` (`--mode reader`), the readers alone for Node, which
 *   `tests/test_browser_reader.py` compares with Python's.
 */
export default defineConfig(({ mode }) =>
  mode === "reader"
    ? {
        build: {
          emptyOutDir: false,
          minify: false,
          lib: { entry: src("read.ts"), formats: ["es"], fileName: () => "reader.mjs" },
        },
      }
    : {
        define: {
          // dagre takes graphlib from `require` only when there is one, and
          // otherwise from a global no page has.
          "typeof require": '"function"',
          "process.env.NODE_ENV": '"production"',
        },
        build: {
          lib: { entry: src("browser.ts"), name: "c4studio", formats: ["iife"], fileName: () => "c4studio.js" },
        },
      },
);
