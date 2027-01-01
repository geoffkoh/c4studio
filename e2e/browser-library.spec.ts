import { execFileSync } from "node:child_process";
import { mkdtempSync, readdirSync, readFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { expect, test, type Frame, type Page } from "@playwright/test";

/**
 * `packages/browser` in a real browser (PP-427): its demo pages, opened from
 * disk. `tests/test_browser_reader.py` holds its readers to Python's; this is
 * the rest: the drawing, the blocks, the tabs, and what a frame may reach.
 */
const DEMO = resolve(__dirname, "../packages/browser/dist/demo");
const SHOP = resolve(__dirname, "../samples/online-shop");
const demo = (name: string) => pathToFileURL(join(DEMO, name)).href;

/** What `c4 render` draws, by view key. */
function rendered(file: string): Record<string, string> {
  const out = mkdtempSync(join(tmpdir(), "c4-browser-"));
  execFileSync("uv", ["run", "c4", "render", join(SHOP, file), "-o", out]);
  return Object.fromEntries(readdirSync(out).filter((f) => f.endsWith(".svg"))
    .map((f) => [f.slice(0, -4), readFileSync(join(out, f), "utf8")]));
}

declare const c4studio: {
  load(block: string, options?: object): Promise<{ views: { key: string; svg(): Promise<string> }[]; warnings: string[] }>;
};

const PACKAGE = resolve(__dirname, "../packages/browser");

test.describe("the npm package", () => {
  const { version } = JSON.parse(readFileSync(join(PACKAGE, "package.json"), "utf8"));
  const readme = readFileSync(join(PACKAGE, "README.md"), "utf8").replaceAll("\r\n", "\n");
  const examples = [...readme.matchAll(/```html\n([\s\S]*?)```/g)].map((m) => m[1]);
  const CDN = `https://cdn.jsdelivr.net/npm/c4studio@${version}/`;

  /** Shows a page on a made-up site, with the package where the README links to it. */
  async function show(page: Page, body: string): Promise<string[]> {
    const other: string[] = [];
    // Not `**/*`: WebKit asks about `blob:` too, which is how a drawing is shown.
    await page.route(/^https?:/, (route) => {
      const url = route.request().url();
      if (url === "https://site.test/") return route.fulfill({ contentType: "text/html", body: `<!DOCTYPE html><meta charset="utf-8">${body}` });
      if (url === "https://site.test/models/docs/workspace.dsl") return route.fulfill({ path: join(SHOP, "workspace.dsl") });
      if (url.startsWith(CDN)) return route.fulfill({ path: join(PACKAGE, url.slice(CDN.length)), contentType: "text/javascript" });
      if (!url.endsWith("/favicon.ico")) other.push(url);
      return route.abort();
    });
    await page.goto("https://site.test/");
    return other;
  }

  test("every example in the README draws", async ({ page }) => {
    const expected = [
      { tabs: 2, picture: "Who uses the shop" },
      { tabs: 0, picture: "Who uses the shop" },
      { tabs: 0, picture: "What runs inside the shop" },
      { tabs: 0, picture: "Who uses the shop", source: true },
    ];
    expect(examples).toHaveLength(expected.length);
    for (const [i, { tabs, picture, source }] of expected.entries()) {
      await page.unrouteAll();
      const other = await show(page, examples[i]);
      await expect(page.locator("img")).toHaveAttribute("alt", picture);
      await expect(page.locator("img")).toBeVisible();
      await expect(page.getByRole("tab")).toHaveCount(tabs);
      await expect(page.locator("[role=alert], .warnings")).toHaveCount(0);
      await expect(page.locator(".source")).toHaveCount(source ? 1 : 0);
      // Really drawn, not a broken image.
      expect(await page.locator("img").evaluate((img: HTMLImageElement) => img.naturalWidth)).toBeGreaterThan(200);
      expect(other).toEqual([]);
    }
  });

  test("the source is shown when asked, as text, and can be copied", async ({ page }) => {
    await show(page, `<div id="d"></div><script src="${CDN}dist/elk.bundled.js"></script><script src="${CDN}dist/c4studio.js"></script>`);
    const model = 'workspace {\n    model {\n        a = person "<img src=x onerror=window.ran=1>"\n    }\n    views {\n        systemLandscape "L" {\n            include *\n        }\n    }\n}';
    const mount = (block: string, files: Record<string, string> = {}) => page.evaluate(([text, given]) =>
      (window as unknown as { c4studio: { mount(e: Element, b: string, o: object): Promise<void> } }).c4studio
        .mount(document.getElementById("d")!, text, { showSource: true, readFile: (name: string) => given[name] }), [block, files] as const);
    const pre = page.locator("pre"), copy = page.getByRole("button", { name: /Copy|Copied|Selected/ });

    // The block's own model, without its header.
    await mount(`---\nview: L\n---\n\n${model}\n`);
    await expect(pre).toBeHidden();
    await page.getByText("View source", { exact: true }).click();
    await expect(pre).toBeVisible();
    expect(await pre.textContent()).toBe(model);
    expect(await page.evaluate(() => "ran" in window)).toBe(false);

    // With a clipboard, and with none.
    await page.evaluate(() => Object.defineProperty(navigator, "clipboard", { configurable: true, value: { writeText: async (t: string) => { (window as unknown as { kept: string }).kept = t; } } }));
    await copy.click();
    await expect(copy).toHaveText("Copied");
    expect(await page.evaluate(() => (window as unknown as { kept: string }).kept)).toBe(model);
    await page.evaluate(() => Object.defineProperty(navigator, "clipboard", { configurable: true, value: undefined }));
    await copy.click();
    await expect(copy).toHaveText("Selected");
    await expect(pre).toBeFocused();

    // A file's, by its path.
    await mount("---\nsource: docs/../docs/a.dsl\n---", { "docs/a.dsl": model });
    await page.getByText("View source: docs/a.dsl").click();
    expect(await pre.textContent()).toBe(model);
  });

  test("the website's guide draws what a reader types, and keeps their tab", async ({ page }) => {
    const site = mkdtempSync(join(tmpdir(), "c4-site-"));
    execFileSync("uv", ["run", "python", "website/build.py", "--no-example", "-o", site], { cwd: resolve(__dirname, "..") });
    await page.route(/^https?:/, (route) => {
      const url = route.request().url();
      if (url.startsWith(CDN)) return route.fulfill({ path: join(PACKAGE, url.slice(CDN.length)), contentType: "text/javascript" });
      return route.abort();
    });
    await page.goto(pathToFileURL(join(site, "web-page.html")).href);
    const picture = page.locator("#live-diagram img"), source = page.getByLabel("Structurizr DSL, edit it here");
    await expect(picture).toHaveAttribute("alt", "Who uses the shop");
    await page.getByRole("tab", { name: "Inside the shop" }).click();
    await expect(picture).toHaveAttribute("alt", "Inside the shop");
    await source.fill((await source.inputValue()).replace("Inside the shop", "What it is made of"));
    await expect(picture).toHaveAttribute("alt", "What it is made of");
    await source.fill("workspace {");
    await expect(page.locator("#live-diagram").getByRole("alert")).toBeVisible();
  });

  test("a script that arrives late still draws, and nothing is drawn twice", async ({ page }) => {
    const block = examples[1].slice(examples[1].indexOf('<script type="application/c4studio">'));
    await show(page, block);
    for (const name of ["elk.bundled.js", "c4studio.js"]) await page.addScriptTag({ url: `${CDN}dist/${name}` });
    await expect(page.locator("img")).toHaveCount(1);
    await page.evaluate((html) => {
      const added = document.createElement("script");
      added.type = "application/c4studio";
      added.textContent = html.replace(/<\/?script[^>]*>/g, "");
      document.body.append(added);
      return (window as unknown as { c4studio: { run(): Promise<void> } }).c4studio.run();
    }, block);
    await expect(page.locator("img")).toHaveCount(2);
  });

  test("it holds what it should, with the licences of what is bundled", ({ browserName }) => {
    test.skip(browserName !== "chromium", "the same whichever browser");
    const npm = process.platform === "win32" ? "npm.cmd" : "npm";
    // A bare `npm pack` builds again first, which the tests have no need of.
    const [packed] = JSON.parse(execFileSync(npm, ["pack", "--dry-run", "--json", "--ignore-scripts"], { cwd: PACKAGE, encoding: "utf8" }));
    expect(packed.files.map((f: { path: string }) => f.path).sort()).toEqual(
      ["LICENSE", "README.md", "dist/c4studio.js", "dist/elk.bundled.js", "dist/elkjs-LICENSE.md", "package.json"]);
    const text = (path: string) => readFileSync(resolve(__dirname, "..", path), "utf8").replaceAll("\r\n", "\n").trim();
    const library = text("packages/browser/dist/c4studio.js");
    for (const name of ["dagre", "graphlib", "lodash"]) expect(library).toContain(text(`node_modules/${name}/LICENSE`));
    expect(library).toContain(text("LICENSE"));
    expect(text("packages/browser/LICENSE")).toBe(text("LICENSE"));
    // The links in the README are to this version.
    expect(readme.match(/c4studio@[\d.]+/g)!.every((link) => link === `c4studio@${version}`)).toBe(true);
  });
});

test.describe("the demo pages", () => {
  test.use({ offline: true });

  let outside: string[];
  test.beforeEach(({ page }) => {
    outside = [];
    page.on("request", (r) => { if (!/^(file|blob|data):/.test(r.url())) outside.push(r.url()); });
  });
  test.afterEach(() => expect(outside).toEqual([]));

  async function github(page: Page): Promise<Frame[]> {
    await page.goto(demo("github.html"));
    await drawn(page);
    return page.frames().filter((f) => f !== page.mainFrame());
  }
  const drawn = (page: Page) =>
    page.waitForFunction(() => Number(document.documentElement.dataset.drawn) >= document.querySelectorAll("iframe").length);

  test("blocks in sandboxed frames draw what c4 render does", async ({ page }) => {
    const frames = await github(page);
    const svgs = (frame: Frame) => frame.evaluate(async () => {
      const { block, options } = window as unknown as { block: string; options: object };
      const { views } = await c4studio.load(block, options);
      return Object.fromEntries(await Promise.all(views.map(async (v) => [v.key, await v.svg()] as const)));
    });
    const dsl = rendered("workspace.dsl"), calm = rendered("shop.architecture.json");
    expect(await svgs(frames[2])).toEqual({ Context: dsl.Context });
    expect(await svgs(frames[3])).toEqual({ Containers: dsl.Containers });
    expect(await svgs(frames[4])).toEqual({ inside: calm.inside, "flow-checkout": calm["flow-checkout"] });
  });

  test("one view is a picture, several have tabs, and a wrong one is named", async ({ page }) => {
    const frames = await github(page);
    expect(await Promise.all(frames.map((f) => f.getByRole("tab").count()))).toEqual([2, 0, 0, 0, 2, 0]);
    expect(await Promise.all(frames.map((f) => f.locator("img").count()))).toEqual([1, 1, 1, 1, 1, 0]);
    await expect(frames[5].getByRole("alert")).toHaveText(/no view 'Contaners'; there is Context, Containers/);
    // Each frame is as tall as what it holds, those out of sight included.
    const held = await Promise.all(frames.map((f) => f.evaluate(() => document.getElementById("c4")!.offsetHeight)));
    const heights = await page.locator("iframe").evaluateAll((all) => all.map((f) => (f as HTMLElement).offsetHeight));
    heights.forEach((height, i) => expect(Math.abs(height - held[i])).toBeLessThan(6));

    await frames[0].getByRole("tab").first().focus();
    await page.keyboard.press("ArrowRight");
    await expect(frames[0].getByRole("tab").nth(1)).toHaveAttribute("aria-selected", "true");
    await expect(frames[0].locator("img")).toHaveAttribute("alt", "What signup is made of");
  });

  test("a site that gives no files still draws models written in blocks", async ({ page }) => {
    const frames = await github(page);
    await page.uncheck("#give");
    await drawn(page);
    expect(await Promise.all(frames.map((f) => f.locator("img").count()))).toEqual([1, 1, 0, 0, 0, 0]);
    await expect(frames[2].getByRole("alert")).toHaveText(/does not give files to diagrams/);
  });

  test("the editor draws what is typed, and says what is wrong", async ({ page }) => {
    await page.goto(demo("editor.html"));
    await expect(page.locator("#out img")).toBeVisible();
    const source = page.locator("#source"), dsl = await source.inputValue();
    await source.fill(dsl.replace("->", "-> ->"));
    await expect(page.locator("#say")).toHaveText(/line \d+: relationship requires a destination/);
    await source.fill(dsl.replace('"The shop and what it depends on"', '"Typed just now"'));
    await expect(page.getByRole("button", { name: "Typed just now" })).toBeVisible();
    await page.getByRole("button", { name: "FINOS CALM" }).click();
    await expect(page.getByRole("button", { name: "Inside the shop" })).toBeVisible();
    await expect(page.locator("#say")).toHaveText("");
  });

  test("headers and files: what is accepted, refused and asked for", async ({ page }) => {
    await page.goto(demo("document.html"));
    await expect(page.locator("html[data-c4studio=done]")).toBeAttached();
    await expect(page.locator("figure img")).toHaveCount(3);
    await expect(page.locator("[data-failed]")).toHaveCount(0);

    const model = 'workspace { model { a = person "A" } views { systemLandscape "L" { include * } } }';
    const source = (path: string) => `---\nsource: ${path}\n---`;
    const cases: [string, Record<string, string> | null, RegExp, string[]][] = [
      [model, null, /^L$/, []],
      [`---\r\nview: "L"\r\n---\r\n${model}`, null, /^L$/, []],
      [`---\nview: L\n${model}`, null, /line 1: the header is never closed/, []],
      [`---\nveiw: L\n---\n${model}`, null, /line 2: the header has 'veiw'/, []],
      [`${source("a.dsl")}\n${model}`, {}, /not both/, []],
      ["  \n", null, /there is no model/, []],
      // A mistake is on the block's own line, its header counted.
      ["---\nview: L\n---\nworkspace {\n  model {\n    a ->\n  }\n}", null, /^line 7: /, []],
      [source("a.dsl"), {}, /there is no file 'a\.dsl'/, ["a.dsl"]],
      // Refused before the host is asked for anything.
      [source("../../etc/passwd"), {}, /not a file in this repository/, []],
      [source("/etc/passwd"), {}, /not a file in this repository/, []],
      [source("https://x.test/a.dsl"), {}, /not a file in this repository/, []],
      [source("docs/a.dsl"), { "docs/a.dsl": "workspace {\n!include ../../x.dsl\n}" }, /not a file in this repository/, ["docs/a.dsl"]],
      // A theme that cannot be had is left out with a warning, and a web address is never asked for.
      [model.replace("views {", "views { theme default\n"), null, /^L \| line 1: the theme 'https:.* is left out: web addresses/, []],
      [model.replace("views {", 'views { theme "t.json"\n'), null, /^L \| line 1: the theme 't\.json' is left out/, []],
      [source("d/a.dsl"), { "d/a.dsl": model.replace("views {", 'views { theme "https://x.test/t.json"\n theme "t.json"\n') },
        /^L \| .*web addresses.* \| .*not found here/, ["d/a.dsl", "d/t.json"]],
      [source("a.dsl"), { "a.dsl": model.replace("views {", 'views { theme "t.json"\n'), "t.json": "{" }, /^L \| .*not a JSON object/, ["a.dsl", "t.json"]],
      // Files that name themselves end.
      [source("a.dsl"), { "a.dsl": "workspace {\n!include b.dsl\n}", "b.dsl": "!include b.dsl" }, /includes itself/, ["a.dsl", "b.dsl"]],
      [source("a.json"), { "a.json": '{"metadata":{"c4studio.calm.mappingFile":"m.json"},"nodes":[]}', "m.json": '{"unique-id":"m","extends":"m.json"}' },
        /extends itself/, ["a.json", "m.json"]],
    ];
    for (const [block, files, answer, asked] of cases) {
      const got = await page.evaluate(async ([text, given]) => {
        const names: string[] = [];
        const options = given ? { readFile: (name: string) => { names.push(name); return given[name]; } } : {};
        try { 
          const { views, warnings } = await c4studio.load(text, options);
          return { said: [views.map((v) => v.key).join(), ...warnings].join(" | "), names };
        }
        catch (e) { return { said: (e as Error).message, names }; }
      }, [block, files] as const);
      expect(got.said, block).toMatch(answer);
      expect(got.names, block).toEqual(asked);
    }
  });
});
