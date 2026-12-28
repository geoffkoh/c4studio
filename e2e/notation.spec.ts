import { expect, test, type Page } from "@playwright/test";

import { nodeDrawnBox } from "../packages/diagram-core/src/nodeMetrics";
import type { GraphPayload } from "../packages/diagram-core/src/svg";

import { openFile, settled } from "./helpers";

/**
 * The house-notation features (PP-362 on), on the sample that uses them all.
 *
 * What is drawn comes from one description both renderers share, so these
 * check that the Studio puts it on the page, in the right place and at the
 * right size, rather than comparing two implementations.
 */
const SAMPLE = "notation_v0.5.dsl";

async function open(page: Page, key: string): Promise<GraphPayload> {
  // Layout and expansion are per-user state on disk; answered here.
  await page.route(/\/api\/views\/[^/]+\/(expansion|layout|line-style)$/, (route) =>
    route.request().method() === "GET"
      ? route.fallback()
      : route.fulfill({ status: 200, contentType: "application/json", body: "{}" }),
  );
  await page.setViewportSize({ width: 1600, height: 1000 });
  await page.goto("/");
  const rail = page.locator(".rail--left");
  if (await rail.isVisible()) await rail.click();
  await page.getByRole("searchbox", { name: "Search files" }).fill(SAMPLE);
  await openFile(page, SAMPLE);
  const views = (await (await page.request.get("/api/views")).json()) as {
    key: string;
    title: string;
    type: string;
  }[];
  const view = views.find((v) => v.key === key)!;
  await page.getByRole("button", { name: `${view.title} ${view.type}`, exact: true }).first().click();
  await expect(page.locator(".diagram-title")).toHaveText(view.title);
  await settled(page);
  return (await (await page.request.get(`/api/views/${key}/graph`)).json()) as GraphPayload;
}

test.afterEach(async ({ page }) => {
  await page.unrouteAll({ behavior: "ignoreErrors" });
});

/** A node's box in diagram units, whatever the zoom. */
async function sizeOf(page: Page, id: string) {
  return page.evaluate((nodeId) => {
    const viewport = document.querySelector(".react-flow__viewport") as HTMLElement;
    const zoom = new DOMMatrix(getComputedStyle(viewport).transform).a;
    const node = document.querySelector(`.react-flow__node[data-id="${nodeId}"]`)!;
    const box = node.getBoundingClientRect();
    return { width: box.width / zoom, height: box.height / zoom };
  }, id);
}

const node = (page: Page, id: string) => page.locator(`.react-flow__node[data-id="${id}"]`);

test("a fractional outline is drawn at its width, not cut to a whole pixel", async ({ page }) => {
  const payload = await open(page, "Context");
  const shape = node(page, "core").locator(".node__shape > rect");
  await expect(shape).toHaveAttribute("stroke-width", "1.5");
  await expect(shape).toHaveAttribute("stroke", "#2443aa");
  // The box is still the size `c4 render` gives it. macOS only: elsewhere
  // the browser's font breaks lines in other places than the metrics.
  if (process.platform === "darwin") {
    for (const element of payload.nodes.filter((n) => n.data.kind !== "boundary")) {
      const measured = await sizeOf(page, element.id);
      expect(Math.abs(measured.height - nodeDrawnBox(element.data).height), element.data.label).toBeLessThan(0.1);
    }
  }
});

test("a line has its fractional width", async ({ page }) => {
  await open(page, "Context");
  const widths = await page
    .locator(".react-flow__edge-path")
    .evaluateAll((paths) => paths.map((p) => (p as SVGPathElement).style.strokeWidth));
  expect(widths.sort()).toEqual(["1.5", "3", "3", "3"]);
});

test("a boundary has its tint, its outline and its label at the top", async ({ page }) => {
  await open(page, "Containers");
  const hub = node(page, "hub");
  const box = hub.locator(".boundary__shape > rect");
  await expect(box).toHaveAttribute("fill", "#93abee");
  await expect(box).toHaveAttribute("fill-opacity", "0.16");
  await expect(box).toHaveAttribute("stroke-width", "4");
  await expect(hub.locator(".boundary__shape text")).toHaveText([
    "Payments hub",
    "[Software System] Accepts, checks and routes every payment.",
  ]);
  // Nothing inside covers the label.
  const bottom = await hub
    .locator(".boundary__shape text")
    .last()
    .evaluate((el) => el.getBoundingClientRect().bottom);
  const tops = await page
    .locator('.react-flow__node:not([data-id="hub"]):not(.react-flow__node-chrome)')
    .evaluateAll((els) => els.map((el) => el.getBoundingClientRect().top));
  const left = (await hub.boundingBox())!;
  expect(Math.min(...tops.filter((t) => t > left.y))).toBeGreaterThan(bottom);
});
