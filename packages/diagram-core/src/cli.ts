/**
 * The Node entry point `c4 render` drives.
 *
 * Reads a view graph payload as JSON on stdin, or `{panels: [{title,
 * payload}]}` for several views in one drawing, and writes an SVG document
 * to stdout — one process per diagram, no server, no browser. Python owns
 * parsing and view semantics; this owns layout and painting, so neither
 * side re-implements the other.
 *
 * Usage: node diagram-render.mjs [--title "..."] [--padding 24]
 *                                 [--no-title] [--no-legend]
 *                                 [--perspective "Security"] < graph.json
 */

import { createRequire } from "node:module";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

import type { ElkEngine } from "./layoutElk";
import { renderPanels, renderSvg, type GraphPayload, type Panel } from "./svg";

/**
 * elkjs, loaded from the copy shipped beside this script in the Python
 * package (PP-277). The build leaves it out of this bundle so the wheel
 * carries one copy, which the Studio is served too. The path is computed
 * rather than written as a literal so the bundler does not inline it.
 */
async function loadElk(): Promise<ElkEngine> {
  const here = dirname(fileURLToPath(import.meta.url));
  const require = createRequire(import.meta.url);
  const ELK = require(join(here, "elk.bundled.js")) as new () => ElkEngine;
  return new ELK();
}

interface CliOptions {
  title?: string;
  padding?: number;
  showTitle?: boolean;
  showLegend?: boolean;
  perspective?: string;
}

function parseArgs(argv: string[]): CliOptions {
  const options: CliOptions = {};
  for (let i = 0; i < argv.length; i++) {
    if (argv[i] === "--title") options.title = argv[++i];
    else if (argv[i] === "--padding") options.padding = Number(argv[++i]);
    else if (argv[i] === "--no-title") options.showTitle = false;
    else if (argv[i] === "--no-legend") options.showLegend = false;
    else if (argv[i] === "--perspective") options.perspective = argv[++i];
  }
  return options;
}

async function readStdin(): Promise<string> {
  const chunks: Buffer[] = [];
  for await (const chunk of process.stdin) chunks.push(Buffer.from(chunk));
  return Buffer.concat(chunks).toString("utf8");
}

async function main(): Promise<void> {
  const options = parseArgs(process.argv.slice(2));
  const raw = await readStdin();
  if (!raw.trim()) throw new Error("no graph payload on stdin");
  const given = JSON.parse(raw) as GraphPayload | { panels: Panel[] };
  process.stdout.write(
    "panels" in given
      ? await renderPanels(given.panels, { ...options, loadElk })
      : await renderSvg(given, { ...options, loadElk }),
  );
}

main().catch((error: unknown) => {
  process.stderr.write(
    `diagram-render: ${error instanceof Error ? error.message : String(error)}\n`,
  );
  process.exit(1);
});
