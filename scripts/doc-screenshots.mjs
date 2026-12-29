#!/usr/bin/env node
/**
 * Regenerate the screenshots the README and the project site use.
 *
 *     node scripts/doc-screenshots.mjs
 *
 * Run from the repository root after `npm run build`, so the Studio is the
 * committed bundle. It starts its own Studio on a spare port (with
 * `--no-config`, so a personal configuration file changes nothing),
 * publishes the Meridian Bank sample twice (the template it names, and
 * the `midnight` theme) into a temporary folder, and writes:
 *
 *   website/assets/studio.jpg              the home page's hero
 *   website/assets/editor.jpg              the editor beside a diagram
 *   docs/images/perspective-overlay.png    a perspective shown over a view
 *   docs/images/publish-dashboard.jpg      a published portal's front page
 *   docs/images/publish-capability.jpg     a capability page, drawer open
 *   docs/images/publish-flow.jpg           a dynamic view, mid-play
 *   docs/images/publish-midnight.jpg       the same site, midnight theme
 *   docs/images/publish-record.jpg         a badge's record, from the tutorials' shop
 *
 * Everything is laid out afresh, as CI would: a saved layout file beside
 * a workspace it opens makes the run stop rather than shoot someone's
 * arrangement. Look at every image before committing it.
 */

