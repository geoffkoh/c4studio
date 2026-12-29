import { readFile } from "node:fs/promises";

import { expect, test, type Page } from "@playwright/test";

import { edgeGeometry, LINE_STYLES } from "../packages/diagram-core/src/edgePath";
import { endRect, nodeEnd, outlineOf } from "../packages/diagram-core/src/outlines";
import { nodeDrawnBox, nodeWidth } from "../packages/diagram-core/src/nodeMetrics";
import type { GraphPayload } from "../packages/diagram-core/src/svg";

import { NOTATION_URL } from "../playwright.config";
import { openFile, settled } from "./helpers";

/**
 * The house-notation features (PP-362 on), on the sample that uses them all.
 *
 * What is drawn comes from one description both renderers share, so these
 * check that the Studio puts it on the page, in the right place and at the
 * right size, rather than comparing two implementations.
 */
const SAMPLE = "workspace.dsl";
const CALM_SAMPLE = "payments-hub.architecture.json";

async function open(
  page: Page,
  key: string,
  { file = SAMPLE } = {},
): Promise<GraphPayload> {
  // Layout and expansion are per-user state on disk; answered here.
  await page.route(/\/api\/views\/[^/]+\/(expansion|layout|line-style)$/, (route) =>
    route.request().method() === "GET"
      ? route.fallback()
      : route.fulfill({ status: 200, contentType: "application/json", body: "{}" }),
  );
  await page.setViewportSize({ width: 1600, height: 1000 });
  await page.goto(NOTATION_URL);
  const rail = page.locator(".rail--left");
  if (await rail.isVisible()) await rail.click();
  await page.getByRole("searchbox", { name: "Search files" }).fill(file);
  await openFile(page, file);
  const views = (await (await page.request.get(new URL("/api/views", page.url()).href)).json()) as {
    key: string;
    title: string;
    type: string;
  }[];
  const view = views.find((v) => v.key === key)!;
  await page.getByRole("button", { name: `${view.title} ${view.type}`, exact: true }).first().click();
  await expect(page.locator(".diagram-title")).toHaveText(view.title);
  await settled(page);
  return (await (await page.request.get(new URL(`/api/views/${key}/graph`, page.url()).href)).json()) as GraphPayload;
}

test.afterEach(async ({ page }) => {
  await page.unrouteAll({ behavior: "ignoreErrors" });
});

/** A node's box in diagram units, whatever the zoom. */
async function sizeOf(page: Page, id: string) {
  return page.evaluate((nodeId) => {
    const viewport = document.querySelector(".react-flow__viewport") as HTMLElement;
    const zoom = new DOMMatrix(getComputedStyle(viewport).transform).a;
    const node = document.querySelector(`.react-flow__node[data-id="${nodeId}"]`)!;
    const box = node.getBoundingClientRect();
    return { width: box.width / zoom, height: box.height / zoom };
  }, id);
}

const node = (page: Page, id: string) => page.locator(`.react-flow__node[data-id="${id}"]`);

test("a fractional outline is drawn at its width, not cut to a whole pixel", async ({ page }) => {
  const payload = await open(page, "Context");
  const shape = node(page, "core").locator(".node__shape > rect");
  await expect(shape).toHaveAttribute("stroke-width", "1.5");
  await expect(shape).toHaveAttribute("stroke", "#2443aa");
  // The box is still the size `c4 render` gives it. macOS only: elsewhere
  // the browser's font breaks lines in other places than the metrics.
  if (process.platform === "darwin") {
    for (const element of payload.nodes.filter((n) => n.data.kind !== "boundary")) {
      const measured = await sizeOf(page, element.id);
      expect(Math.abs(measured.height - nodeDrawnBox(element.data).height), element.data.label).toBeLessThan(0.1);
    }
  }
});

test("a line has its fractional width", async ({ page }) => {
  await open(page, "Context");
  const widths = await page
    .locator(".react-flow__edge-path")
    .evaluateAll((paths) => paths.map((p) => (p as SVGPathElement).style.strokeWidth));
  expect(widths.sort()).toEqual(["1.5", "3", "3", "3", "3"]);
});

