import { defineConfig } from "vite";

// The viewer an interactive `c4 publish` site loads (PP-314), bundled into
// one classic script and one stylesheet that ship inside the Python
// package and are copied into every interactive site. A classic script,
// not a module: a browser refuses a module on a file:// page, and a
// published site must work opened from disk. Nothing is external; there
// is nothing to fetch.
export default defineConfig({
  build: {
    target: "es2020",
    outDir: "../../src/c4studio/publish/assets",
    emptyOutDir: false,
    minify: true,
    cssCodeSplit: false,
    lib: {
      entry: "src/main.ts",
      formats: ["iife"],
      name: "C4StudioViewer",
      fileName: () => "viewer.js",
      cssFileName: "viewer",
    },
    rollupOptions: {
      output: {
        postBanner:
          "/* c4studio site viewer: generated from packages/viewer by `npm run build`. Do not edit. */",
      },
    },
  },
});