import { spawn, spawnSync } from "node:child_process";
import { existsSync, mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";

import { chromium } from "@playwright/test";

const ROOT = resolve(import.meta.dirname, "..");
const SAMPLES = join(ROOT, "samples", "structurizr");
const BANK = join(SAMPLES, "complete/meridian-bank", "workspace.dsl");
const SHOP = join(ROOT, "samples", "online-shop", "shop.architecture.json");
const PORT = 8096;
const STUDIO = `http://127.0.0.1:${PORT}/`;
const SITE_ASSETS = join(ROOT, "website", "assets");
const IMAGES = join(ROOT, "docs", "images");

for (const layout of [
  join(SAMPLES, "complete/meridian-bank", "workspace.layout.json"),
  join(SAMPLES, "features/network-security/workspace.layout.json"),
]) {
  if (existsSync(layout)) {
    console.error(`${layout} would be drawn instead of a fresh layout; move it aside first.`);
    process.exit(1);
  }
}

const work = mkdtempSync(join(tmpdir(), "c4studio-shots-"));
const c4 = (...args) => {
  const run = spawnSync("uv", ["run", "c4", ...args], { cwd: ROOT, stdio: "inherit" });
  if (run.status !== 0) throw new Error(`c4 ${args.join(" ")} failed`);
};
c4("publish", BANK, "-o", join(work, "bank"), "--clean");
c4("publish", BANK, "-o", join(work, "midnight"), "--clean", "--theme", "midnight");
c4("publish", SHOP, "-o", join(work, "shop"), "--clean", "--no-layout");

const server = spawn(
  "uv",
  ["run", "c4", "webapp", SAMPLES, "--port", String(PORT), "--no-config", "--no-browser"],
  { cwd: ROOT, stdio: "ignore" },
);
const browser = await chromium.launch();
try {
  await waitForStudio();
  await shootStudio();
  await shootSite();
} finally {
  await browser.close();
  server.kill();
  rmSync(work, { recursive: true, force: true });
}

async function waitForStudio() {
  for (let i = 0; i < 60; i++) {
    try {
      if ((await fetch(STUDIO)).ok) return;
    } catch {
      // not listening yet
    }
    await new Promise((r) => setTimeout(r, 500));
  }
  throw new Error("the Studio did not start");
}

async function shootStudio() {
  // 1440 x 860 at 1.25 makes the 1800 x 1075 images the site expects.
  const page = await browser.newPage({ viewport: { width: 1440, height: 860 }, deviceScaleFactor: 1.25 });
  const search = page.getByRole("searchbox", { name: "Search files" });
  const settle = (ms = 900) => page.waitForTimeout(ms);

  async function open(query, name) {
    await search.fill(query);
    await page.getByRole("button", { name: `${name} DSL`, exact: true }).click();
    // The file's button is disabled while it loads.
    await page.waitForFunction(
      (label) => {
        const button = [...document.querySelectorAll("button")].find((b) => b.textContent.trim() === `${label}DSL`);
        return button && !button.disabled;
      },
      name,
      { timeout: 20_000 },
    );
    await search.fill("");
  }
  /** Fit the view; then, with `drop`, zoom out a step and move it down
   *  clear of the toolbar, which fitting does not allow for. */
  async function fit(drop = 0) {
    await page.locator(".react-flow__controls-fitview").click();
    await settle();
    if (!drop) return;
    await page.locator(".react-flow__controls-zoomout").click();
    await settle(500);
    const pane = await page.locator(".react-flow__pane").boundingBox();
    const x = pane.x + 30;
    const y = pane.y + pane.height - 40;
    await page.mouse.move(x, y);
    await page.mouse.down();
    await page.mouse.move(x, y + drop, { steps: 5 });
    await page.mouse.up();
    await settle(400);
  }
  async function view(title, drop = 0) {
    await page.getByRole("button", { name: title }).first().click();
    await page.locator(".react-flow__node").first().waitFor();
    await settle(2000);
    await fit(drop);
  }
  const shoot = async (path, options = {}) => {
    await page.mouse.move(5, 500); // no hover
    await settle(300);
    await page.screenshot({ path, ...options });
  };

  await page.goto(STUDIO);
  await open("meridian", "workspace.dsl");

  // The hero: a context view with a box selected and its details open.
  await view(/The Card Platform and what it talks to/, 30);
  await page.locator(".react-flow__node", { hasText: "Issues debit cards" }).first().click();
  await page.getByRole("button", { name: /^Details$/ }).click();
  await settle(1200);
  await shoot(join(SITE_ASSETS, "studio.jpg"), { type: "jpeg", quality: 85 });
  await page.getByRole("button", { name: /^Details$/ }).click();

  // The editor beside the containers of the system it shows.
  await view(/Inside the Card Platform/);
  await page.getByRole("button", { name: /^Source$/ }).first().click();
  await settle(1500);
  const line = page.locator(".cm-line", { hasText: "cards = softwareSystem" });
  const scroller = page.locator(".editor__surface .cm-scroller");
  for (let i = 0; i < 100 && !(await line.count()); i++) {
    await scroller.evaluate((el) => (el.scrollTop += 400));
    await settle(60);
  }
  await line.evaluate((el) => {
    const box = el.closest(".cm-scroller");
    box.scrollTop += el.getBoundingClientRect().top - box.getBoundingClientRect().top - 24;
  });
  await fit(50);
  await shoot(join(SITE_ASSETS, "editor.jpg"), { type: "jpeg", quality: 85 });
  await page.getByRole("button", { name: "Hide the Source" }).click();

  // A perspective over a view, cropped to the drawing and its legend, at
  // twice the resolution. The window is tall because the view is.
  await page.close();
  const wide = await browser.newPage({ viewport: { width: 1180, height: 1300 }, deviceScaleFactor: 2 });
  // The server still has the bank loaded, so its views are listed.
  await wide.goto(STUDIO);
  await wide.getByRole("button", { name: /The Payments Hub and what it talks to/ }).first().click();
  await wide.locator(".react-flow__node").first().waitFor();
  await wide.waitForTimeout(2000);
  await wide.getByRole("button", { name: "Hide the sidebar" }).click();
  await wide.waitForTimeout(600);
  await wide.locator("#perspective-picker").selectOption("Resilience");
  await wide.waitForTimeout(800);
  await wide.locator(".react-flow__controls-fitview").click();
  await wide.waitForTimeout(900);
  await wide.mouse.move(5, 5);
  // The toolbar and breadcrumb (React Flow panels), minimap and zoom
  // buttons float over the canvas; the legend's "Not in Resilience" names the perspective.
  await wide.evaluate(() => {
    const floating = [
      ...document.querySelectorAll(".react-flow__panel, .react-flow__minimap, .react-flow__controls"),
    ];
    for (const el of floating) if (el) el.style.visibility = "hidden";
  });
  const drawing = await wide.evaluate(() => {
    const boxes = [...document.querySelectorAll(".react-flow__node, .react-flow__edge-path, [class*='legend']:not([style*='hidden'])")]
      .map((el) => el.getBoundingClientRect())
      .filter((r) => r.width && r.height);
    const pad = 28;
    const left = Math.min(...boxes.map((r) => r.left)) - pad;
    const top = Math.min(...boxes.map((r) => r.top)) - pad;
    const right = Math.max(...boxes.map((r) => r.right)) + pad;
    const bottom = Math.max(...boxes.map((r) => r.bottom)) + pad;
    return { x: Math.max(0, left), y: Math.max(0, top), width: right - Math.max(0, left), height: bottom - Math.max(0, top) };
  });
  await wide.screenshot({ path: join(IMAGES, "perspective-overlay.png"), clip: drawing });
  await wide.close();
}

async function shootSite() {
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1.25 });
  const go = async (site, path) => {
    await page.goto(`file://${join(work, site, path)}`);
    await page.waitForTimeout(800);
  };
  const scrollTo = (selector, gap) =>
    page.evaluate(
      ([s, g]) => {
        const el = document.querySelector(s);
        window.scrollTo(0, el.getBoundingClientRect().top + window.scrollY - g);
      },
      [selector, gap],
    );
  const jpeg = { type: "jpeg", quality: 85 };

  await go("bank", "index.html");
  await page.screenshot({ path: join(IMAGES, "publish-dashboard.jpg"), ...jpeg });

  // A capability's diagram with one of its systems clicked.
  await go("bank", "capabilities/capabilities/payments.html");
  await scrollTo("[data-c4-capability]", 30);
  const box = await page.locator('[data-c4-capability] g.c4-node[data-c4-id="payments"]').boundingBox();
  await page.mouse.click(box.x + box.width / 2, box.y + box.height / 2);
  await page.mouse.move(5, 5);
  await page.waitForTimeout(900);
  await page.screenshot({ path: join(IMAGES, "publish-capability.jpg"), ...jpeg });

  // A flow three steps in.
  await go("bank", "views/cardpayment.html");
  await scrollTo(".page h1", 20);
  for (let i = 0; i < 3; i++) {
    await page.getByRole("button", { name: "Next step" }).click();
    await page.waitForTimeout(450);
  }
  await page.mouse.move(5, 5);
  await page.waitForTimeout(800);
  await page.screenshot({ path: join(IMAGES, "publish-flow.jpg"), ...jpeg });

  await go("midnight", "capabilities/capabilities/customer-management.html");
  await page.screenshot({ path: join(IMAGES, "publish-midnight.jpg"), ...jpeg });

  // A badge's record, open beside the diagram that has the badge.
  await go("shop", "views/containers-shop.html");
  await page.locator('g.c4-badges text', { hasText: "RSK-001" }).first().click();
  await page.mouse.move(5, 5);
  await page.waitForTimeout(900);
  await page.screenshot({ path: join(IMAGES, "publish-record.jpg"), ...jpeg });
  await page.close();
}
