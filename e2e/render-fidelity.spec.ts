import { createRequire } from "node:module";

import { expect, test, type Page } from "@playwright/test";

import type { ElkEngine } from "../packages/diagram-core/src/layoutElk";
import { nodeDrawnBox } from "../packages/diagram-core/src/nodeMetrics";
import { renderSvg, type GraphPayload } from "../packages/diagram-core/src/svg";

import { openFile } from "./helpers";

/**
 * `c4 render` draws what the Studio draws, and the Studio is the
 * reference. Each box comes from `nodeDrawnBox`, worked out from the
 * Studio's CSS rather than measured (the renderer has no DOM): every
 * element in these samples, measured on the canvas, must be the box the
 * arithmetic says (PP-257). And every line on the canvas must be a line
 * `renderSvg` draws, which is what `c4 render` calls (PP-261).
 */
// The text is wrapped from glyph widths measured in the macOS system
// font; elsewhere the browser's own font breaks lines in other places.
test.skip(process.platform !== "darwin", "the glyph table is the macOS system font");

/** ELK as `c4 render` loads it. Without a loader `renderSvg` quietly lays
    out with dagre, so a view the Studio draws with ELK (the default since
    PP-305) would be compared with a different layout. */
const loadElk = async (): Promise<ElkEngine> => {
  const ELK = createRequire(__filename)("elkjs/lib/elk.bundled.js") as new () => ElkEngine;
  return new ELK();
};

const VIEWS: [file: string, key: string][] = [
  ["rendering-checks/shapes/workspace.dsl", "Containers"],
  ["rendering-checks/shapes/workspace.dsl", "Context"],
  ["rendering-checks/shapes/workspace.dsl", "OwnShapes"],
  ["rendering-checks/shapes/workspace.dsl", "Machines"],
  ["rendering-checks/line-styles/workspace.dsl", "Containers"],
  ["rendering-checks/icons-and-groups/workspace.dsl", "Containers"],
  ["rendering-checks/sizes/workspace.dsl", "sizes"],
  ["rendering-checks/icon-positions/workspace.dsl", "positions"],
  ["rendering-checks/deployment-flow/workspace.dsl", "LiveDeployment"],
  ["rendering-checks/deployment-flow/workspace.dsl", "BookARide"],
];

async function open(page: Page, file: string, key: string) {
  // Layout and expansion are per-user state on disk; answered here.
  await page.route(/\/api\/views\/[^/]+\/(expansion|layout|line-style)$/, (route) =>
    route.request().method() === "GET"
      ? route.fallback()
      : route.fulfill({ status: 200, contentType: "application/json", body: "{}" }),
  );
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/");
  const rail = page.locator(".rail--left");
  if (await rail.isVisible()) await rail.click();
  await page.getByRole("searchbox", { name: "Search files" }).fill(file);
  // Waits for the load: the listing is the previous one until then, and a
  // view clicked in it is replaced by the default view when the load lands.
  await openFile(page, file);
  let title = "";
  await expect
    .poll(async () => {
      const views = (await (await page.request.get("/api/views")).json()) as {
        key: string;
        title: string;
        type: string;
      }[];
      const view = Array.isArray(views) ? views.find((v) => v.key === key) : undefined;
      // The sidebar names a view by its title and type.
      title = view ? `${view.title} ${view.type}` : "";
      return title !== "" && (await page.getByRole("button", { name: title, exact: true }).count()) > 0;
    })
    .toBe(true);
  await page.getByRole("button", { name: title, exact: true }).first().click();
  await expect(page.locator(".react-flow__node-element").first()).toBeVisible({ timeout: 20_000 });
  await page.waitForLoadState("networkidle");
  return (await (await page.request.get(`/api/views/${key}/graph`)).json()) as GraphPayload;
}

