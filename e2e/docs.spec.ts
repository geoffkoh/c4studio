import { expect, test } from "@playwright/test";

import { NOTATION_URL } from "../playwright.config";
import { openFile } from "./helpers";

// A forwarded request still in flight when a test ends would otherwise fail
// the next one.
test.afterEach(({ page }) => page.unrouteAll({ behavior: "ignoreErrors" }));

/**
 * The Docs page, the main consumer of `marked`.
 *
 * Added while bumping marked 15 → 18 (three majors), on discovering that
 * nothing covered it. The build passing says only that marked resolved;
 * it says nothing about whether markdown still reaches the page as
 * elements. `marked.parse` output was separately diffed across the version
 * change and was byte-identical over all 11 sample documents — this is the
 * other half, that the result is actually rendered.
 *
 * Deliberately not a screenshot: the assertion is "markdown became HTML",
 * which survives a wording change in the samples. A baseline would not.
 */
test("workspace documentation renders as HTML, not as escaped text", async ({
  page,
}) => {
  await page.goto("/");
  const rail = page.locator(".rail--left");
  if (await rail.isVisible()) await rail.click();
  await page
    .getByRole("searchbox", { name: "Search files" })
    .fill("complete/hedge-fund/workspace.dsl");
  await openFile(page, "workspace.dsl");

  // The tab carries a count — "Documentation (3)" — so match the prefix.
  await page.getByRole("button", { name: /^Documentation/ }).click();
  const pane = page.locator(".docs");
  await expect(pane).toBeVisible();

  // marked's whole job: real elements rather than text that looks like
  // markup. Both halves matter — a renderer that escaped its output would
  // still produce plenty of text.
  await expect(pane.locator("h1, h2, h3").first()).toBeVisible();
  await expect(pane.locator("p").first()).toBeVisible();

  const text = await pane.innerText();
  expect(text.length).toBeGreaterThan(200);
  expect(text).not.toContain("<h2");
  expect(text).not.toContain("&lt;");
});

/**
 * A cloned workspace's `!docs` ran as script here (PP-339): `marked` passes
 * raw HTML through, and this page can call the API that writes files.
 */
test("a hostile document is shown as text and runs nothing", async ({ page }) => {
  const hostile = [
    "# Hostile",
    "",
    '<img src="x" onerror="window.pwned = true">',
    "",
    "[link](javascript:window.pwned=true) and [tab](<java\tscript:window.pwned=true>)",
    "",
    "<!-- a note to the editor -->",
    "",
    "[safe](https://example.com/) and **bold**",
  ].join("\n");
  await page.route("**/api/workspace", async (route) => {
    const response = await route.fetch();
    if (!response.ok()) return route.fulfill({ response });
    const body = await response.json();
    body.documentation.sections = [{ title: "Hostile", content: hostile, order: 1 }];
    return route.fulfill({ response, json: body });
  });
  await page.goto("/");
  const rail = page.locator(".rail--left");
  if (await rail.isVisible()) await rail.click();
  await page
    .getByRole("searchbox", { name: "Search files" })
    .fill("complete/hedge-fund/workspace.dsl");
  await openFile(page, "workspace.dsl");
  await page.getByRole("button", { name: /^Documentation/ }).click();

  const pane = page.locator(".docs__markdown");
  await expect(pane.locator("strong")).toHaveText("bold");
  await expect(pane.locator("a")).toHaveCount(1);
  await expect(pane.locator("img")).toHaveCount(0);
  await expect(pane).toContainText("onerror=");
  await expect(pane).not.toContainText("a note to the editor");
  expect(await page.evaluate(() => "pwned" in window)).toBe(false);
});

test("documentation shows an image kept beside it (PP-419)", async ({ page }) => {
  await page.goto(NOTATION_URL);
  const rail = page.locator(".rail--left");
  if (await rail.isVisible()) await rail.click();
  await openFile(page, "workspace.dsl");
  await page.getByRole("button", { name: /^Documentation/ }).click();
  const image = page.locator(".docs__markdown img");
  await expect(image).toBeVisible();
  await expect.poll(() => image.evaluate((i: HTMLImageElement) => i.naturalWidth)).toBeGreaterThan(0);
});

test("links between documents and decisions open them here (PP-420)", async ({ page }) => {
  await page.goto(NOTATION_URL);
  const rail = page.locator(".rail--left");
  if (await rail.isVisible()) await rail.click();
  await openFile(page, "workspace.dsl");
  await page.getByRole("button", { name: /^Documentation/ }).click();
  const text = page.locator(".docs__markdown");
  const heading = text.locator("h1");

  await text.getByRole("link", { name: "a payment, step by step" }).click();
  await expect(heading).toHaveText("A payment, step by step");
  await page.locator(".docs__toc-item", { hasText: "Overview" }).click();

  // To the other list, and between two decisions there.
  await text.getByRole("link", { name: "send payments as they arrive" }).click();
  await expect(heading).toHaveText("1. Send payments as they arrive");
  await page.locator(".docs__toc-item", { hasText: "Publish payment events" }).last().click();
  await text.getByRole("link", { name: "the earlier decision" }).click();
  await expect(heading).toHaveText("2. Call each system after a payment");
  expect(page.context().pages()).toHaveLength(1);
});
