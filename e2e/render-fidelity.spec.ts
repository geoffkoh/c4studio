import { expect, test, type Page } from "@playwright/test";

import { nodeDrawnBox } from "../packages/diagram-core/src/nodeMetrics";

/**
 * `c4 render` draws each box from `nodeDrawnBox`, worked out from the
 * Studio's CSS rather than measured (it runs with no DOM). So the Studio
 * is the reference: every element in these samples, measured on the
 * canvas, must be the box the arithmetic says (PP-257).
 */
// The text is wrapped from glyph widths measured in the macOS system
// font; elsewhere the browser's own font breaks lines in other places.
test.skip(process.platform !== "darwin", "the glyph table is the macOS system font");

const VIEWS: [file: string, key: string][] = [
  ["shapes_gallery.dsl", "Containers"],
  ["shapes_gallery.dsl", "Context"],
  ["line_styles.dsl", "Containers"],
  ["icons_and_groups.dsl", "Containers"],
  ["deployment_flow.dsl", "LiveDeployment"],
  ["deployment_flow.dsl", "BookARide"],
];

async function open(page: Page, file: string, key: string) {
  // Layout and expansion are per-user state on disk; answered here.
  await page.route(/\/api\/views\/[^/]+\/(expansion|layout|line-style)$/, (route) =>
    route.request().method() === "GET"
      ? route.fallback()
      : route.fulfill({ status: 200, contentType: "application/json", body: "{}" }),
  );
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/");
  const rail = page.locator(".rail--left");
  if (await rail.isVisible()) await rail.click();
  await page.getByRole("searchbox", { name: "Search files" }).fill(file);
  await page.getByRole("button", { name: file, exact: true }).click();
  // The file loads after the click; the listing is the previous one until then.
  let title = "";
  await expect
    .poll(async () => {
      const views = (await (await page.request.get("/api/views")).json()) as {
        key: string;
        title: string;
        type: string;
      }[];
      const view = Array.isArray(views) ? views.find((v) => v.key === key) : undefined;
      // The sidebar names a view by its title and type.
      title = view ? `${view.title} ${view.type}` : "";
      return title !== "" && (await page.getByRole("button", { name: title, exact: true }).count()) > 0;
    })
    .toBe(true);
  await page.getByRole("button", { name: title, exact: true }).first().click();
  await expect(page.locator(".react-flow__node-element").first()).toBeVisible({ timeout: 20_000 });
  await page.waitForLoadState("networkidle");
  const payload = await (await page.request.get(`/api/views/${key}/graph`)).json();
  return payload.nodes as { id: string; size?: unknown; data: Parameters<typeof nodeDrawnBox>[0] & { kind: string } }[];
}

for (const [file, key] of VIEWS) {
  test(`every box in ${file} ${key} is drawn as tall as the Studio draws it`, async ({ page }) => {
    const nodes = (await open(page, file, key)).filter((n) => n.data.kind !== "boundary" && !n.size);
    expect(nodes.length).toBeGreaterThan(2);
    const measured = await page.evaluate(() => {
      // To the fraction of a pixel: `offsetHeight` rounds, which would hide
      // a line-height a few hundredths out.
      const viewport = document.querySelector(".react-flow__viewport") as HTMLElement;
      const zoom = new DOMMatrix(getComputedStyle(viewport).transform).a;
      return Object.fromEntries(
        [...document.querySelectorAll<HTMLElement>(".react-flow__node-element")].map((n) => [
          n.dataset.id,
          n.getBoundingClientRect().height / zoom,
        ]),
      );
    });
    const off = nodes
      .map((n) => ({ label: n.data.label, studio: measured[n.id], render: nodeDrawnBox(n.data).height }))
      .filter((n) => n.studio === undefined || Math.abs(n.studio - n.render) > 0.1);
    expect(off).toEqual([]);
  });
}
