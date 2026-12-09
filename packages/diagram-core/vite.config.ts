import { defineConfig } from "vite";

// Bundle the headless renderer into a single dependency-free ES module that
// ships inside the Python package, so `c4 render` works from an
// installed wheel with nothing but a `node` binary — no npm install, no
// node_modules. dagre is bundled in; nothing is left external. elkjs is
// not imported here at all: the build copies it beside this bundle and the
// renderer loads it from there on demand (scripts/copy-elk.mjs, PP-277).
export default defineConfig({
  build: {
    target: "node18",
    outDir: "../../src/c4studio/renderer",
    emptyOutDir: false,
    minify: false,
    lib: {
      entry: "src/cli.ts",
      formats: ["es"],
      fileName: () => "diagram-render.mjs",
    },
    rollupOptions: {
      // Node's own modules stay imports — they are what `node` provides.
      // Bundled, Vite swaps them for empty browser stubs.
      external: [/^node:/],
      output: {
        codeSplitting: false,
        banner:
          "// c4studio headless renderer: generated from packages/diagram-core " +
          "by `npm run build`. Do not edit.",
      },
    },
  },
});
