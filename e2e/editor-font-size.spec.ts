import { expect, test, type Page } from "@playwright/test";

import { openFile } from "./helpers";

/**
 * The source editor's text size (PP-300): buttons in its toolbar, the
 * ⌘/Ctrl +, − and 0 keys inside it, remembered across a reload.
 *
 * The size is read from the rendered text, not from the stored value, and
 * a line's height is checked too: CodeMirror caches line heights, so a size
 * that changed without a re-measure would leave clicks landing on the
 * wrong line.
 */
async function openSource(page: Page) {
  await page.goto("/");
  const rail = page.locator(".rail--left");
  if (await rail.isVisible()) await rail.click();
  await page.getByRole("searchbox", { name: "Search files" }).fill("complete/c4studio/workspace.dsl");
  await openFile(page, "workspace.dsl");
  // The Studio remembers that the editor was open, so after a reload the
  // Source button would close it.
  if (!(await page.locator(".editor__surface .cm-editor").isVisible())) {
    await page.locator(".topbar__source").click();
  }
  await expect(
    page.locator(".editor__surface .cm-line", { hasText: 'workspace "c4studio"' }),
  ).toBeVisible({ timeout: 15_000 });
}

const fontSize = (page: Page, selector: string) =>
  page.locator(selector).first().evaluate((el) => getComputedStyle(el).fontSize);

const lineHeight = async (page: Page) =>
  (await page.locator(".editor__surface .cm-line").nth(2).boundingBox())!.height;

test("the buttons change the text size, gutters too, and it is remembered", async ({
  page,
}) => {
  await openSource(page);
  expect(await fontSize(page, ".editor__surface .cm-content")).toBe("12.5px");
  const before = await lineHeight(page);

  const larger = page.getByRole("button", { name: "Larger text" });
  await larger.click();
  await larger.click();
  await expect.poll(() => fontSize(page, ".editor__surface .cm-content")).toBe("14px");
  expect(await fontSize(page, ".editor__surface .cm-gutters")).toBe("14px");
  await expect.poll(() => lineHeight(page)).toBeGreaterThan(before);

  await page.reload();
  await openSource(page);
  expect(await fontSize(page, ".editor__surface .cm-content")).toBe("14px");

  await page.getByRole("button", { name: "Smaller text" }).click();
  await expect.poll(() => fontSize(page, ".editor__surface .cm-content")).toBe("13px");
});

test("the keys work inside the editor, and the size stops at the ends", async ({ page }) => {
  await openSource(page);
  await page.locator(".editor__surface .cm-line", { hasText: "model {" }).click();

  await page.keyboard.press("ControlOrMeta+Equal");
  await expect.poll(() => fontSize(page, ".editor__surface .cm-content")).toBe("13px");
  await page.keyboard.press("ControlOrMeta+Minus");
  await page.keyboard.press("ControlOrMeta+Minus");
  await expect.poll(() => fontSize(page, ".editor__surface .cm-content")).toBe("12px");
  await page.keyboard.press("ControlOrMeta+Digit0");
  await expect.poll(() => fontSize(page, ".editor__surface .cm-content")).toBe("12.5px");
  // The keys were the editor's: the page itself was not zoomed.
  expect(await page.evaluate(() => window.visualViewport?.scale ?? 1)).toBe(1);

  const larger = page.getByRole("button", { name: "Larger text" });
  for (let i = 0; i < 12; i++) {
    if (await larger.isDisabled()) break;
    await larger.click();
  }
  await expect(larger).toBeDisabled();
  expect(await fontSize(page, ".editor__surface .cm-content")).toBe("24px");
  await expect(page.getByRole("button", { name: "Smaller text" })).toBeEnabled();
});
