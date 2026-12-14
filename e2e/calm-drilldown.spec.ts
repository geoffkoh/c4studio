import { expect, test } from "@playwright/test";

import { CALM_URL } from "../playwright.config";

/**
 * A CALM node's detailed architecture (PP-293): the details card opens
 * the file it names in place of the architecture, and the top bar goes
 * back up. In `calm-3.json`, the CALM Hub API names
 * `calm-hub-detail.architecture.json`, beside it.
 */
test("a detailed architecture opens from the card, and the top bar goes back", async ({
  page,
}) => {
  await page.route(/\/api\/views\/[^/]+\/(expansion|layout|line-style)$/, async (route) => {
    if (route.request().method() === "GET") return route.fallback();
    return route.fulfill({ status: 200, contentType: "application/json", body: "{}" });
  });
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto(CALM_URL);
  const rail = page.locator(".rail--left");
  if (await rail.isVisible()) await rail.click();
  await page.getByRole("searchbox", { name: "Search files" }).fill("calm-3.json");
  await page.getByRole("button", { name: /calm-3\.json/ }).click();
  await page.getByRole("button", { name: /CALM Hub System - Containers/ }).click();
  const hub = page.locator(".react-flow__node-element", { hasText: "CALM Hub API" });
  await expect(hub).toBeVisible({ timeout: 20_000 });

  await page.getByRole("button", { name: "Details" }).click();
  await hub.locator(".node__label").click();
  const card = page.locator(".diagram-details");
  await expect(card.getByText("Detailed architecture")).toBeVisible();
  await card.getByRole("button", { name: "Open calm-hub-detail.architecture.json" }).click();

  const back = page.locator(".topbar__back");
  await expect(back).toHaveText("← calm-3.json");
  await expect(page.locator(".topbar")).toContainText("calm-hub-detail");
  await expect(page.getByRole("button", { name: /CALM Hub System - Containers/ })).toHaveCount(0);

  await back.click();
  await expect(page.getByRole("button", { name: /CALM Hub System - Containers/ })).toBeVisible();
  await expect(back).toHaveCount(0);
});
