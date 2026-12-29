import { expect, test, type Page } from "@playwright/test";

import { fitView, openFile } from "./helpers";

/**
 * How the diagram and the source editor share the page (PP-394): side by
 * side, one above the other, or as tabs. What matters is that changing it
 * loses nothing, so the canvas is tagged and its viewport compared.
 */
async function open(page: Page, { width = 1440, height = 900 } = {}) {
  await page.route(/\/api\/views\/[^/]+\/(expansion|layout|line-style)$/, (route) =>
    route.request().method() === "GET"
      ? route.fallback()
      : route.fulfill({ status: 200, contentType: "application/json", body: "{}" }),
  );
  await page.setViewportSize({ width, height });
  await page.goto("/");
  const rail = page.locator(".rail--left");
  if (await rail.isVisible()) await rail.click();
  await page.getByRole("searchbox", { name: "Search files" }).fill("saas-monitoring/workspace.dsl");
  await openFile(page, "workspace.dsl");
  await expect(page.locator(".topbar__file")).toContainText("saas-monitoring");
  await page.getByRole("button", { name: /Containers container$/ }).click();
  await expect(page.locator(".react-flow__node-element").first()).toBeVisible({ timeout: 20_000 });
  await fitView(page);
}

test.afterEach(({ page }) => page.unrouteAll({ behavior: "ignoreErrors" }));

const editor = (page: Page) => page.locator(".editor__surface .cm-editor");
const diagram = (page: Page) => page.locator(".split__pane").first();
const source = (page: Page) => page.locator(".topbar__source");
const layout = (page: Page, name: string) =>
  page.getByRole("group", { name: "Layout" }).getByRole("button", { name });
const tab = (page: Page, name: string) => page.locator(".split__tab", { hasText: name });
const viewport = (page: Page) =>
  page.locator(".react-flow__viewport").evaluate((el) => (el as HTMLElement).style.transform);

test("stacked puts the source under the diagram, with a divider of its own", async ({ page }) => {
  await open(page);
  await expect(page.getByRole("group", { name: "Layout" })).toHaveCount(0);
  await source(page).click();
  await layout(page, "Diagram above source").click();

  const boxes = async () => ({
    top: (await diagram(page).boundingBox())!,
    under: (await editor(page).boundingBox())!,
  });
  const { top, under } = await boxes();
  expect(under.y).toBeGreaterThanOrEqual(top.y + top.height);
  expect(under.width).toBeGreaterThan(top.width - 60);

  // Drag the divider up; the side-by-side one is not moved by it.
  const divider = page.getByRole("separator");
  await expect(divider).toHaveAttribute("aria-orientation", "horizontal");
  const bar = (await divider.boundingBox())!;
  await page.mouse.move(bar.x + 200, bar.y + 3);
  await page.mouse.down();
  await page.mouse.move(bar.x + 200, bar.y - 120, { steps: 5 });
  await page.mouse.up();
  expect((await boxes()).top.height).toBeCloseTo(top.height - 123, -1);
  await divider.focus();
  const share = Number(await divider.getAttribute("aria-valuenow"));
  await page.keyboard.press("ArrowDown");
  await expect(divider).toHaveAttribute("aria-valuenow", String(share + 2));
  await layout(page, "Side by side").click();
  await expect(divider).toHaveAttribute("aria-valuenow", "60");

  // Closed, it is a rail along the bottom.
  await layout(page, "Diagram above source").click();
  await page.getByRole("button", { name: "Hide the Source" }).click();
  await expect(editor(page)).toHaveCount(0);
  const rail = (await page.locator(".rail--bottom").boundingBox())!;
  expect(rail.width).toBeGreaterThan(rail.height * 10);
  await page.locator(".rail--bottom").click();
  await expect(editor(page)).toBeVisible();
});

