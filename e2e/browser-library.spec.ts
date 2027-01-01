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
