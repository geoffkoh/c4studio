import { expect, test, type Locator, type Page } from "@playwright/test";

import { fitView, openFile } from "./helpers";

/**
 * Arranging a diagram by hand: moving, nudging, snapping, aligning and
 * spacing boxes, bending lines, dragging labels, and stepping through a
 * dynamic view (PP-356).
 *
 * Each is checked by what is saved, since that is what the next reload and
 * `c4 render` draw. Layout writes are answered here: the server serves
 * `samples/structurizr/`, which no test may change.
 */
type Saved = {
  positions: Record<string, [number, number]>;
  waypoints?: Record<string, [number, number][]>;
  routing?: Record<string, string>;
  labels?: Record<string, [number, number]>;
  chrome?: Record<string, [number, number]>;
};

async function open(page: Page, view: RegExp, style = "bezier"): Promise<Saved[]> {
  const saves: Saved[] = [];
  await page.route(/\/api\/views\/[^/]+\/(expansion|layout|line-style)$/, async (route) => {
    if (route.request().method() === "GET") return route.fallback();
    if (route.request().url().endsWith("/layout")) {
      saves.push(route.request().postDataJSON() as Saved);
    }
    return route.fulfill({ status: 200, contentType: "application/json", body: "{}" });
  });
  let loadedAt = Date.now();
  page.on("response", (response) => {
    if (/\/api\/views\/[^/]+\/graph/.test(response.url())) loadedAt = Date.now();
  });
  await page.addInitScript((s) => window.localStorage.setItem("c4studio.edgeStyle", s), style);
  await page.setViewportSize({ width: 1500, height: 950 });
  await page.goto("/");
  const rail = page.locator(".rail--left");
  if (await rail.isVisible()) await rail.click();
  await page.getByRole("searchbox", { name: "Search files" }).fill("features/full-dsl-tour/workspace.dsl");
  await openFile(page, "features/full-dsl-tour/workspace.dsl");
  await page.getByRole("button", { name: view }).click();
  await expect(page.locator(".react-flow__node-element").first()).toBeVisible({ timeout: 20_000 });
  await fitView(page);
  // A view can load twice as its file opens. The second load animates every
  // box for 320 ms, to where it already is, so nothing is seen to move; but
  // a box moved meanwhile is put back by the next frame.
  await expect.poll(() => Date.now() - loadedAt, { intervals: [100] }).toBeGreaterThan(800);
  return saves;
}

// React Flow adds to a selection with Cmd where the user agent says Mac and
// with Ctrl elsewhere, and Ctrl+click is a right-click on a real Mac. Saying
// Mac makes Cmd the key whatever machine this runs on.
test.use({
  actionTimeout: 4000,
  userAgent:
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36",
});

const CONTAINERS = /^Delivery Platform – Containers/;
const LANDSCAPE = /^NorthWind – System Landscape/;

const boxes = (page: Page) => page.locator(".react-flow__node-element");

/** The first `count` of `targets` that nothing covers: the toolbar, with the
    row it grows for a selection, the minimap and other boxes all sit over
    some of a large view. */
async function reachable(targets: Locator, count: number): Promise<Locator[]> {
  const free = await targets.evaluateAll((els) =>
    els.flatMap((el, i) => {
      const b = el.getBoundingClientRect();
      return b.y > 200 &&
        el.contains(document.elementFromPoint(b.x + b.width / 2, b.y + b.height / 2))
        ? [i]
        : [];
    }),
  );
  expect(free.length).toBeGreaterThanOrEqual(count);
  return free.slice(0, count).map((i) => targets.nth(i));
}

/** The zoom, to turn screen distances into diagram ones. */
const zoomOf = (page: Page) =>
  page
    .locator(".react-flow__viewport")
    .evaluate((el) => new DOMMatrix(getComputedStyle(el).transform).a);

async function centre(target: Locator): Promise<[number, number]> {
  const box = await target.boundingBox();
  if (!box) throw new Error("nothing to point at");
  return [box.x + box.width / 2, box.y + box.height / 2];
}

async function drag(page: Page, target: Locator, dx: number, dy: number): Promise<void> {
  const [x, y] = await centre(target);
  await page.mouse.move(x, y);
  // Hovering a line lifts it above the others, which draws its handles and
  // label anew: a press in the same instant takes hold of the old ones.
  await page.waitForTimeout(150);
  await page.mouse.down();
  await page.mouse.move(x + dx, y + dy, { steps: 6 });
  await page.mouse.up();
}

