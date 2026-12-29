import { expect, test } from "@playwright/test";

import { openFile } from "./helpers";

/**
 * The model check in the Studio (PP-282): what `c4 lint` and the
 * workspace's schema find is listed in the sidebar, each finding a link to
 * the element's definition, and every failing element is marked on the
 * diagram — the worst severity wins, and the mark never reaches an export.
 *
 * The check is answered here, so the sample stays the clean model CI lints.
 */
test("failing elements are marked on the diagram and listed in the sidebar", async ({
  page,
}) => {
  await page.route("**/api/checks", (route) =>
    route.fulfill({
      json: {
        token: "test",
        schema: "features/network-security/network-security.schema.json",
        schemaError: null,
        configError: null,
        findings: [
          {
            path: "features/network-security/workspace.dsl",
            line: 121,
            column: null,
            endColumn: null,
            severity: "error",
            code: "schema:firewall-policy",
            message: "infrastructureNode 'Core Firewall': no property 'fw.ruleset' (firewall-policy)",
            elementId: "coreFw",
          },
          {
            path: "features/network-security/workspace.dsl",
            line: 121,
            column: null,
            endColumn: null,
            severity: "warning",
            code: "schema:namespace-fw",
            message: "infrastructureNode 'Core Firewall': 'fw.rulset' is not a known fw.* property",
            elementId: "coreFw",
          },
          {
            path: "features/network-security/workspace.dsl",
            line: 166,
            column: null,
            endColumn: null,
            severity: "warning",
            code: "schema:listener-port",
            message: "containerInstance 'Claims Database': property 'net.port' is 'postgres'",
            elementId: "dbInstance",
          },
        ],
      },
    }),
  );
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/");
  const rail = page.locator(".rail--left");
  if (await rail.isVisible()) await rail.click();
  await page.getByRole("searchbox", { name: "Search files" }).fill("features/network-security/workspace.dsl");
  await openFile(page, "features/network-security/workspace.dsl");
  await page.getByRole("button", { name: /every firewall rule and proxy route/ }).first().click();
  await expect(page.locator(".react-flow__node-element").first()).toBeVisible();

  // Marked where they are; an error and a warning on one box show as an error.
  const coreFw = page.locator('.react-flow__node[data-id="coreFw"]');
  await expect(coreFw.locator(".model-finding--error")).toBeVisible();
  await expect(coreFw.locator(".model-finding")).toHaveAttribute(
    "title",
    /2 model checks failed\n• .*fw\.ruleset.*\n• .*fw\.rulset/,
  );
  const db = page.locator('.react-flow__node[data-id="dbInstance"]');
  await expect(db.locator(".model-finding--warning")).toBeVisible();
  await expect(page.locator('.react-flow__node[data-id="edgeFw"] .model-finding')).toHaveCount(0);
  // A check result is about the model, not part of the picture.
  for (const mark of await page.locator(".model-finding, .model-finding__ring").all()) {
    await expect(mark).toHaveClass(/export-hidden/);
  }

  // Listed in the sidebar, open because there is an error.
  const panel = page.locator(".model-checks");
  await expect(panel.locator("summary")).toHaveText("3 model checks failed (1 error)");
  await expect(panel).toHaveAttribute("open", "");
  await expect(panel).toContainText("features/network-security/network-security.schema.json");

  // A finding opens the editor at the element's definition.
  await panel.getByRole("button", { name: /Claims Database/ }).click();
  await expect(page.locator(".cm-editor")).toBeVisible();
});