for (const [file, key] of VIEWS) {
  test(`every box in ${file} ${key} is drawn as tall as the Studio draws it`, async ({ page }) => {
    const nodes = (await open(page, file, key)).nodes.filter((n) => n.data.kind !== "boundary" && !n.size);
    expect(nodes.length).toBeGreaterThan(1);
    const measured = await page.evaluate(() => {
      // To the fraction of a pixel: `offsetHeight` rounds, which would hide
      // a line-height a few hundredths out.
      const viewport = document.querySelector(".react-flow__viewport") as HTMLElement;
      const zoom = new DOMMatrix(getComputedStyle(viewport).transform).a;
      return Object.fromEntries(
        [...document.querySelectorAll<HTMLElement>(".react-flow__node-element")].map((n) => [
          n.dataset.id,
          n.getBoundingClientRect().height / zoom,
        ]),
      );
    });
    const off = nodes
      .map((n) => ({ label: n.data.label, studio: measured[n.id], render: nodeDrawnBox(n.data).height }))
      .filter((n) => n.studio === undefined || Math.abs(n.studio - n.render) > 0.1);
    expect(off).toEqual([]);
  });
}

/** A path's numbers: its commands differ in spacing, not in meaning. */
const numbers = (d: string) => (d.match(/-?\d+(?:\.\d+)?/g) ?? []).map(Number);

for (const [file, key] of VIEWS) {
  test(`every line in ${file} ${key} is drawn where the Studio draws it`, async ({ page }) => {
    const payload = await open(page, file, key);
    // Lines are drawn once their boxes are measured.
    let studio: string[] = [];
    await expect
      .poll(async () => {
        studio = await page.evaluate(() =>
          [...document.querySelectorAll(".react-flow__edge-path")].map((p) => p.getAttribute("d") ?? ""),
        );
        return studio.length;
      })
      .toBeGreaterThan(0);
    const svg = await renderSvg(payload, { showLegend: false, loadElk });
    const drawn = [...svg.matchAll(/<path d="([^"]+)" fill="none" stroke=/g)].map((m) => numbers(m[1]));
    // Within half a pixel: the renderer writes coordinates to two places.
    const near = (a: number[], b: number[]) => a.length === b.length && a.every((v, i) => Math.abs(v - b[i]) <= 0.5);
    const missing = studio.filter((d) => !drawn.some((r) => near(numbers(d), r)));
    expect(missing).toEqual([]);
  });
}

for (const [file, key] of VIEWS) {
  test(`the legend in ${file} ${key} is the Studio's, in size and place`, async ({ page }) => {
    const payload = await open(page, file, key);
    await expect(page.locator(".legend")).toBeVisible();
    const studio = await page.evaluate(() => {
      const viewport = document.querySelector(".react-flow__viewport") as HTMLElement;
      const zoom = new DOMMatrix(getComputedStyle(viewport).transform).a;
      const legend = document.querySelector(".legend") as HTMLElement;
      const node = legend.closest(".react-flow__node") as HTMLElement;
      const at = new DOMMatrix(getComputedStyle(node).transform);
      const box = legend.getBoundingClientRect();
      return { x: at.e, y: at.f, width: box.width / zoom, height: box.height / zoom };
    });
    const svg = await renderSvg(payload, { loadElk });
    // The panel: drawn half a pixel in, so its 1px border is inside it.
    const match = svg.match(
      /<rect x="([\d.-]+)" y="([\d.-]+)" width="([\d.]+)" height="([\d.]+)" rx="6" fill="#ffffff"/,
    );
    expect(match).not.toBeNull();
    const [x, y, width, height] = match!.slice(1).map(Number);
    const render = { x: x - 0.5, y: y - 0.5, width: width + 1, height: height + 1 };
    // The width is its labels' width: summed glyph by glyph here, kerned
    // in pairs by the browser, which takes a fraction of a pixel off some
    // labels ("Relationship" is 0.6px narrower on the canvas).
    // The width adds up two columns of words, each measured to a fraction.
    const tolerance = { x: 0.5, y: 0.5, width: 1.5, height: 0.5 };
    for (const side of ["x", "y", "width", "height"] as const) {
      expect(Math.abs(render[side] - studio[side]), `${side}: ${render[side]} vs ${studio[side]}`).toBeLessThan(
        tolerance[side],
      );
    }
  });
}