const idOf = async (target: Locator) => (await target.getAttribute("data-id")) ?? "";

/** The next save after `before` of them, once it has arrived. */
async function saved(saves: Saved[], before: number): Promise<Saved> {
  await expect.poll(() => saves.length).toBeGreaterThan(before);
  return saves[saves.length - 1];
}

/** Select these boxes, and only these. */
async function select(page: Page, targets: Locator[]): Promise<void> {
  await targets[0].click();
  await page.keyboard.down("Meta");
  for (const target of targets.slice(1)) await target.click();
  await page.keyboard.up("Meta");
  await expect(page.locator(".react-flow__node.selected")).toHaveCount(targets.length);
}

/** Where a box is drawn, in diagram units. */
const drawnAt = (box: Locator) =>
  box.evaluate((el) => {
    const { m41, m42 } = new DOMMatrix(getComputedStyle(el).transform);
    return [m41, m42];
  });

/** Wait for a box to be drawn at a place. A nudge lands on whole pixels, so
    the first may round a little; and it is saved before it is painted. */
async function expectAt(box: Locator, x: number, y: number, why: string): Promise<void> {
  await expect
    .poll(
      async () => {
        const [atX, atY] = await drawnAt(box);
        return Math.max(Math.abs(atX - x), Math.abs(atY - y));
      },
      { message: why },
    )
    .toBeLessThanOrEqual(0.5);
}

for (const focused of [true, false]) {
  const name = focused ? "a box that has the focus" : "a selection without the focus";
  test(`arrow keys nudge ${name}, further with Shift`, async ({ page }) => {
    const saves = await open(page, LANDSCAPE);
    const [box] = await reachable(boxes(page), 1);
    const id = await idOf(box);
    await box.click();
    // React Flow has arrow keys of its own for a focused box (PP-357).
    if (focused) await expect(box).toBeFocused();
    else await page.evaluate(() => (document.activeElement as HTMLElement | null)?.blur());
    const [x, y] = await drawnAt(box);
    const nudged: [string, number, number][] = [
      ["ArrowRight", x + 1, y],
      ["Shift+ArrowDown", x + 1, y + 10],
      ["ArrowLeft", x, y + 10],
      ["Shift+ArrowUp", x, y],
    ];
    for (const [i, [key, left, top]] of nudged.entries()) {
      await page.keyboard.press(key);
      await saved(saves, i);
      await expectAt(box, left, top, key);
    }
    // What is saved moved as the box did, and nothing else moved.
    expect(saves).toHaveLength(4);
    const [one, two, three] = saves;
    expect(two.positions[id]).toEqual([one.positions[id][0], one.positions[id][1] + 10]);
    expect(three.positions[id]).toEqual([two.positions[id][0] - 1, two.positions[id][1]]);
    const others = ({ positions }: Saved) =>
      Object.entries(positions).filter(([key]) => key !== id);
    expect(others(three)).toEqual(others(one));
  });
}

test("a nudge is announced, and other keys still work on a focused box", async ({ page }) => {
  const saves = await open(page, LANDSCAPE);
  const [box] = await reachable(boxes(page), 1);
  // Enter selects the focused box, Escape lets it go: React Flow's keys.
  await box.focus();
  await page.keyboard.press("Enter");
  await expect(box).toHaveClass(/selected/);
  await page.keyboard.press("ArrowRight");
  await saved(saves, 0);
  await expect(page.locator('[id^="react-flow__aria-live"]')).toHaveText(
    /^Moved selected node right\. New position, x: -?\d+, y: -?\d+$/,
  );
  // An arrow with another modifier is not a nudge, so nothing may move.
  await page.waitForTimeout(100);
  const before = await drawnAt(box);
  await page.keyboard.press("Alt+ArrowRight");
  await page.keyboard.press("Control+ArrowRight");
  await page.waitForTimeout(100);
  expect(await drawnAt(box)).toEqual(before);
  await page.keyboard.press("Escape");
  await expect(box).not.toHaveClass(/selected/);
  expect(saves).toHaveLength(1);
});

test("arrow keys nudge a dragged selection together", async ({ page }) => {
  const saves = await open(page, LANDSCAPE);
  await page.keyboard.press("v");
  await page.mouse.move(330, 170);
  await page.mouse.down();
  await page.mouse.move(1440, 930, { steps: 8 });
  await page.mouse.up();
  // The frame React Flow draws round them takes the focus.
  await expect(page.locator(".react-flow__nodesselection-rect")).toBeFocused();
  const box = page.locator(".react-flow__node.selected").first();
  const [x, y] = await drawnAt(box);
  await page.keyboard.press("ArrowRight");
  await saved(saves, 0);
  await expectAt(box, x + 1, y, "ArrowRight");
});

