import { expect, test, type Page } from "@playwright/test";

import { CALM_URL } from "../playwright.config";

/**
 * A FINOS CALM architecture in the Studio (PP-290): drawn, arrangeable,
 * and read-only. The model's editors are switched off for that file only
 * (the server refuses the writes too; see `test_calm_readonly.py`), while
 * the layout still saves, because arranging a diagram is not editing it.
 *
 * A second server serves `samples/calm/`. Layout writes are answered here,
 * so no test writes to disk.
 */
type Saved = { positions: Record<string, number[]> };

async function open(page: Page): Promise<Saved[]> {
  const saves: Saved[] = [];
  await page.route(/\/api\/views\/[^/]+\/(expansion|layout|line-style)$/, async (route) => {
    if (route.request().method() === "GET") return route.fallback();
    if (route.request().url().endsWith("/layout")) {
      saves.push(route.request().postDataJSON() as Saved);
    }
    return route.fulfill({ status: 200, contentType: "application/json", body: "{}" });
  });
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto(CALM_URL);
  const rail = page.locator(".rail--left");
  if (await rail.isVisible()) await rail.click();
  await page.getByRole("searchbox", { name: "Search files" }).fill("calm-3.json");
  const file = page.getByRole("button", { name: /calm-3\.json/ });
  await expect(file.locator(".tree__tag")).toHaveText("CALM");
  await file.click();
  await page.getByRole("button", { name: /calm-3 - Containers/ }).click();
  await expect(page.locator(".react-flow__node-element").first()).toBeVisible({
    timeout: 20_000,
  });
  await page.waitForTimeout(800);
  return saves;
}

test("a CALM architecture is badged and its source cannot be edited", async ({ page }) => {
  await open(page);
  await expect(page.locator(".topbar__mode")).toHaveText("CALM · read-only");

  await page.locator(".topbar__source").click();
  const content = page.locator(".editor__surface .cm-content");
  await expect(content).toContainText('"unique-id"');
  await expect(content).toHaveAttribute("aria-readonly", "true");
  const before = await content.textContent();
  await content.click();
  await page.keyboard.type("typed");
  await expect(content).toHaveText(before!);
  await expect(page.locator(".topbar__source").getByLabel("Unsaved changes")).toHaveCount(0);
});

test("the details card offers no style editing", async ({ page }) => {
  await open(page);
  await page.getByRole("button", { name: "Details" }).click();
  await page.locator(".react-flow__node-element").first().locator(".node__label").click();
  await expect(page.locator(".diagram-details")).toBeVisible();
  await expect(page.getByRole("button", { name: "Edit style" })).toHaveCount(0);
});

test("the diagram can still be arranged, and the arrangement is saved", async ({ page }) => {
  const saves = await open(page);
  const node = page.locator(".react-flow__node-element").first();
  const id = (await node.getAttribute("data-id"))!;
  const box = (await node.boundingBox())!;
  const x = box.x + box.width / 2;
  const y = box.y + 10;
  await page.mouse.move(x, y);
  await page.mouse.down();
  await page.mouse.move(x + 40, y + 30, { steps: 5 });
  await page.mouse.move(x + 80, y + 60, { steps: 5 });
  await page.mouse.up();
  await expect.poll(() => saves.at(-1)?.positions?.[id]).toBeDefined();
});
