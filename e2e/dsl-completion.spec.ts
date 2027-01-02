import { expect, test } from "@playwright/test";

import { openFile } from "./helpers";

test("completion leaves out what is being retired (PP-236)", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/");
  const rail = page.locator(".rail--left");
  if (await rail.isVisible()) await rail.click();
  await page.getByRole("searchbox", { name: "Search files" }).fill("start-here/internet-banking");
  await openFile(page, "start-here/internet-banking/workspace.dsl");
  const content = page.locator(".editor__surface .cm-content");
  if (!(await content.isVisible())) await page.locator(".topbar__source").click();
  await expect(content).toContainText("workspace");
  await content.click();
  await page.keyboard.press("ControlOrMeta+Home");

  // Typed and never saved. One letter, so the list is every word with it.
  const options = page.locator(".cm-tooltip-autocomplete li .cm-completionLabel");
  await page.keyboard.type("b");
  await expect(options.filter({ hasText: /^border$/ })).toBeVisible();
  await expect(options.filter({ hasText: /^branding$/ })).toHaveCount(0);
});
