import { expect, test, type Page } from "@playwright/test";

import { openFile, settled } from "./helpers";

// A forwarded request still in flight when a test ends would otherwise fail
// the next one.
test.afterEach(({ page }) => page.unrouteAll({ behavior: "ignoreErrors" }));

/**
 * The Reset layout menu re-runs auto-layout with either engine (PP-277).
 * ELK is the default (PP-305) but not in the SPA bundle: a view fetches
 * the one copy the package ships from `/api/vendor/elk.bundled.js`, and a
 * failure to load it would quietly fall back to dagre — which is what
 * this guards.
 */
test("a view is laid out with ELK, Reset layout tries dagre, and back", async ({ page }) => {
  // Nothing reaches a sample's sidecar: saves and resets are answered here.
  await page.route("**/api/views/*/layout", (route) =>
    route.fulfill({ json: { ok: true } }),
  );
  const fallbacks: string[] = [];
  page.on("console", (message) => {
    if (message.text().includes("using dagre")) fallbacks.push(message.text());
  });

  const elkLoaded = page.waitForResponse(
    (response) => response.url().endsWith("/api/vendor/elk.bundled.js") && response.ok(),
  );
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/");
  const rail = page.locator(".rail--left");
  if (await rail.isVisible()) await rail.click();
  await page.getByRole("searchbox", { name: "Search files" }).fill("features/network-security/workspace.dsl");
  await openFile(page, "features/network-security/workspace.dsl");
  await page.getByRole("button", { name: /every firewall rule and proxy route/ }).first().click();
  await elkLoaded;
  await expect(page.locator(".react-flow__node-element").first()).toBeVisible();

  const elk = await positions(page);

  await page.getByRole("button", { name: "Reset layout" }).click();
  await page.getByRole("button", { name: "With dagre" }).click();
  await expect.poll(() => positions(page)).not.toEqual(elk);

  // The view's own engine is marked, and brings its layout back.
  await page.getByRole("button", { name: "Reset layout" }).click();
  await page.getByRole("button", { name: "With ELK (this view's)" }).click();
  await expect.poll(() => positions(page)).toEqual(elk);

  expect(fallbacks).toEqual([]);
});

/** Each element's box on screen, keyed by its node id. */
async function positions(page: Page): Promise<Record<string, string>> {
  return page.locator(".react-flow__node-element").evaluateAll((nodes) =>
    Object.fromEntries(
      nodes.map((node) => [
        node.getAttribute("data-id") ?? "",
        (node as HTMLElement).style.transform,
      ]),
    ),
  );
}

type LayoutBody = { routing?: Record<string, string> };

/**
 * ELK's lines come with its boxes (PP-278): the reset saves them as
 * `elk` routes, moving a box drops the routes of the lines that touch it,
 * and choosing a line style drops the rest — after the style is saved, so
 * the two whole-sidecar writes cannot cross.
 */
test("ELK's routes are saved, dropped when a box moves, then by a line style", async ({
  page,
}) => {
  const writes: { kind: "layout" | "line-style"; body: LayoutBody }[] = [];
  await page.route(/\/api\/views\/[^/]+\/(layout|line-style)$/, async (route) => {
    const request = route.request();
    if (request.method() === "GET") return route.fallback();
    const kind = request.url().endsWith("/line-style") ? "line-style" : "layout";
    if (request.method() !== "DELETE") {
      writes.push({ kind, body: (request.postDataJSON() ?? {}) as LayoutBody });
    }
    return route.fulfill({ json: { ok: true } });
  });
  // The view's own engine is dagre here, so ELK is a trial: only a trial
  // layout is saved at once (the view's own engine is re-run on every load).
  await page.route(/\/api\/views\/ProductionNetwork\/graph/, async (route) => {
    const payload = await (await route.fetch()).json();
    payload.layoutEngine = "dagre";
    await route.fulfill({ json: payload });
  });
  // Curved lines by default, so an ELK route is easy to tell apart.
  await page.addInitScript(() => window.localStorage.setItem("c4studio.edgeStyle", "bezier"));
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/");
  const rail = page.locator(".rail--left");
  if (await rail.isVisible()) await rail.click();
  await page.getByRole("searchbox", { name: "Search files" }).fill("features/network-security/workspace.dsl");
  await openFile(page, "features/network-security/workspace.dsl");
  await page.getByRole("button", { name: /every firewall rule and proxy route/ }).first().click();
  await expect(page.locator(".react-flow__node-element").first()).toBeVisible();

  await page.getByRole("button", { name: "Reset layout" }).click();
  await page.getByRole("button", { name: "With ELK", exact: true }).click();

  // Saved at once, with ELK's routes.
  await expect.poll(() => writes.filter((w) => w.kind === "layout").length).toBe(1);
  const routed = Object.entries(writes[0].body.routing ?? {})
    .filter(([, mode]) => mode === "elk")
    .map(([id]) => id);
  expect(routed.length).toBeGreaterThan(3);
  for (const id of routed) {
    await expect.poll(() => pathOf(page, id)).not.toMatch(/C/);
  }

  // Move one end of the first routed line: that line, and every other one
  // at that box, goes back to the curve; the rest keep their routes.
  const graph = (await (
    await page.request.get("/api/views/ProductionNetwork/graph")
  ).json()) as { edges: { id: string; source: string; target: string }[] };
  const ends = new Map(graph.edges.map((e) => [e.id, e]));
  const moved = ends.get(routed[0])!.source;
  const touching = routed.filter(
    (id) => ends.get(id)!.source === moved || ends.get(id)!.target === moved,
  );
  const untouched = routed.filter((id) => !touching.includes(id));
  expect(untouched.length).toBeGreaterThan(0);

  await settled(page);
  const box = (await page.locator(`.react-flow__node[data-id="${moved}"]`).boundingBox())!;
  await page.mouse.move(box.x + box.width / 2, box.y + 12);
  await page.mouse.down();
  await page.mouse.move(box.x + box.width / 2 + 40, box.y + 30, { steps: 8 });
  await page.mouse.up();

  await expect.poll(() => writes.filter((w) => w.kind === "layout").length).toBe(2);
  const afterMove = writes.filter((w) => w.kind === "layout")[1].body.routing ?? {};
  for (const id of touching) expect(afterMove[id]).toBeUndefined();
  for (const id of untouched) expect(afterMove[id]).toBe("elk");
  for (const id of touching) {
    await expect.poll(() => pathOf(page, id)).toMatch(/C/);
  }

  // A line style chosen over ELK's lines: the style is saved, then the
  // layout without a single ELK route.
  await page.getByRole("button", { name: "Straight", exact: true }).click();
  await expect.poll(() => writes.length).toBe(4);
  expect(writes.slice(2).map((w) => w.kind)).toEqual(["line-style", "layout"]);
  expect(Object.values(writes[3].body.routing ?? {})).not.toContain("elk");
});

/** An edge's drawn path. */
async function pathOf(page: Page, edgeId: string): Promise<string> {
  return (await page.locator(`[id="${edgeId}"]`).getAttribute("d")) ?? "";
}
