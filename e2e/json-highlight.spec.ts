import { expect, test, type Locator, type Page } from "@playwright/test";

import { CALM_URL } from "../playwright.config";

/**
 * JSON highlighting in the editor (PP-296), on a FINOS CALM architecture.
 *
 * Until this, every `.json` was plain text. Each token class is asserted on
 * a concrete token from the sample, because a tokenizer that loses its
 * place (a key read as a value after a nested array, say) still paints
 * *something*: only the class on a known token tells the two apart.
 *
 * Like `highlight.spec.ts`, this drives the real CodeMirror instance: there
 * is no JS unit runner in this repo.
 */
async function openSource(page: Page): Promise<Locator> {
  await page.route(/\/api\/views\/[^/]+\/(expansion|layout|line-style)$/, (route) =>
    route.request().method() === "GET"
      ? route.fallback()
      : route.fulfill({ status: 200, contentType: "application/json", body: "{}" }),
  );
  await page.goto(CALM_URL);
  const rail = page.locator(".rail--left");
  if (await rail.isVisible()) await rail.click();
  await page.getByRole("searchbox", { name: "Search files" }).fill("calm-3.json");
  await page.getByRole("button", { name: /calm-3\.json/ }).click();
  await page.locator(".topbar__source").click();
  const content = page.locator(".editor__surface .cm-content");
  await expect(content).toContainText('"unique-id"', { timeout: 20_000 });
  return content;
}

/** The text of every token painted with `cls`, on the lines rendered. */
async function painted(content: Locator, cls: string): Promise<string[]> {
  return content.locator(`.${cls}`).allTextContents();
}

/** Scroll the editor until `text` is rendered (CodeMirror renders the viewport). */
async function scrollTo(page: Page, text: string): Promise<void> {
  const scroller = page.locator(".editor__surface .cm-scroller");
  for (let i = 0; i < 40; i++) {
    if ((await page.locator(".editor__surface .cm-line", { hasText: text }).count()) > 0) {
      return;
    }
    await scroller.evaluate((el) => el.scrollBy(0, 400));
    await page.waitForTimeout(50);
  }
  throw new Error(`never rendered: ${text}`);
}

test("a CALM node's keys, id, type and text are each painted", async ({ page }) => {
  const content = await openSource(page);

  expect(await painted(content, "dsl-keyword")).toEqual(
    expect.arrayContaining(['"$schema"', '"nodes"', '"unique-id"', '"node-type"']),
  );
  // An ordinary key is a property, not a CALM keyword.
  const properties = await painted(content, "dsl-property");
  expect(properties).toEqual(expect.arrayContaining(['"name"', '"description"']));
  expect(properties).not.toContain('"unique-id"');

  expect(await painted(content, "dsl-def")).toEqual(
    expect.arrayContaining(['"calm-user"', '"calm-cli"']),
  );
  expect(await painted(content, "dsl-type")).toEqual(
    expect.arrayContaining(['"actor"', '"service"']),
  );
  const strings = await painted(content, "dsl-string");
  expect(strings).toContain('"CALM User"');
  // The schema URL is a string, not an id: its key is not an id key.
  expect(strings).toContain('"https://calm.finos.org/release/1.2/meta/calm.json"');
});

test("numbers, and ids that refer back to a node, keep their place past nesting", async ({
  page,
}) => {
  await openSource(page);

  await scrollTo(page, '"port"');
  const port = page.locator(".editor__surface .cm-line", { hasText: '"port"' }).first();
  // Highlighting catches up with a scroll a moment later; these retry.
  await expect(port.locator(".dsl-number")).toHaveText("27017");
  await expect(port.locator(".dsl-property")).toHaveText('"port"');

  // `relationship-type.connects.source.node`: four objects deep, after the
  // nodes array has closed. A tokenizer that lost count would paint this
  // as a key or a plain string.
  await scrollTo(page, '"node": "calm-hub"');
  const line = page
    .locator(".editor__surface .cm-line", { hasText: '"node": "calm-hub"' })
    .first();
  await expect(line.locator(".dsl-property")).toHaveText('"node"');
  await expect(line.locator(".dsl-def")).toHaveText('"calm-hub"');
  const connects = page
    .locator(".editor__surface .cm-line", { hasText: '"connects"' })
    .first();
  await expect(connects.locator(".dsl-keyword")).toHaveText('"connects"');
});
