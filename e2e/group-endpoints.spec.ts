import { expect, test, type Page } from "@playwright/test";

import { openFile } from "./helpers";

// A forwarded request still in flight when a test ends would otherwise fail
// the next one.
test.afterEach(({ page }) => page.unrouteAll({ behavior: "ignoreErrors" }));

/**
 * A relationship can end at a group (PP-289): a FINOS CALM ecosystem
 * becomes a group, and CALM lets a relationship end at an ecosystem.
 *
 * React Flow draws an edge only between handles, and a boundary had
 * none, so such an edge was silently not drawn. The Studio serves
 * `samples/structurizr/`, which cannot express a group end in DSL, so the
 * graph response gets one added: from the shipper to the Operations
 * group's boundary.
 */
const GROUP = "__group____Operations";
const EDGE = "e2e-group-end";

async function open(page: Page): Promise<void> {
  await page.route(/\/api\/views\/[^/]+\/(expansion|layout|line-style)$/, async (route) => {
    if (route.request().method() === "GET") return route.fallback();
    return route.fulfill({ status: 200, contentType: "application/json", body: "{}" });
  });
  await page.route(/\/api\/views\/PlatformContainers\/graph/, async (route) => {
    const payload = await (await route.fetch()).json();
    const ids = new Set(payload.nodes.map((n: { id: string }) => n.id));
    expect(ids.has(GROUP)).toBe(true);
    payload.edges.push({
      id: EDGE,
      source: "shipper",
      target: GROUP,
      data: { label: "Reports to", technology: "" },
    });
    await route.fulfill({ json: payload });
  });
  await page.goto("/");
  const rail = page.locator(".rail--left");
  if (await rail.isVisible()) await rail.click();
  await page.getByRole("searchbox", { name: "Search files" }).fill("features/full-dsl-tour/workspace.dsl");
  await openFile(page, "features/full-dsl-tour/workspace.dsl");
  await page.getByRole("button", { name: /Delivery Platform – Containers/ }).click();
  await expect(
    page.locator(".react-flow__node", { hasText: /^Delivery Platform – Containers$/ }),
  ).toBeVisible({ timeout: 20_000 });
}

test("an edge to a group is drawn to the group's boundary", async ({ page }) => {
  await open(page);
  const edge = page.locator(`[data-testid="rf__edge-${EDGE}"]`);
  await expect(edge).toHaveCount(1);

  // The line stops on the boundary, not inside it: its far end lies on
  // the group box's border, within a few pixels.
  const group = await page.locator(`[data-id="${GROUP}"]`).boundingBox();
  const end = await edge.locator("path").first().evaluate((path) => {
    const svgPath = path as SVGPathElement;
    const point = svgPath.getPointAtLength(svgPath.getTotalLength());
    const matrix = svgPath.getScreenCTM();
    if (!matrix) return null;
    const screen = new DOMPoint(point.x, point.y).matrixTransform(matrix);
    return { x: screen.x, y: screen.y };
  });
  expect(group).not.toBeNull();
  expect(end).not.toBeNull();
  if (!group || !end) return;
  const slack = 6;
  const insideX = end.x >= group.x - slack && end.x <= group.x + group.width + slack;
  const insideY = end.y >= group.y - slack && end.y <= group.y + group.height + slack;
  const onBorder =
    Math.abs(end.x - group.x) <= slack ||
    Math.abs(end.x - (group.x + group.width)) <= slack ||
    Math.abs(end.y - group.y) <= slack ||
    Math.abs(end.y - (group.y + group.height)) <= slack;
  expect(insideX && insideY && onBorder).toBe(true);
});
