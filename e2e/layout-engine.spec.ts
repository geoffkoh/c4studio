import { expect, test, type Page } from "@playwright/test";

/**
 * The Reset layout menu re-runs auto-layout with either engine (PP-277).
 * ELK is not in the SPA bundle: picking it fetches the one copy the
 * package ships from `/api/vendor/elk.bundled.js`, and a failure to load
 * it would quietly fall back to dagre — which is what this guards.
 */
test("Reset layout re-runs the view with ELK, and back with dagre", async ({ page }) => {
  // Nothing reaches a sample's sidecar: saves and resets are answered here.
  await page.route("**/api/views/*/layout", (route) =>
    route.fulfill({ json: { ok: true } }),
  );
  const fallbacks: string[] = [];
  page.on("console", (message) => {
    if (message.text().includes("using dagre")) fallbacks.push(message.text());
  });

  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/");
  const rail = page.locator(".rail--left");
  if (await rail.isVisible()) await rail.click();
  await page.getByRole("searchbox", { name: "Search files" }).fill("network_security.dsl");
  await page.getByRole("button", { name: "network_security.dsl", exact: true }).click();
  await page.getByRole("button", { name: /every firewall rule and proxy route/ }).first().click();
  await expect(page.locator(".react-flow__node-element").first()).toBeVisible();

  const dagre = await positions(page);

  const elkLoaded = page.waitForResponse(
    (response) => response.url().endsWith("/api/vendor/elk.bundled.js") && response.ok(),
  );
  await page.getByRole("button", { name: "Reset layout" }).click();
  await page.getByRole("button", { name: "With ELK" }).click();
  await elkLoaded;
  await expect.poll(() => positions(page)).not.toEqual(dagre);

  // The view's own engine is marked, and brings its layout back.
  await page.getByRole("button", { name: "Reset layout" }).click();
  await page.getByRole("button", { name: "With dagre (this view's)" }).click();
  await expect.poll(() => positions(page)).toEqual(dagre);

  expect(fallbacks).toEqual([]);
});

/** Each element's box on screen, keyed by its node id. */
async function positions(page: Page): Promise<Record<string, string>> {
  return page.locator(".react-flow__node-element").evaluateAll((nodes) =>
    Object.fromEntries(
      nodes.map((node) => [
        node.getAttribute("data-id") ?? "",
        (node as HTMLElement).style.transform,
      ]),
    ),
  );
}