test("a boundary has its tint, its outline and its label at the top", async ({ page }) => {
  await open(page, "Containers");
  const hub = page.locator('.boundary__shape[data-boundary="hub"]');
  const box = hub.locator("> rect");
  await expect(box).toHaveAttribute("fill", "#93abee");
  await expect(box).toHaveAttribute("fill-opacity", "0.16");
  await expect(box).toHaveAttribute("stroke-width", "4");
  // The words are over the lines, in the node (PP-397).
  await expect(node(page, "hub").locator(".boundary__title text")).toHaveText([
    "Payments hub",
    "[Software System] Accepts, checks and routes every payment.",
  ]);
  // Nothing inside covers the label.
  const bottom = await node(page, "hub")
    .locator(".boundary__title text")
    .last()
    .evaluate((el) => el.getBoundingClientRect().bottom);
  const tops = await page
    .locator('.react-flow__node:not([data-id="hub"]):not(.react-flow__node-chrome)')
    .evaluateAll((els) => els.map((el) => el.getBoundingClientRect().top));
  const left = (await hub.boundingBox())!;
  expect(Math.min(...tops.filter((t) => t > left.y))).toBeGreaterThan(bottom);
});

test("a deployment node tagged Zone is drawn as a tabbed zone", async ({ page }) => {
  await open(page, "Deployment");
  const zone = page.locator(".boundary__title", { hasText: "PAYMENTS ACCOUNT" });
  await expect(zone).toHaveCount(1);
  const box = page.locator('.boundary__shape > rect[stroke-width="1"]');
  await expect(box).toHaveCount(1);
  await expect(zone.locator("path")).toHaveAttribute("fill", "#e5e7eb");
  await expect(zone.locator("text").first()).toHaveText("PAYMENTS ACCOUNT");
  // The name fits its tab, in the browser's own font.
  const [tab, name] = await Promise.all([
    zone.locator("path").boundingBox(),
    zone.locator("text").first().boundingBox(),
  ]);
  expect(name!.x).toBeGreaterThan(tab!.x);
  expect(name!.x + name!.width).toBeLessThan(tab!.x + tab!.width);
});

