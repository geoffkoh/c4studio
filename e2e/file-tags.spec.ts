import { expect, test } from "@playwright/test";

/** The file list says what each file is written in (PP-393). */
test("every file that opens as a model says its language", async ({ page }) => {
  await page.route("**/api/files", (route) => {
    const json = [
      { path: "bank.dsl", kind: "workspace", format: "dsl" },
      { path: "bank.json", kind: "workspace", format: "structurizr-json" },
      { path: "bank.architecture.json", kind: "workspace", format: "calm" },
      { path: "people.dsl", kind: "fragment", format: "" },
    ];
    return route.fulfill({ json });
  });
  await page.goto("/");
  const rail = page.locator(".rail--left");
  if (await rail.isVisible()) await rail.click();
  for (const name of ["bank.dsl DSL", "bank.json JSON", "bank.architecture.json CALM", "people.dsl fragment"]) {
    await expect(page.getByRole("button", { name, exact: true })).toBeVisible();
  }
});
