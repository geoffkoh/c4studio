import { expect, test, type Locator, type Page } from "@playwright/test";

import { CALM_URL } from "../playwright.config";

/**
 * Code folding in the source editor (PP-299), for the DSL and for JSON.
 *
 * Fold points come from brackets (`folding.ts`), so what is asserted is
 * that a block folds to its own closing bracket: the lines inside it
 * leave the page and the line after it moves up beside the header.
 *
 * Gutter markers are clicked by position, because CodeMirror's gutter is
 * not nested inside the lines it marks: the marker for a line is the
 * fold-gutter element level with it.
 */
async function openEditor(page: Page, base: string, file: string, marker: string) {
  await page.route(/\/api\/views\/[^/]+\/(expansion|layout|line-style)$/, (route) =>
    route.request().method() === "GET"
      ? route.fallback()
      : route.fulfill({ status: 200, contentType: "application/json", body: "{}" }),
  );
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto(base);
  const rail = page.locator(".rail--left");
  if (await rail.isVisible()) await rail.click();
  await page.getByRole("searchbox", { name: "Search files" }).fill(file);
  const name = file.split("/").pop() as string;
  await page.getByRole("button", { name: new RegExp(name.replace(".", "\\.")) }).first().click();
  await page.locator(".topbar__source").click();
  await expect(page.locator(".editor__surface .cm-editor")).toBeVisible();
  await expect(
    page.locator(".editor__surface .cm-line", { hasText: marker }).first(),
  ).toBeVisible({ timeout: 20_000 });
}

/** Scroll the editor until `text` is rendered, then bring it to the middle. */
async function scrollTo(page: Page, text: string): Promise<void> {
  const scroller = page.locator(".editor__surface .cm-scroller");
  for (let i = 0; i < 40; i++) {
    const target = line(page, text);
    if ((await target.count()) > 0) {
      await target.scrollIntoViewIfNeeded();
      return;
    }
    await scroller.evaluate((el) => el.scrollBy(0, 400));
    await page.waitForTimeout(50);
  }
  throw new Error(`never rendered: ${text}`);
}

const line = (page: Page, text: string): Locator =>
  page.locator(".editor__surface .cm-line", { hasText: text }).first();

/** The fold-gutter marker level with `target`, or null when it has none. */
async function markerFor(page: Page, target: Locator): Promise<Locator | null> {
  const box = await target.boundingBox();
  if (!box) throw new Error("line not rendered");
  const mid = box.y + box.height / 2;
  const markers = page.locator(".editor__surface .cm-foldGutter .cm-gutterElement");
  for (let i = 0; i < (await markers.count()); i++) {
    const m = markers.nth(i);
    const b = await m.boundingBox();
    if (b && b.y <= mid && mid < b.y + b.height) {
      return (await m.textContent())?.trim() ? m : null;
    }
  }
  return null;
}

test("a DSL block folds to its closing brace, and unfolds", async ({ page }) => {
  await openEditor(page, "/", "complete/c4studio/workspace.dsl", 'workspace "c4studio"');
  const header = line(page, "model {");
  const inside = line(page, "!include model/people.dsl");
  await expect(inside).toBeVisible();

  const marker = await markerFor(page, header);
  expect(marker, "model { has a fold marker").not.toBeNull();
  await marker!.click();

  const placeholder = page.locator(".editor__surface .cm-foldPlaceholder");
  await expect(placeholder).toHaveCount(1);
  await expect(header).toContainText("model {");
  await expect(header).toContainText("}");
  await expect(
    page.locator(".editor__surface .cm-line", { hasText: "!include model/people.dsl" }),
  ).toHaveCount(0);
  // The block after it is still there, and still foldable.
  await expect(line(page, "views {")).toBeVisible();

  await placeholder.click();
  await expect(placeholder).toHaveCount(0);
  await expect(inside).toBeVisible();
});

test("a brace in a comment or string neither opens nor closes a fold", async ({ page }) => {
  await openEditor(page, "/", "complete/c4studio/workspace.dsl", 'workspace "c4studio"');
  // Typed, never saved: right under `model {`, before the includes, so a
  // `}` counted as structural would end the fold above them.
  await line(page, "model {").click();
  await page.keyboard.press("End");
  await page.keyboard.press("Enter");
  // insertText, so closeBrackets does not add the other half.
  await page.keyboard.insertText('# a stray } and { in a comment');
  await page.keyboard.press("Enter");
  await page.keyboard.insertText('!const BRACES "} {"');

  for (const text of ["a stray } and {", "!const BRACES"]) {
    expect(await markerFor(page, line(page, text)), text).toBeNull();
  }
  const marker = await markerFor(page, line(page, "model {"));
  expect(marker, "model { still has a fold marker").not.toBeNull();
  await marker!.click();
  for (const text of ["a stray }", "!const BRACES", "!include model/deployment.dsl"]) {
    await expect(page.locator(".editor__surface .cm-line", { hasText: text })).toHaveCount(0);
  }
  await expect(line(page, "views {")).toBeVisible();
});

test("JSON folds by object and array, and fold all works", async ({ page }) => {
  await openEditor(page, CALM_URL, "calm-3.json", '"unique-id"');
  const nodes = line(page, '"nodes": [');
  const first = line(page, '"unique-id": "calm-user"');
  await expect(first).toBeVisible();

  const marker = await markerFor(page, nodes);
  expect(marker, '"nodes": [ has a fold marker').not.toBeNull();
  await marker!.click();
  await expect(page.locator(".editor__surface .cm-foldPlaceholder")).toHaveCount(1);
  await expect(
    page.locator(".editor__surface .cm-line", { hasText: '"unique-id": "calm-user"' }),
  ).toHaveCount(0);
  // With the nodes folded, the relationships come into view near the top.
  await expect(line(page, '"relationships": [')).toBeVisible();

  // Fold all and unfold all are the same keys on every platform.
  // On the first line: a click on a placeholder would unfold it.
  await line(page, '"$schema"').click();
  await page.keyboard.press("Control+Alt+]");
  await expect(page.locator(".editor__surface .cm-foldPlaceholder")).toHaveCount(0);
  await expect(first).toBeVisible();
  await page.keyboard.press("Control+Alt+[");
  await expect(page.locator(".editor__surface .cm-foldPlaceholder").first()).toBeVisible();
  await expect(
    page.locator(".editor__surface .cm-line", { hasText: '"unique-id": "calm-user"' }),
  ).toHaveCount(0);
});
