import { expect, test, type Locator, type Page } from "@playwright/test";

import { fitView, openFile } from "./helpers";

/**
 * Moving boxes while the diagram animates to a new layout (PP-361). The
 * animation used to put a nudged box back, and what was saved was every box
 * half way. It lands at once instead, and the move is made from there.
 *
 * The page's clock is slowed for the animation, so each move is made well
 * inside it however slow the machine. Layout writes are answered here.
 */
// Cmd adds to a selection where the user agent says Mac (see canvas-gestures).
test.use({
  userAgent:
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36",
});

type Positions = Record<string, [number, number]>;
type Saved = { positions: Positions; sizes: Positions };

const LANDSCAPE = /^NorthWind – System Landscape/;
const CONTAINERS = /^Delivery Platform – Containers/;

const boxes = (page: Page) => page.locator(".react-flow__node-element");

/** Where every box is drawn, in diagram units. */
const drawn = (page: Page): Promise<Positions> =>
  boxes(page).evaluateAll((els) =>
    Object.fromEntries(
      els.map((el) => {
        const { m41, m42 } = new DOMMatrix(getComputedStyle(el).transform);
        return [el.getAttribute("data-id") ?? "", [Math.round(m41), Math.round(m42)]];
      }),
    ),
  );

/** The places of the boxes that are drawn; a save has boundaries too. */
const pick = (all: Positions, some: Positions): Positions =>
  Object.fromEntries(Object.keys(some).map((id) => [id, all[id]]));

async function open(page: Page, view = LANDSCAPE): Promise<Saved[]> {
  const saves: Saved[] = [];
  await page.route(/\/api\/views\/[^/]+\/(expansion|layout|line-style)$/, async (route) => {
    if (route.request().method() === "GET") return route.fallback();
    if (route.request().method() !== "DELETE" && route.request().url().endsWith("/layout")) {
      saves.push(route.request().postDataJSON() as Saved);
    }
    return route.fulfill({ json: {} });
  });
  await page.addInitScript(() => {
    const now = performance.now.bind(performance);
    const frame = window.requestAnimationFrame.bind(window);
    let rate = 1;
    let real = 0;
    let shown = 0;
    const at = (t: number) => shown + (t - real) * rate;
    performance.now = () => at(now());
    window.requestAnimationFrame = (callback) => frame((t) => callback(at(t)));
    (window as unknown as { setClock: (r: number) => void }).setClock = (next) => {
      const t = now();
      shown = at(t);
      real = t;
      rate = next;
    };
  });
  let loadedAt = Date.now();
  page.on("response", (response) => {
    if (/\/api\/views\/[^/]+\/graph/.test(response.url())) loadedAt = Date.now();
  });
  await page.setViewportSize({ width: 1500, height: 950 });
  await page.goto("/");
  const rail = page.locator(".rail--left");
  if (await rail.isVisible()) await rail.click();
  await page.getByRole("searchbox", { name: "Search files" }).fill("features/full-dsl-tour/workspace.dsl");
  await openFile(page, "features/full-dsl-tour/workspace.dsl");
  await page.getByRole("button", { name: view }).click();
  await expect(boxes(page).first()).toBeVisible({ timeout: 20_000 });
  await fitView(page);
  await expect.poll(() => Date.now() - loadedAt, { intervals: [100] }).toBeGreaterThan(800);
  return saves;
}

const setClock = (page: Page, rate: number) =>
  page.evaluate(
    (r) => (window as unknown as { setClock: (r: number) => void }).setClock(r),
    rate,
  );

/** Lay the view out with dagre and stop while the boxes are on their way.
    Returns where they are going, which that layout's own save says. */
async function relayout(page: Page, saves: Saved[]): Promise<Positions> {
  const before = await drawn(page);
  await setClock(page, 0.01);
  await page.getByRole("button", { name: "Reset layout" }).click();
  await page.getByRole("button", { name: "With dagre" }).click();
  await expect.poll(() => saves.length).toBe(1);
  // On its way: some box has left, and not all have arrived.
  await expect.poll(() => drawn(page)).not.toEqual(before);
  expect(await drawn(page)).not.toEqual(pick(saves[0].positions, before));
  return saves[0].positions;
}

/** What was saved last and what is drawn, once the clock has run on. */
async function expectAll(page: Page, saves: Saved[], expected: Positions): Promise<void> {
  await expect.poll(() => saves.length).toBe(2);
  expect(saves[1].positions).toEqual(expected);
  expect(saves[1].sizes).toEqual(saves[0].sizes);
  await setClock(page, 1);
  await page.waitForTimeout(500);
  const shown = await drawn(page);
  expect(shown).toEqual(pick(expected, shown));
}

const idOf = async (box: Locator) => (await box.getAttribute("data-id")) ?? "";

for (const [name, view] of [["a view", LANDSCAPE], ["a view with a boundary", CONTAINERS]] as const) {
  test(`an arrow key moves a box from where the animation was taking it, in ${name}`, async ({
    page,
  }) => {
    const saves = await open(page, view);
    const box = boxes(page).nth(3);
    await box.click();
    await expect(box).toHaveClass(/selected/);
    const id = await idOf(box);
    const target = await relayout(page, saves);
    await page.keyboard.press("Shift+ArrowRight");
    const [x, y] = target[id];
    await expectAll(page, saves, { ...target, [id]: [x + 10, y] });
  });
}

test("aligning moves only the selected boxes", async ({ page }) => {
  const saves = await open(page);
  const pair = [boxes(page).nth(2), boxes(page).nth(3)];
  await pair[0].click();
  await page.keyboard.down("Meta");
  await pair[1].click();
  await page.keyboard.up("Meta");
  await expect(page.locator(".react-flow__node.selected")).toHaveCount(2);
  const [a, b] = [await idOf(pair[0]), await idOf(pair[1])];
  const target = await relayout(page, saves);
  await page.getByRole("button", { name: /align left/i }).click();
  const left = Math.min(target[a][0], target[b][0]);
  await expectAll(page, saves, {
    ...target,
    [a]: [left, target[a][1]],
    [b]: [left, target[b][1]],
  });
});

test("a dragged box stays where it is dropped, and the rest arrive", async ({ page }) => {
  const saves = await open(page);
  const box = boxes(page).nth(3);
  const id = await idOf(box);
  const target = await relayout(page, saves);
  const at = (await box.boundingBox())!;
  const [x, y] = [at.x + at.width / 2, at.y + 10];
  await page.mouse.move(x, y);
  await page.mouse.down();
  await page.mouse.move(x + 60, y + 40, { steps: 6 });
  await page.mouse.up();
  await expect.poll(() => saves.length).toBe(2);
  const dropped = saves[1].positions[id];
  expect(dropped).not.toEqual(target[id]);
  await expectAll(page, saves, { ...target, [id]: dropped });
});