test("selected boxes line up, inside a boundary too", async ({ page }) => {
  const saves = await open(page, CONTAINERS);
  const targets = await reachable(boxes(page), 3);
  const ids = await Promise.all(targets.map(idOf));
  await select(page, targets);
  await expect(page.getByText("3 selected")).toBeVisible();
  await page.getByRole("button", { name: "Align left edges" }).click();
  const left = await saved(saves, 0);
  expect(new Set(ids.map((id) => left.positions[id][0])).size).toBe(1);
  // Saved where it is drawn: absolute, whatever boundary each sits in.
  const drawn = await Promise.all(targets.map(async (t) => (await t.boundingBox())?.x ?? 0));
  for (const x of drawn) expect(Math.abs(x - drawn[0])).toBeLessThan(1);

  await page.getByRole("button", { name: "Align top edges" }).click();
  const top = await saved(saves, 1);
  expect(new Set(ids.map((id) => top.positions[id][1])).size).toBe(1);
});

test("selected boxes are spaced evenly", async ({ page }) => {
  const saves = await open(page, LANDSCAPE);
  const targets = await reachable(boxes(page), 3);
  await select(page, targets);
  await page.getByRole("button", { name: "Space evenly across" }).click();
  await saved(saves, 0);
  const drawn = (await Promise.all(targets.map((t) => t.boundingBox())))
    .map((b) => b ?? { x: 0, width: 0 })
    .sort((a, b) => a.x - b.x);
  const gaps = drawn.slice(1).map((b, i) => b.x - (drawn[i].x + drawn[i].width));
  expect(Math.abs(gaps[0] - gaps[1])).toBeLessThan(1.5);
});

test("a snapped drag lands on the grid", async ({ page }) => {
  const saves = await open(page, LANDSCAPE);
  // Snapping is within the parent, so a box in no group shows it plainly.
  const graph = await page.request.get("/api/views/NetworkLandscape/graph");
  const { nodes } = (await graph.json()) as {
    nodes: { id: string; parentId?: string; data: { kind: string } }[];
  };
  const id = nodes.find((n) => !n.parentId && n.data.kind !== "boundary")?.id ?? "";
  const box = page.locator(`.react-flow__node[data-id="${id}"]`);
  await page.keyboard.press("g");
  await drag(page, box, 53, 41);
  const { positions } = await saved(saves, 0);
  expect(positions[id].map((v) => Math.abs(v % 16))).toEqual([0, 0]);
});

test("select mode draws a selection box; pan mode moves the canvas", async ({ page }) => {
  await open(page, LANDSCAPE);
  const viewport = page.locator(".react-flow__viewport");
  const across = async () => {
    await page.mouse.move(330, 170);
    await page.mouse.down();
    await page.mouse.move(1440, 930, { steps: 8 });
    await page.mouse.up();
  };
  const still = await viewport.getAttribute("style");
  await page.keyboard.press("v");
  await across();
  await expect(page.locator(".react-flow__node.selected")).not.toHaveCount(0);
  expect(await viewport.getAttribute("style")).toBe(still);

  await page.keyboard.press("v");
  await page.mouse.click(1440, 300);
  await expect(page.locator(".react-flow__node.selected")).toHaveCount(0);
  await across();
  expect(await viewport.getAttribute("style")).not.toBe(still);
});

/** A point on a line where the line itself is what the mouse meets. */
async function onLine(page: Page): Promise<[number, number]> {
  const at = await page.evaluate(() => {
    for (const path of document.querySelectorAll<SVGPathElement>(".react-flow__edge-path")) {
      const matrix = path.getScreenCTM();
      if (!matrix) continue;
      for (const f of [0.5, 0.35, 0.65, 0.25, 0.75]) {
        const p = path.getPointAtLength(path.getTotalLength() * f).matrixTransform(matrix);
        const hit = document.elementFromPoint(p.x, p.y)?.closest(".react-flow__edge");
        if (p.y > 130 && hit && hit === path.closest(".react-flow__edge")) return [p.x, p.y];
      }
    }
    return null;
  });
  if (!at) throw new Error("no line can be reached");
  return at as [number, number];
}

