import { execFileSync } from "node:child_process";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

import { expect, test, type Page } from "@playwright/test";

/**
 * The viewer of an interactive published site (PP-314), over a real
 * `c4 publish` of the insurance-claims sample with the bundled
 * `architecture-portal` template (PP-316), opened from `file://` as a
 * reader would open it from disk.
 *
 * What `tsc` and the Python tests cannot see: that a click opens the
 * drawer instead of following the box's link, that zoom moves the view,
 * that the lens draws halos, that a dynamic view steps, that nothing is
 * fetched from anywhere, and that the page without script is the page
 * it always was.
 */

const SAMPLE = "samples/structurizr/complete/insurance-claims/workspace.dsl";
const TEMPLATE = "architecture-portal";

let site = "";

test.beforeAll(() => {
  site = mkdtempSync(join(tmpdir(), "c4-viewer-"));
  execFileSync("uv", ["run", "c4", "publish", SAMPLE, "-o", site, "--template", TEMPLATE], {
    encoding: "utf8",
    stdio: "pipe",
  });
});

test.afterAll(() => {
  if (site) rmSync(site, { recursive: true, force: true });
});

const url = (path: string) => pathToFileURL(join(site, path)).href;

/** Console errors and every URL the page asked for. */
function watch(page: Page): { errors: string[]; requests: string[] } {
  const seen = { errors: [] as string[], requests: [] as string[] };
  page.on("console", (m) => {
    if (m.type() === "error") seen.errors.push(m.text());
  });
  page.on("pageerror", (e) => seen.errors.push(String(e)));
  page.on("request", (r) => seen.requests.push(r.url()));
  return seen;
}

const viewBox = (page: Page) => page.locator(".c4v-stage > svg").getAttribute("viewBox");
const width = async (page: Page) => Number((await viewBox(page))!.split(" ")[2]);
const node = (page: Page, id: string) => page.locator(`g.c4-node[data-c4-id="${id}"]`);
const CONTAINERS = "views/claimscontainers.html";
const FIRST_NOTICE = "data-flow/data-flow/firstnotice.html";
const FNOL_CAPABILITY = "capabilities/capabilities/first-notice-of-loss.html";