test("tabs show one at a time, at full size", async ({ page }) => {
  await open(page);
  await source(page).click();
  await layout(page, "Tabs, one at a time").click();
  await expect(tab(page, "Source")).toHaveAttribute("aria-pressed", "true");
  const main = (await page.locator(".main").boundingBox())!;
  expect((await editor(page).boundingBox())!.width).toBeGreaterThan(main.width - 60);
  // The diagram is behind it, and cannot be clicked or tabbed into.
  await expect(diagram(page)).toHaveAttribute("inert", "");
  await expect(diagram(page)).toHaveCSS("opacity", "0");

  await page.locator(".cm-content").click();
  await page.keyboard.type("PP-394 was here");
  await expect(tab(page, "Source").getByLabel("Unsaved changes")).toBeVisible();
  await tab(page, "Diagram").click();
  await expect(editor(page)).toBeHidden();
  await expect(diagram(page)).not.toHaveAttribute("inert");
  await expect(diagram(page)).toHaveCSS("opacity", "1");
  // The way back to another layout does not hide with the source.
  await expect(layout(page, "Side by side")).toBeVisible();

  // `e` switches, and the text and its undo history are still there.
  await page.keyboard.press("e");
  await expect(page.locator(".cm-content")).toContainText("PP-394 was here");
  await page.locator(".cm-content").click();
  await page.keyboard.press("ControlOrMeta+z");
  await expect(page.locator(".cm-content")).not.toContainText("PP-394 was here");

  // A view picked in the sidebar is a view to look at.
  await page.getByRole("button", { name: /System Context systemContext$/ }).click();
  await expect(tab(page, "Diagram")).toHaveAttribute("aria-pressed", "true");
  await expect(diagram(page)).toHaveCSS("opacity", "1");
});

test("changing the layout keeps the canvas, its zoom and the selection", async ({ page }) => {
  await open(page);
  await page.locator(".react-flow").evaluate((el) => el.setAttribute("data-mark", "kept"));
  await page.locator(".react-flow__node-element").first().click();
  await page.getByRole("button", { name: "zoom in" }).click();
  await page.waitForTimeout(500);
  const before = await viewport(page);
  await source(page).click();
  for (const name of ["Diagram above source", "Tabs, one at a time", "Side by side"]) {
    await layout(page, name).click();
    await expect(page.locator('.react-flow[data-mark="kept"]')).toHaveCount(1);
  }
  await source(page).click();
  await page.waitForTimeout(500);
  await expect(page.locator(".react-flow__node-element.selected")).toHaveCount(1);
  const zoom = (transform: string) => transform.match(/scale\(([^)]+)\)/)?.[1];
  expect(zoom(await viewport(page))).toBe(zoom(before));
});

test("the diagram's keys do nothing while it is behind the source", async ({ page }) => {
  await open(page);
  await page.locator(".react-flow__node-element").first().click();
  await source(page).click();
  await layout(page, "Tabs, one at a time").click();
  const node = page.locator(".react-flow__node-element.selected");
  const at = await node.evaluate((el) => (el as HTMLElement).style.transform);
  await page.keyboard.press("ArrowRight");
  expect(await node.evaluate((el) => (el as HTMLElement).style.transform)).toBe(at);
});

test("the choice is remembered, and gives way to tabs only while there is no room", async ({
  page,
}) => {
  await open(page);
  await source(page).click();
  await layout(page, "Diagram above source").click();
  await page.reload();
  await expect(page.getByRole("separator")).toHaveAttribute("aria-orientation", "horizontal", {
    timeout: 20_000,
  });

  await page.setViewportSize({ width: 1440, height: 380 });
  await expect(page.getByRole("separator")).toHaveCount(0);
  await expect(tab(page, "Source")).toBeVisible();
  await expect(layout(page, "Diagram above source")).toHaveAttribute("aria-pressed", "true");
  await page.setViewportSize({ width: 1440, height: 900 });
  await expect(page.getByRole("separator")).toBeVisible();
});