test("a boundary's title is over the lines, on the colour it had there", async ({ page }) => {
  await open(page, "Deployment");
  // A title at the bottom; its line leaves through the words (PP-397).
  const title = page.locator(".boundary__label", { hasText: "Application cluster" });
  // The machine's grey, over the zone's it is in: opaque, so no line shows.
  await expect(title).toHaveCSS("background-color", /^rgb\(/);
  const plate = await title.evaluate((el) => {
    const shown = getComputedStyle(el).backgroundColor.match(/\d+/g)!.map(Number);
    const lines = document.querySelector(".react-flow__edges")!;
    const node = el.closest(".react-flow__nodes")!;
    return {
      shown,
      above: Boolean(lines.compareDocumentPosition(node) & Node.DOCUMENT_POSITION_FOLLOWING),
    };
  });
  expect(plate.above).toBe(true);
  expect(Math.min(...plate.shown)).toBeGreaterThan(200);
});

test("a boundary's fill never covers the lines inside it", async ({ page }) => {
  await open(page, "Containers");
  const z = (selector: string) =>
    page
      .locator(selector)
      .evaluateAll((els) => els.map((el) => Number(getComputedStyle(el).zIndex) || 0));
  const below = async () =>
    Math.max(...(await z(".boundary__shape"))) < Math.min(...(await z(".react-flow__edges")));
  expect(await below()).toBe(true);
  // A group inside the hub is painted over it, not under.
  const depth = async (id: string) => (await z(`.boundary__shape[data-boundary="${id}"]`))[0];
  const groups = await page
    .locator('.boundary__shape:not([data-boundary="hub"])')
    .evaluateAll((els) => els.map((el) => el.getAttribute("data-boundary")!));
  expect(groups).toHaveLength(2);
  for (const id of groups) expect(await depth(id)).toBeGreaterThan(await depth("hub"));
  // Selecting one raises its node, never its fill.
  await node(page, "hub").locator(".boundary__label").click();
  expect(await below()).toBe(true);
  // And the box is where the node is.
  const [box, drawn] = [
    (await node(page, "hub").boundingBox())!,
    (await page.locator('.boundary__shape[data-boundary="hub"]').boundingBox())!,
  ];
  for (const side of ["x", "y", "width", "height"] as const) {
    expect(Math.abs(box[side] - drawn[side])).toBeLessThan(0.5);
  }
});

test("a styled boundary fades with everything else a perspective leaves out", async ({ page }) => {
  // The sample has no perspectives: answer the view with one on a single box.
  await page.route(/\/api\/views\/Containers\/graph/, async (route) => {
    const response = await route.fetch();
    const body = await response.json();
    body.perspectives = ["Security"];
    body.nodes.find((n: { data: { label: string } }) => n.data.label === "Payment router")!.data.perspectives = [
      { name: "Security", description: "Checked", value: "High" },
    ];
    await route.fulfill({ response, json: body });
  });
  await open(page, "Containers");
  const box = page.locator('.boundary__shape[data-boundary="hub"]');
  await expect(box).toHaveCSS("opacity", "1");
  await page.locator("#perspective-picker").selectOption("Security");
  await expect(box).toHaveCSS("opacity", "0.1");
});

test("a line ends in the head its style names", async ({ page }) => {
  await open(page, "Traceability");
  const heads = await page.locator(".react-flow__edge").evaluateAll((edges) =>
    edges.map((edge) => {
      const end = edge.querySelector(".react-flow__edge-path")!.getAttribute("marker-end");
      const id = end ? /#([^)"']+)/.exec(end)![1] : null;
      // The marker a line names has to be on the page, or it draws nothing.
      const marker = id ? document.getElementById(id) : null;
      return id ? `${id.split("-")[1]}:${marker?.querySelector("path")?.getAttribute("fill")}` : "none";
    }),
  );
  expect(heads.sort()).toEqual(["hollow:#ffffff", "hollow:#ffffff", "hollow:#ffffff", "none", "none"]);
  // The legend's rows end the same way.
  const rows = page.locator(".legend__swatch--line");
  await expect(rows).toHaveCount(2);
  await expect(rows.first().locator("path")).toHaveCount(2);
  await expect(rows.last().locator("path")).toHaveCount(1);
});

test("badges sit on the box's edge, cost it no room, and are listed in its details", async ({ page }) => {
  const payload = await open(page, "Context");
  const hub = node(page, "hub");
  const badges = hub.locator(".c4-badges");
  await expect(badges.locator("text")).toHaveText("OPN-002 +2");
  const [box, pill] = [(await hub.boundingBox())!, (await badges.locator("rect").boundingBox())!];
  expect(pill.y).toBeLessThan(box.y);
  expect(pill.x + pill.width).toBeLessThanOrEqual(box.x + box.width);
  expect(pill.x).toBeGreaterThan(box.x + box.width / 2);
  // The letters fit their pill in the browser's own fixed-width font.
  const text = (await badges.locator("text").boundingBox())!;
  expect(text.x).toBeGreaterThan(pill.x);
  expect(text.x + text.width).toBeLessThan(pill.x + pill.width);
  // Same height as `c4 render` gives it, badges or not.
  const data = payload.nodes.find((n) => n.id === "hub")!.data;
  expect(nodeDrawnBox({ ...data, marks: { ...data.marks, badges: undefined } } as typeof data).height).toBe(nodeDrawnBox(data).height);

  await hub.click({ position: { x: 20, y: 60 } });
  await page.getByRole("button", { name: "Details", exact: true }).click();
  await expect(page.locator(".details__badge")).toHaveText(["OPN-002", "ASM-008", "RSK-011"]);
  // One kind of record has a colour of its own, here and on the box.
  await expect(page.locator(".details__badge").nth(1)).toHaveCSS("background-color", "rgb(232, 116, 28)");
});

test("a line's badges follow the first line of its label", async ({ page }) => {
  await open(page, "Containers");
  const label = page.locator(".edge-label", { hasText: "Sends card payments" });
  await expect(label.locator(".c4-badges text")).toHaveText("RSK-011");
  const [plate, pill] = [
    (await label.boundingBox())!,
    (await label.locator(".c4-badges rect").boundingBox())!,
  ];
  expect(pill.x).toBeGreaterThan(plate.x + plate.width / 2);
  expect(pill.x + pill.width).toBeLessThan(plate.x + plate.width);
  expect(pill.y).toBeGreaterThan(plate.y);
  expect(pill.y + pill.height).toBeLessThan(plate.y + plate.height);
});

test("glyphs sit inside the outline, clear of the name and the controls", async ({ page }) => {
  await open(page, "Containers");
  const archive = page.locator(".react-flow__node-element", { hasText: "Statement files" }).last();
  const disc = archive.locator(".c4-glyph circle").first();
  await expect(archive.locator(".c4-glyph title")).toHaveText("Interim");
  const [box, sign, name, pill] = await Promise.all([
    archive.boundingBox(),
    disc.boundingBox(),
    archive.locator(".node__label").evaluate((el) => {
      const range = document.createRange();
      range.selectNodeContents(el);
      return range.getBoundingClientRect().toJSON() as DOMRect;
    }),
    archive.locator(".c4-badges rect").boundingBox(),
  ]);
  expect(sign!.x + sign!.width).toBeLessThan(box!.x + box!.width);
  expect(sign!.y).toBeGreaterThan(box!.y);
  expect(name.right).toBeLessThan(sign!.x);
  expect(pill!.x + pill!.width).toBeLessThan(sign!.x);
  // A change sign is a square on the other side.
  const router = page.locator(".react-flow__node-element", { hasText: "Payment router" }).last();
  await expect(router.locator(".c4-glyph rect")).toHaveCount(1);
  const [square, whole] = [
    (await router.locator(".c4-glyph rect").boundingBox())!,
    (await router.boundingBox())!,
  ];
  expect(square.x + square.width).toBeLessThan(whole.x + whole.width / 2);
});

/** Shapes `c4studio.shape` adds; each is held to the same promises. */
const OWN_SHAPES = ["Pill", "Chevron", "Document", "Parallelogram", "Card", "Node"];

test("a shape of our own is the size c4 render draws it", async ({ page }) => {
  await open(page, "Traceability");
  const graph = await (await page.request.get(`${NOTATION_URL}api/views/Traceability/graph`)).json();
  const own = graph.nodes.filter((n: { data: { shape?: string } }) =>
    OWN_SHAPES.includes(n.data.shape ?? ""),
  );
  expect(own.length).toBeGreaterThan(0);
  for (const { id, data } of own) {
    await expect(node(page, id).locator(".node__shape path").first()).toBeVisible();
    const drawn = await sizeOf(page, id);
    expect(Math.abs(drawn.width - nodeWidth(data)), data.label).toBeLessThan(0.1);
    if (process.platform !== "darwin") continue; // the glyph table is the macOS font
    expect(Math.abs(drawn.height - nodeDrawnBox(data).height), data.label).toBeLessThan(0.1);
  }
});

for (const shape of OWN_SHAPES) {
  test(`a line ends on a ${shape}'s outline, whatever its style`, () => {
    const box = { x: 300, y: 200, width: 220, height: 90 };
    const outline = outlineOf(shape)!;
    const target = endRect(box, shape);
    // From every side, and well off centre, where a round end is furthest in.
    const places = [[0, 0], [0, 230], [0, 420], [330, 0], [640, 160], [640, 420], [400, 500]];
    for (const [x, y] of places) {
      const source = { x, y, width: 200, height: 80 };
      for (const lineStyle of LINE_STYLES) {
        for (const curveOffset of [0, 48]) {
          const { path } = edgeGeometry({ source, target, lineStyle, curveOffset });
          const [ex, ey] = path.match(/-?[\d.]+/g)!.slice(-2).map(Number);
          const [dx, dy] = [ex - box.x, ey - box.y];
          // On the outline: some side's gap is exactly how far in it is.
          const off = Math.min(
            Math.abs(dx - outline.gap("left", dy, box)),
            Math.abs(box.width - dx - outline.gap("right", dy, box)),
            Math.abs(dy - outline.gap("top", dx, box)),
            Math.abs(box.height - dy - outline.gap("bottom", dx, box)),
          );
          expect(off, `${lineStyle} ${curveOffset} from ${x},${y}: ${path}`).toBeLessThan(0.3);
        }
      }
    }
  });
}

test("an event is a circle of its style's size, with its name under it", async ({ page }) => {
  const payload = await open(page, "Process");
  const event = payload.nodes.find((n) => n.data.label === "Payment arrives")!;
  const [circle, name] = await Promise.all([
    node(page, event.id).locator(".node__shape").boundingBox(),
    node(page, event.id).locator(".node__label").boundingBox(),
  ]);
  const whole = (await node(page, event.id).boundingBox())!;
  const drawn = await sizeOf(page, event.id);
  const zoom = whole.width / drawn.width;
  expect(circle!.width / zoom).toBeCloseTo(40, 0);
  expect(circle!.height / zoom).toBeCloseTo(40, 0);
  expect(circle!.x + circle!.width / 2).toBeCloseTo(name!.x + name!.width / 2, 0);
  expect(name!.y).toBeGreaterThan(circle!.y + circle!.height);
  if (process.platform === "darwin") {
    expect(Math.abs(drawn.height - nodeDrawnBox(event.data).height)).toBeLessThan(0.1);
  }
  // Its line leaves the circle, not the wider box round the name.
  const at = nodeEnd({ x: 0, y: 0, width: drawn.width, height: drawn.height }, event.data);
  expect([Math.round(at.x), Math.round(at.width)]).toEqual([50, 40]);
});

test("a hatch is one pattern for the whole canvas, and in an exported image", async ({ page }) => {
  await open(page, "Today");
  const old = page.locator(".react-flow__node-element", { hasText: "Payments batch" }).last();
  await expect(old.locator('.node__shape [fill="url(#c4-hatch)"]')).toHaveCount(1);
  await expect(page.locator("pattern#c4-hatch")).toHaveCount(1);
  // Inside what an export copies, or the lines would be missing from it.
  await expect(page.locator(".react-flow__viewport pattern#c4-hatch")).toHaveCount(1);
});

/** Every box with text of its own, against the height `c4 render` gives it. */
async function expectSameHeights(page: Page, viewKey: string) {
  // Another platform's font breaks lines in other places.
  if (process.platform !== "darwin") return;
  const graph = await (await page.request.get(`${NOTATION_URL}api/views/${viewKey}/graph`)).json();
  for (const { id, data } of graph.nodes.filter((n: { data: { kind: string } }) => n.data.kind !== "boundary")) {
    const { height } = await sizeOf(page, id);
    expect(Math.abs(height - nodeDrawnBox(data).height), data.label).toBeLessThan(0.15);
  }
}

test("tags take their room in the box, under the type", async ({ page }) => {
  await open(page, "Containers");
  const tags = page.locator(".node__tags");
  expect(await tags.count()).toBeGreaterThan(0);
  const box = page.locator(".react-flow__node-element", { has: page.locator(".node__tags") }).last();
  const [kind, row, desc] = await Promise.all([
    box.locator(".node__kind").boundingBox(),
    box.locator(".node__tags").boundingBox(),
    box.locator(".node__desc").boundingBox(),
  ]);
  expect(row!.y).toBeGreaterThanOrEqual(kind!.y + kind!.height);
  expect(desc!.y).toBeGreaterThanOrEqual(row!.y + row!.height);
  await expectSameHeights(page, "Containers");
});

test("an identifier is above the name, inside the box", async ({ page }) => {
  await open(page, "Traceability");
  const box = page.locator(".react-flow__node-element", { hasText: "Same-day clearing" }).last();
  await expect(box.locator(".node__id")).toHaveText("REQ-014");
  const [id, name] = [
    (await box.locator(".node__id").boundingBox())!,
    (await box.locator(".node__label").boundingBox())!,
  ];
  expect(id.y + id.height).toBeLessThanOrEqual(name.y + 0.5);
  await expectSameHeights(page, "Traceability");
});

test("a proposed element's ring stays beside its last word", async ({ page }) => {
  await open(page, "Traceability");
  const box = page.locator(".react-flow__node-element", { hasText: "Payment event contract" }).last();
  const [ring, last, whole] = await Promise.all([
    box.locator(".node__proposed svg").boundingBox(),
    box.locator(".node__proposed").boundingBox(),
    box.boundingBox(),
  ]);
  expect(ring!.y).toBeGreaterThan(last!.y);
  expect(ring!.y + ring!.height).toBeLessThan(last!.y + last!.height);
  expect(ring!.x + ring!.width).toBeLessThan(whole!.x + whole!.width);
  await expectSameHeights(page, "Traceability");
});

test("the smaller text has the style's colour, unfaded", async ({ page }) => {
  await open(page, "Containers");
  const box = page.locator(".react-flow__node-element", { hasText: "Core banking" }).last();
  for (const part of [".node__kind", ".node__desc"]) {
    await expect(box.locator(part)).toHaveCSS("color", "rgb(47, 55, 68)");
    await expect(box.locator(part)).toHaveCSS("opacity", "1");
  }
  await expect(box.locator(".node__label")).toHaveCSS("color", "rgb(17, 24, 39)");
});

test("the initiator's dot is on its line, in its colour", async ({ page }) => {
  await open(page, "Containers");
  const dots = page.locator(".c4-initiator");
  expect(await dots.count()).toBeGreaterThan(0);
  for (const dot of await dots.all()) {
    const off = await dot.evaluate((circle) => {
      const at = new DOMPoint(
        Number(circle.getAttribute("cx")),
        Number(circle.getAttribute("cy")),
      );
      const path = circle.closest(".react-flow__edge")!.querySelector<SVGPathElement>(
        ".react-flow__edge-path",
      )!;
      const length = path.getTotalLength();
      let nearest = Infinity;
      for (let i = 0; i <= length; i += 0.5) {
        const p = path.getPointAtLength(i);
        nearest = Math.min(nearest, Math.hypot(p.x - at.x, p.y - at.y));
      }
      return { nearest, same: getComputedStyle(path).stroke === getComputedStyle(circle).fill };
    });
    expect(off.nearest).toBeLessThan(0.5);
    expect(off.same).toBe(true);
  }
});

test("a line's sign is in its label", async ({ page }) => {
  await open(page, "Containers");
  const label = page.locator(".edge-label", { hasText: "Fills daily files" });
  const [box, sign] = [
    (await label.boundingBox())!,
    (await label.locator(".c4-glyph").boundingBox())!,
  ];
  expect(sign.x).toBeGreaterThan(box.x);
  expect(sign.x + sign.width).toBeLessThan(box.x + box.width);
  expect(sign.y).toBeGreaterThanOrEqual(box.y);
  expect(sign.y + sign.height).toBeLessThanOrEqual(box.y + box.height + 0.5);
});

test("a label takes its line's colour, and the hover's while hovered", async ({ page }) => {
  await open(page, "Containers");
  const label = page.locator(".edge-label", { hasText: "Books payments" });
  await expect(label).toHaveCSS("color", "rgb(17, 24, 39)");
  await label.hover();
  await expect(label).not.toHaveCSS("color", "rgb(17, 24, 39)");
});

test("a line's number is on the line, clear of its label, and in the key", async ({ page }) => {
  await open(page, "Containers");
  const discs = page.locator(".react-flow__edge .c4-ref");
  await expect(discs).toHaveCount(2);
  const labels = await page.locator(".edge-label").all();
  for (const disc of await discs.all()) {
    const at = (await disc.boundingBox())!;
    for (const label of labels) {
      const box = (await label.boundingBox())!;
      const apart =
        at.x + at.width <= box.x ||
        box.x + box.width <= at.x ||
        at.y + at.height <= box.y ||
        box.y + box.height <= at.y;
      expect(apart).toBe(true);
    }
  }
  await expect(page.locator(".legend__ref")).toHaveCount(2);
  await expect(page.locator(".legend__notes")).toContainText("Books payments [SQL]");
  // The notes are wider than the rows, which keep their columns together.
  const spread = await page.locator(".legend__rows").evaluate((rows) => {
    const tracks = getComputedStyle(rows).gridTemplateColumns.split(" ").map(parseFloat);
    const widest = tracks.map((_, column) =>
      Math.max(
        ...[...rows.children]
          .slice(column * 6, column * 6 + 6)
          .map((row) => {
            const last = row.lastElementChild as HTMLElement;
            return last.offsetLeft + last.offsetWidth - (row as HTMLElement).offsetLeft;
          }),
      ),
    );
    return Math.max(...tracks.map((track, i) => track - widest[i]));
  });
  expect(spread).toBeLessThan(2);
});

test("a key of cues has one row per rule", async ({ page }) => {
  await open(page, "Traceability");
  const labels = await page.locator(".legend__label").allTextContents();
  expect(new Set(labels).size).toBe(labels.length);
  expect(labels).toContain("In scope");
  const heavy = page.locator(".legend__row", { hasText: "In scope" }).locator("svg rect");
  await expect(heavy).toHaveAttribute("stroke-width", "3");
  await expect(heavy).toHaveAttribute("fill", "#ffffff");
});

test("a title is filled in from properties, on the canvas and in the list", async ({ page }) => {
  await open(page, "Containers");
  await expect(page.locator(".diagram-title")).toHaveText("Payments hub: containers, by network");
  await expect(page.locator("body")).not.toContainText("${scope}");
});

/* Seeing the diagram in greyscale or with a colour-vision deficiency
   (PP-387): the canvas changes, the controls and every export do not. */

async function seeIn(page: Page, vision: string): Promise<void> {
  await page.getByRole("button", { name: "View ▾" }).click();
  await page.getByLabel("Seen in").selectOption(vision);
  await page.keyboard.press("Escape");
}

/** How far from grey the furthest pixel of the canvas is, 0 to 255. */
async function colourfulness(page: Page): Promise<number> {
  const png = (await node(page, "hub").screenshot()).toString("base64");
  return page.evaluate(async (data) => {
    const image = new Image();
    image.src = `data:image/png;base64,${data}`;
    await image.decode();
    const canvas = document.createElement("canvas");
    canvas.width = image.width;
    canvas.height = image.height;
    const context = canvas.getContext("2d")!;
    context.drawImage(image, 0, 0);
    const { data: pixels } = context.getImageData(0, 0, image.width, image.height);
    let furthest = 0;
    for (let i = 0; i < pixels.length; i += 4) {
      const [r, g, b] = [pixels[i], pixels[i + 1], pixels[i + 2]];
      furthest = Math.max(furthest, Math.max(r, g, b) - Math.min(r, g, b));
    }
    return furthest;
  }, png);
}

async function exported(page: Page): Promise<string> {
  await page.getByRole("button", { name: "Export ▾" }).click();
  const download = page.waitForEvent("download");
  await page.getByRole("button", { name: "SVG" }).click();
  return readFile(await (await download).path(), "utf-8");
}

test("greyscale takes the colour from the canvas, and the chip puts it back", async ({
  page,
}) => {
  await open(page, "Interim");
  expect(await colourfulness(page)).toBeGreaterThan(60);
  await seeIn(page, "greyscale");
  // Not 0: the canvas behind the box's round corners is not previewed, and
  // is a slightly blue grey.
  expect(await colourfulness(page)).toBeLessThan(12);
  await page.getByRole("button", { name: "Back to full colour" }).click();
  expect(await colourfulness(page)).toBeGreaterThan(60);
});

test("each colour-vision deficiency shows a different picture", async ({ page }) => {
  await open(page, "Interim");
  const box = node(page, "hub");
  const seen = new Set([(await box.screenshot()).toString("base64")]);
  for (const vision of ["protanopia", "deuteranopia", "tritanopia"]) {
    await seeIn(page, vision);
    seen.add((await box.screenshot()).toString("base64"));
  }
  expect(seen.size).toBe(4);
});

test("an export has its own colours, whatever the preview shows", async ({ page }) => {
  await open(page, "Interim");
  const before = await exported(page);
  await seeIn(page, "greyscale");
  const after = await exported(page);
  expect(before).toContain("svg");
  expect(after).not.toContain("c4-vision");
  expect(after).toBe(before);
});

test("the preview is not remembered", async ({ page }) => {
  await open(page, "Interim");
  await seeIn(page, "greyscale");
  await page.reload();
  await expect(node(page, "hub")).toBeVisible();
  await settled(page);
  expect(await colourfulness(page)).toBeGreaterThan(60);
});

/* The same notation from CALM metadata, and a zone's tab in its own colour
   (PP-388). */

test("a CALM architecture's metadata draws the same signs", async ({ page }) => {
  await open(page, "context-hub", { file: CALM_SAMPLE });
  await expect(node(page, "hub")).toContainText("OPN-002");
  await expect(node(page, "fraud")).toContainText("OPN-007");
  const seen = await node(page, "hub").evaluate((box) =>
    [...box.querySelectorAll("path, rect")].map((shape) => ({
      fill: shape.getAttribute("fill"),
      width: Number(shape.getAttribute("stroke-width")),
    })),
  );
  expect(seen).toContainEqual({ fill: "#93abee", width: 4 });
});

test("a zone's tab has the colour its style gives it", async ({ page }) => {
  await open(page, "Containers");
  const tab = page.locator('.react-flow path[fill="#e5e7eb"]').first();
  await expect(tab).toBeVisible();
  await expect(page.locator('.react-flow text', { hasText: "PAYMENTS NETWORK" }).first())
    .not.toHaveAttribute("fill", "#ffffff");
});

test("protected tags come first, and the box grows for a second row", async ({ page }) => {
  await open(page, "Containers");
  const router = page.locator(".react-flow__node-element", { hasText: "Payment router" });
  await expect(router.locator(".node__tags text")).toHaveText(["Secret", "SaaS", "on-prem"]);
  await expectSameHeights(page, "Containers");
});

test("a highlight fades the rest of the view", async ({ page }) => {
  await open(page, "Retiring");
  const faded = page.locator(".react-flow__node-element.perspective-faded");
  await expect(faded).toHaveCount(1);
  await expect(faded).toContainText("Payments hub");
  await expect(faded).toHaveCSS("opacity", "0.1");
  await expect(page.locator(".legend__label", { hasText: "Not highlighted" })).toBeVisible();
  const faint = page.locator(".react-flow__edge-path").evaluateAll(
    (paths) => paths.filter((path) => getComputedStyle(path).opacity === "0.1").length,
  );
  expect(await faint).toBe(2);
});

test("a badge's style is on the box and in its details", async ({ page }) => {
  await open(page, "Containers");
  const pill = node(page, "hub.router").locator(".c4-badges rect");
  await expect(pill).toHaveAttribute("fill", "#ffffff");
  await expect(pill).toHaveAttribute("stroke", "#e8741c");
  await page.getByRole("button", { name: "Details" }).click();
  await node(page, "hub.router").click();
  const listed = page.locator(".details__badge", { hasText: "ASM-008" });
  await expect(listed).toHaveCSS("background-color", "rgb(255, 255, 255)");
  await expect(listed).toHaveCSS("border-color", "rgb(232, 116, 28)");
});