test.describe("the published site's viewer", () => {
  test("opens from disk and asks for nothing outside its folder", async ({ page }) => {
    const seen = watch(page);
    await page.goto(url(CONTAINERS));
    await expect(page.locator(".c4v-stage")).toBeVisible();
    await expect(page.getByRole("toolbar", { name: "Diagram" })).toBeVisible();
    expect(seen.errors).toEqual([]);
    const outside = seen.requests.filter((r) => !r.startsWith(pathToFileURL(site).href));
    expect(outside).toEqual([]);
  });

  test("zooms with the buttons, the keyboard and a pinch, not a plain wheel", async ({ page }) => {
    await page.goto(url(CONTAINERS));
    const fitted = await width(page);
    await page.getByRole("button", { name: "Zoom in" }).click();
    await expect.poll(() => width(page)).toBeLessThan(fitted * 0.8);
    await page.getByRole("button", { name: "Fit to frame" }).click();
    await expect.poll(() => width(page)).toBeCloseTo(fitted, 0);

    const stage = page.locator(".c4v-stage");
    const box = (await stage.boundingBox())!;
    await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
    await page.mouse.wheel(0, 200);
    await expect(stage).toHaveClass(/c4v-hinting/);
    expect(await width(page)).toBeCloseTo(fitted, 0);

    await page.keyboard.down("Control");
    await page.mouse.wheel(0, -200);
    await page.keyboard.up("Control");
    await expect.poll(() => width(page)).toBeLessThan(fitted);

    await stage.focus();
    await page.keyboard.press("0");
    await expect.poll(() => width(page)).toBeCloseTo(fitted, 0);
    await page.keyboard.press("+");
    await expect.poll(() => width(page)).toBeLessThan(fitted);
  });

  test("a click opens the drawer instead of following the box's link", async ({ page }) => {
    await page.goto(url(CONTAINERS));
    await node(page, "fraud").click();
    await expect(page).toHaveURL(url(CONTAINERS));
    const drawer = page.getByRole("complementary", { name: "Details" });
    await expect(drawer).toBeVisible();
    await expect(drawer.getByRole("heading", { level: 2 })).toHaveText("Fraud Screening");
    await expect(drawer).toContainText("Scores claims for fraud risk");
    // Its capability as a path from the top of the map.
    await expect(drawer.locator(".c4v-capabilities")).toContainText("Claims");
    await expect(drawer.locator(".c4v-capabilities")).toContainText("Fraud screening");
    await expect(drawer.getByRole("link", { name: "Open element page" })).toHaveAttribute(
      "href",
      url("elements/fraud.html"),
    );
    await expect(node(page, "fraud")).toHaveClass(/c4v-selected/);

    // An element named in the drawer opens there, and the box that draws
    // it is selected: here the container the component is inside.
    await drawer.getByRole("button", { name: "Assessment Service" }).first().click();
    await expect(drawer.getByRole("heading", { level: 2 })).toHaveText("Assessment Service");
    await expect(node(page, "claimsApi")).toHaveClass(/c4v-selected/);
    await expect(node(page, "fraud")).not.toHaveClass(/c4v-selected/);

    await page.keyboard.press("Escape");
    await expect(drawer).toBeHidden();
    await expect(node(page, "claimsApi")).not.toHaveClass(/c4v-selected/);
  });

  test("a modified click still follows the link", async ({ page, context }) => {
    await page.goto(url(CONTAINERS));
    const opened = context.waitForEvent("page");
    await node(page, "fraud").click({ modifiers: ["ControlOrMeta"] });
    const tab = await opened;
    await tab.waitForLoadState();
    expect(tab.url()).toMatch(/elements\/fraud\.html$/);
  });

  test("a line opens the relationship it draws", async ({ page }) => {
    await page.goto(url(CONTAINERS));
    const line = page.locator('g.c4-edge[data-c4-source="claimsApi"][data-c4-target="fraud"]');
    await line.locator(".c4v-hit").dispatchEvent("click");
    const drawer = page.getByRole("complementary", { name: "Details" });
    await expect(drawer.locator(".c4v-kind")).toHaveText("Relationship");
    await expect(drawer.getByRole("heading", { level: 2 })).toHaveText("Claims API → Fraud Screening");
  });

  test("hovering a box lights what it touches and sets its lines moving", async ({ page }) => {
    await page.goto(url(CONTAINERS));
    await node(page, "fraud").hover();
    await expect(page.locator(".c4v-stage")).toHaveClass(/c4v-focus/);
    await expect(node(page, "fraud")).toHaveClass(/c4v-lit/);
    await expect(node(page, "claimsApi")).toHaveClass(/c4v-lit/);
    await expect(node(page, "portal")).not.toHaveClass(/c4v-lit/);
    const line = page.locator('g.c4-edge[data-c4-source="claimsApi"][data-c4-target="fraud"]');
    await expect(line).toHaveClass(/c4v-march/);
  });

  test("the capability lens colours boxes and highlights one capability", async ({ page }) => {
    await page.goto(url(CONTAINERS));
    await page.getByRole("button", { name: "Capabilities" }).click();
    await page.getByRole("button", { name: "Colour by capability" }).click();
    const halos = page.locator(".c4v-halo");
    expect(await halos.count()).toBeGreaterThan(3);
    const legend = page.locator(".c4v-legend");
    await expect(legend).toBeVisible();
    await expect(legend).toContainText("Claims");

    await page.getByRole("button", { name: "Capabilities" }).click();
    await page.getByRole("button", { name: /^Fraud screening/ }).click();
    await expect(halos).toHaveCount(1);
    await expect(node(page, "portal")).toHaveClass(/c4v-dim/);
    await expect(node(page, "fraud")).not.toHaveClass(/c4v-dim/);
    await expect(legend).toContainText("Claims › Assessment › Fraud screening");

    await page.getByRole("button", { name: "Capabilities" }).click();
    await page.getByRole("button", { name: "Off" }).click();
    await expect(halos).toHaveCount(0);
    await expect(legend).toBeHidden();
  });

  test("a dynamic view steps through its interactions", async ({ page }) => {
    await page.goto(url(FIRST_NOTICE));
    const player = page.getByRole("group", { name: "Steps" });
    await expect(player).toContainText("4 steps");
    await player.getByRole("button", { name: "Next step" }).click();
    await expect(player).toContainText("Step 1 of 4");
    await expect(player.locator(".c4v-caption")).toContainText("Reports a burst pipe");
    await expect(page.locator('g.c4-edge[data-c4-order="1"]')).toHaveClass(/c4v-now/);
    await expect(page.locator('g.c4-edge[data-c4-order="2"]')).toHaveClass(/c4v-future/);
    await player.getByRole("button", { name: "Next step" }).click();
    await expect(page.locator('g.c4-edge[data-c4-order="1"]')).toHaveClass(/c4v-past/);
    await player.getByRole("button", { name: "Play the steps" }).click();
    await expect(player).toContainText("Step 3 of 4");
    await expect(player).toContainText("Step 4 of 4", { timeout: 5000 });
    await player.getByRole("button", { name: "Show every step" }).click();
    await expect(player).toContainText("4 steps");
    await expect(page.locator("g.c4-edge.c4v-future")).toHaveCount(0);
  });

  test("data-flow lines move in the direction the data goes", async ({ page }) => {
    await page.goto(url(FIRST_NOTICE));
    const path = page.locator("g.c4-edge path:not(.c4v-hit)").first();
    await expect(path).toHaveCSS("animation-name", "c4v-march");
    await page.getByRole("button", { name: "Animate the data flow" }).click();
    await expect(path).toHaveCSS("animation-name", "none");
  });

  test("nothing moves for a reader who asked for less motion", async ({ browser }) => {
    const context = await browser.newContext({ reducedMotion: "reduce" });
    const page = await context.newPage();
    await page.goto(url(FIRST_NOTICE));
    await expect(page.getByRole("button", { name: "Animate the data flow" })).toHaveAttribute(
      "aria-pressed",
      "false",
    );
    await node(page, "fnol").hover();
    await expect(page.locator("g.c4-edge path:not(.c4v-hit)").first()).toHaveCSS("animation-name", "none");
    await context.close();
  });

  test("search selects an element this page draws, and opens a page otherwise", async ({ page }) => {
    await page.goto(url(CONTAINERS));
    await page.keyboard.press("/");
    const dialog = page.getByRole("dialog", { name: "Search the site" });
    await expect(dialog).toBeVisible();
    await page.keyboard.type("fraud scr");
    await expect(dialog.getByRole("option").first()).toContainText("In this diagram");
    await page.keyboard.press("Enter");
    await expect(dialog).toBeHidden();
    await expect(page.getByRole("complementary", { name: "Details" }).getByRole("heading", { level: 2 })).toHaveText(
      "Fraud Screening",
    );

    await page.keyboard.press("Escape");
    await page.getByRole("button", { name: "Search the site" }).click();
    await page.keyboard.type("damage estimation");
    await page.keyboard.press("Enter");
    await expect(page).toHaveURL(/capabilities\/.*\.html$/);
  });

  test("full screen fills the window and Escape leaves it", async ({ page }) => {
    await page.goto(url(CONTAINERS));
    await page.getByRole("button", { name: "Full screen" }).click();
    const stage = page.locator(".c4v-stage");
    await expect(stage).toHaveClass(/c4v-max/);
    const box = (await stage.boundingBox())!;
    const viewport = page.viewportSize()!;
    expect(box.width).toBeCloseTo(viewport.width, 0);
    expect(box.height).toBeCloseTo(viewport.height, 0);
    await page.keyboard.press("Escape");
    await expect(stage).not.toHaveClass(/c4v-max/);
  });

  test("the portal's app bar holds the search", async ({ page }) => {
    await page.goto(url(CONTAINERS));
    const trigger = page.locator(".portal-bar").getByRole("button", { name: "Search the site" });
    await expect(trigger).toBeVisible();
    await trigger.click();
    await expect(page.getByRole("dialog", { name: "Search the site" })).toBeVisible();
  });

  test("a capability page opens with its capability lit", async ({ page }) => {
    const seen = watch(page);
    await page.goto(url(FNOL_CAPABILITY));
    const legend = page.locator(".c4v-legend");
    await expect(legend).toBeVisible();
    await expect(legend).toContainText("Claims › Claim intake › First notice of loss");
    await expect(page.locator(".c4v-halo")).toHaveCount(2);
    await expect(node(page, "portal")).not.toHaveClass(/c4v-dim/);
    await expect(node(page, "fnol")).not.toHaveClass(/c4v-dim/);
    // What they work with is faded by the drawing itself: the lens does
    // not dim it a second time.
    const context = node(page, "policyholder");
    await expect(context.locator("g[opacity]").first()).toHaveAttribute("opacity", "0.4");
    await expect(context).not.toHaveClass(/c4v-dim/);
    expect(seen.errors).toEqual([]);
  });

  test("the dashboard opens every section", async ({ page }) => {
    await page.goto(url("index.html"));
    await expect(page.locator(".stat")).toHaveCount(6);
    await expect(page.locator(".dash-card")).toHaveCount(3);
    await page.locator(".dash-card").filter({ hasText: "Requirements" }).getByRole("link", { name: "Requirements" }).click();
    await expect(page).toHaveURL(/records\/requirements\/index\.html$/);
    await expect(page.getByRole("navigation", { name: "Breadcrumb" })).toContainText("Home");
  });

  test("without script the page is the drawing it always was", async ({ browser }) => {
    const context = await browser.newContext({ javaScriptEnabled: false });
    const page = await context.newPage();
    await page.goto(url(CONTAINERS));
    await expect(page.locator(".c4v-stage")).toHaveCount(0);
    const svg = page.locator(".diagram > svg");
    await expect(svg).toBeVisible();
    await expect(svg).toHaveAttribute("width", /\d+/);
    await expect(page.locator('g.c4-node[data-c4-id="fraud"] a.c4-link')).toHaveAttribute(
      "href",
      "../elements/fraud.html",
    );
    await context.close();
  });
});
