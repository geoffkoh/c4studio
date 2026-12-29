import { execFileSync } from "node:child_process";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

import { expect, test, type Page } from "@playwright/test";

/**
 * A badge in a published site opens the record it stands for (PP-418),
 * over a real `c4 publish` of the CALM notation sample, which names the
 * `architecture-portal` template and keeps its records in `records.json`.
 */

let site = "";

test.beforeAll(() => {
  site = mkdtempSync(join(tmpdir(), "c4-badges-"));
  const source = "samples/notation/payments-hub.architecture.json";
  execFileSync("uv", ["run", "c4", "publish", source, "-o", site, "--no-layout"], { stdio: "pipe" });
});

test.afterAll(() => {
  if (site) rmSync(site, { recursive: true, force: true });
});

async function open(page: Page) {
  await page.goto(pathToFileURL(join(site, "views/containers-hub.html")).href);
  await expect(page.locator(".c4v-stage")).toBeVisible();
}

const pill = (page: Page, text: string, within: string) =>
  page.locator(`${within} g.c4-badges text`, { hasText: text }).first();
const drawer = (page: Page) => page.locator(".c4v-drawer.c4v-open");

test("a badge on a box opens its record, not the box", async ({ page }) => {
  await open(page);
  await pill(page, "ASM-008", '[data-c4-id="router"]').click();
  await expect(drawer(page).getByRole("heading", { level: 2 })).toHaveText("Instructions arrive within a second");
  await expect(drawer(page).locator(".c4v-kind").first()).toHaveText("ASM-008 · assumption");
  await expect(drawer(page)).toContainText("Load test, April 2027");
  await expect(drawer(page).getByRole("button", { name: "Payment router" }).first()).toBeVisible();
  expect(page.url()).toContain("containers-hub.html");

  await drawer(page).getByRole("link", { name: "Open record" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Instructions arrive within a second");
});

test("one of two pills opens its own record, a count opens them all", async ({ page }) => {
  await open(page);
  await pill(page, "OPN-007", '[data-c4-id="fraud"]').click();
  await expect(drawer(page).getByRole("heading", { level: 2 })).toHaveText("May payment data leave the country?");

  await pill(page, "OPN-002 +2", 'g.c4-boundary[data-c4-id="hub"]').click();
  await expect(drawer(page).locator(".c4v-record")).toHaveCount(3);
  await expect(drawer(page)).toContainText("The card network may reject the new format");
});

test("a badge on a line opens its record, the line still opens the line", async ({ page }) => {
  await open(page);
  await pill(page, "RSK-011", 'g.c4-edge-label[data-c4-id="sends-card"]').click();
  await expect(drawer(page).getByRole("heading", { level: 2 })).toHaveText("The card network may reject the new format");

  await page.locator('g.c4-edge-label[data-c4-id="sends-card"] > text').first().click();
  await expect(drawer(page).locator(".c4v-kind").first()).toHaveText("Relationship");
  await expect(drawer(page).getByRole("link", { name: "The card network may reject the new format" })).toBeVisible();
});

test("the box still opens the box, with its records listed", async ({ page }) => {
  await open(page);
  await page.locator('g.c4-node[data-c4-id="router"] text', { hasText: "Payment router" }).first().click();
  await expect(drawer(page).getByRole("heading", { level: 2 })).toHaveText("Payment router");
  await expect(drawer(page).getByRole("link", { name: "Instructions arrive within a second" })).toBeVisible();
});

test("documentation shows its image, and decisions link to each other", async ({ page }) => {
  await page.goto(pathToFileURL(join(site, "docs/01-overview.html")).href);
  const image = page.locator("main img");
  await expect(image).toHaveAttribute("src", "../images/cut-over.svg");
  await expect.poll(() => image.evaluate((i: HTMLImageElement) => i.naturalWidth)).toBeGreaterThan(0);

  await page.goto(pathToFileURL(join(site, "decisions/3.html")).href);
  await page.getByRole("link", { name: "the earlier decision" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Call each system after a payment");
});

test("a document links to another, and to a decision (PP-420)", async ({ page }) => {
  const overview = pathToFileURL(join(site, "docs/01-overview.html")).href;
  await page.goto(overview);
  await page.locator("main").getByRole("link", { name: "a payment, step by step", exact: true }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("A payment, step by step");
  await page.goto(overview);
  await page.getByRole("link", { name: "send payments as they arrive" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Send payments as they arrive");
});
