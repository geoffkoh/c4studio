import { expect, test } from "@playwright/test";

import { openFile } from "./helpers";

// A forwarded request still in flight when a test ends would otherwise fail
// the next one.
test.afterEach(({ page }) => page.unrouteAll({ behavior: "ignoreErrors" }));

/**
 * A file with Windows line ends is not changed by being looked at (PP-350).
 * It used to show as unsaved the moment a reload replaced its text, and a
 * save then rewrote every line.
 */
test("a Windows file opens clean, and an edit keeps its line ends", async ({ page }) => {
  const saves: string[] = [];
  const crlf = (text: string) => text.replace(/\r?\n/g, "\r\n");
  let extra = "";
  await page.route("**/api/source", async (route) => {
    if (route.request().method() === "PUT") {
      saves.push(route.request().postDataJSON().content);
      return route.fulfill({ status: 409, json: { detail: { message: "changed" } } });
    }
    const response = await route.fetch();
    const data = await response.json();
    for (const file of data.files ?? []) file.content = crlf(file.content) + extra;
    return route.fulfill({ response, json: data });
  });
  await page.route("**/api/status", async (route) => {
    const response = await route.fetch();
    const data = await response.json();
    if (extra) data.generation += 1;
    return route.fulfill({ response, json: data });
  });
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/");
  const rail = page.locator(".rail--left");
  if (await rail.isVisible()) await rail.click();
  await page.getByRole("searchbox", { name: "Search files" }).fill("rendering-checks/line-styles/workspace.dsl");
  await openFile(page, "rendering-checks/line-styles/workspace.dsl");
  await expect(page.locator(".react-flow__node").first()).toBeVisible({ timeout: 20_000 });
  await page.locator(".rail--right").click();
  const content = page.locator(".editor__surface .cm-content");
  await expect(content).toBeVisible();
  await expect(page.locator(".editor__badge", { hasText: "Unsaved" })).toHaveCount(0);

  // The same file with a line more: what a live reload brings.
  const reloaded = page.waitForResponse((r) => r.url().endsWith("/api/source"));
  extra = "// more\r\n";
  await reloaded;
  await content.click();
  await page.keyboard.press("ControlOrMeta+End");
  await expect(content).toContainText("// more");
  await expect(page.locator(".editor__badge", { hasText: "Unsaved" })).toHaveCount(0);

  await content.click();
  await page.keyboard.press("ControlOrMeta+Home");
  await page.keyboard.type("// a\n");
  await expect(page.locator(".editor__badge", { hasText: "Unsaved" })).toBeVisible();
  await page.keyboard.press("ControlOrMeta+s");
  await expect.poll(() => saves.length).toBe(1);
  expect(saves[0].startsWith("// a\r\n")).toBe(true);
  expect(saves[0].replace(/\r\n/g, "")).not.toContain("\n");
});