test("a line takes a bend, which can be moved, removed and straightened", async ({ page }) => {
  const saves = await open(page, CONTAINERS, "straight");
  const bends = page.locator(".edge-waypoint");
  const menu = (name: string) => page.getByRole("menuitem", { name });

  await page.mouse.click(...(await onLine(page)), { button: "right" });
  await menu("Add bend point here").click();
  const added = await saved(saves, 0);
  // Lines the layout engine routed have corners of their own.
  const bent = ({ waypoints, routing }: Saved) =>
    Object.keys(waypoints ?? {}).filter((id) => !routing?.[id]);
  const [line] = bent(added);
  expect(bent(added)).toHaveLength(1);
  expect(added.waypoints?.[line]).toHaveLength(1);

  const zoom = await zoomOf(page);
  await drag(page, bends.first(), 40, -30);
  const moved = await saved(saves, 1);
  const [from, to] = [added.waypoints![line][0], moved.waypoints![line][0]];
  expect(Math.abs(to[0] - from[0] - 40 / zoom)).toBeLessThan(3);
  expect(Math.abs(to[1] - from[1] + 30 / zoom)).toBeLessThan(3);

  await bends.first().click({ button: "right" });
  await menu("Remove bend point").click();
  expect((await saved(saves, 2)).waypoints?.[line]).toBeUndefined();
  await expect(bends).toHaveCount(0);

  await page.mouse.click(...(await onLine(page)), { button: "right" });
  await menu("Add bend point here").click();
  const again = await saved(saves, 3);
  expect(bent(again)).toHaveLength(1);
  // The menu also opens on a bend, where it straightens the whole line.
  await bends.first().click({ button: "right" });
  await menu("Straighten relationship").click();
  expect(bent(await saved(saves, 4))).toEqual([]);
});

test("a dragged label is saved with its line, on the view it was dragged in", async ({ page }) => {
  const saves = await open(page, LANDSCAPE);
  // Another view first: the save must be for the one on screen now.
  await page.getByRole("button", { name: CONTAINERS }).click();
  await expect(page.locator(".diagram-title")).toHaveText(/Containers/);
  await fitView(page);
  const urls: string[] = [];
  page.on("request", (r) => {
    if (r.method() === "PUT" && r.url().endsWith("/layout")) urls.push(r.url());
  });
  const [label] = await reachable(page.locator(".edge-label--draggable"), 1);
  const count = saves.length;
  const zoom = await zoomOf(page);
  await drag(page, label, 30, 20);
  const first = (await saved(saves, count)).labels ?? {};
  await drag(page, label, -15, 10);
  const second = (await saved(saves, count + 1)).labels ?? {};
  // The layout engine places some labels itself, so compare the two saves.
  const changed = Object.keys(second).filter((id) => `${first[id]}` !== `${second[id]}`);
  expect(changed).toHaveLength(1);
  const [was, now] = [first[changed[0]], second[changed[0]]];
  expect(Math.abs(now[0] - was[0] + 15 / zoom)).toBeLessThan(3);
  expect(Math.abs(now[1] - was[1] - 10 / zoom)).toBeLessThan(3);
  expect(urls.every((url) => url.includes("/PlatformContainers/"))).toBe(true);
});

test("a dynamic view is stepped through and played", async ({ page }) => {
  await open(page, /^Dynamic – Booking a pickup/);
  const player = page.locator(".anim-controls");
  const at = player.locator(".anim-controls__step");
  const press = (name: string) => player.getByRole("button", { name, exact: true }).click();
  const waiting = page.locator(".react-flow__node.anim-future");
  await expect(at).toHaveText("All steps");
  await expect(waiting).toHaveCount(0);

  await press("▶");
  await expect(at).toHaveText(/^Step 1\/\d+$/);
  const atFirst = await waiting.count();
  expect(atFirst).toBeGreaterThan(0);
  await press("▶");
  await expect(at).toHaveText(/^Step 2\//);
  await press("◀");
  await expect(at).toHaveText(/^Step 1\//);
  await expect(waiting).toHaveCount(atFirst);

  await press("Play");
  await expect(at).toHaveText(/^Step 2\//, { timeout: 4_000 });
  await press("Pause");
  await page.waitForTimeout(1_700);
  await expect(at).toHaveText(/^Step 2\//);
  await press("All");
  await expect(at).toHaveText("All steps");
  await expect(waiting).toHaveCount(0);

  // Another view starts from the beginning.
  await press("▶");
  await page.getByRole("button", { name: LANDSCAPE }).click();
  await expect(player).toHaveCount(0);
  await page.getByRole("button", { name: /^Dynamic – Booking a pickup/ }).click();
  await expect(at).toHaveText("All steps");
});
