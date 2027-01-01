import { expect, test, type Page } from "@playwright/test";

import { CALM_URL } from "../playwright.config";

// A forwarded request still in flight when a test ends would otherwise fail
// the next one.
test.afterEach(({ page }) => page.unrouteAll({ behavior: "ignoreErrors" }));

/**
 * A FINOS CALM architecture in the Studio (PP-322): drawn, arrangeable and
 * editable as JSON, with live checks, completion, F12 and F2 (PP-323), and
 * recoloured from the card through a theme file (PP-324).
 * A file that locks itself (`c4studio.calm.readOnly`) is badged and its
 * source cannot be typed into; the server's side of that is
 * `test_calm_editing.py`, so here the lock is answered in the responses.
 *
 * A second server serves `samples/calm/`. Saves and layout writes are
 * answered here, so no test writes to disk.
 */
type Saved = { positions: Record<string, number[]> };

async function open(page: Page, opts: { locked?: boolean } = {}): Promise<{
  saves: Saved[];
  sources: string[];
  paths: string[];
}> {
  const saves: Saved[] = [];
  const sources: string[] = [];
  const paths: string[] = [];
  await page.route(/\/api\/views\/[^/]+\/(expansion|layout|line-style)$/, async (route) => {
    if (route.request().method() === "GET") return route.fallback();
    if (route.request().url().endsWith("/layout")) {
      saves.push(route.request().postDataJSON() as Saved);
    }
    return route.fulfill({ status: 200, contentType: "application/json", body: "{}" });
  });
  await page.route("**/api/source", async (route) => {
    if (route.request().method() !== "PUT") return route.fallback();
    const body = route.request().postDataJSON() as { path: string; content: string };
    sources.push(body.content);
    paths.push(body.path);
    return route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        path: body.path,
        fingerprint: "test",
        generation: 0,
        reloaded: false,
        error: null,
        diagnostics: [],
        views: [],
      }),
    });
  });
  if (opts.locked) {
    // As the server answers for a file whose metadata locks it.
    await page.route(/\/api\/(load|status)$/, async (route) => {
      const response = await route.fetch();
      const body = await response.json();
      if (body && typeof body === "object" && "modelEditable" in body) {
        body.modelEditable = false;
      }
      return route.fulfill({ response, json: body });
    });
    await page.route("**/api/source", async (route) => {
      if (route.request().method() !== "GET") return route.fallback();
      const response = await route.fetch();
      const body = await response.json();
      for (const file of body.files ?? []) file.editable = false;
      return route.fulfill({ response, json: body });
    });
  }
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto(CALM_URL);
  const rail = page.locator(".rail--left");
  if (await rail.isVisible()) await rail.click();
  await page.getByRole("searchbox", { name: "Search files" }).fill("calm-3.json");
  const file = page.getByRole("button", { name: /calm-3\.json/ });
  await expect(file.locator(".tree__tag")).toHaveText("CALM");
  await file.click();
  await page.getByRole("button", { name: /calm-3 - Containers/ }).click();
  await expect(page.locator(".react-flow__node-element").first()).toBeVisible({
    timeout: 20_000,
  });
  await page.waitForTimeout(800);
  return { saves, sources, paths };
}

test("a CALM architecture can be edited, checked as you type and saved", async ({ page }) => {
  const { sources } = await open(page);
  await expect(page.locator(".topbar__mode")).toHaveCount(0);

  await page.locator(".topbar__source").click();
  const content = page.locator(".editor__surface .cm-content");
  await expect(content).toContainText('"unique-id"');
  await expect(content).not.toHaveAttribute("aria-readonly", "true");
  await expect(page.locator(".editor__status")).toContainText("No problems");

  // Something that is not JSON is marked at once…
  await content.click();
  await page.keyboard.press("ControlOrMeta+Home");
  await page.keyboard.type("x");
  await expect(page.locator(".editor__status")).toContainText("1 error");
  await expect(page.locator(".topbar__source").getByLabel("Unsaved changes")).toHaveCount(1);

  // …and the fix saves exactly what the editor holds.
  await page.keyboard.press("Backspace");
  await page.keyboard.type(" ");
  await expect(page.locator(".editor__status")).toContainText("No problems");
  await page.locator(".editor__save").click();
  await expect.poll(() => sources.length).toBe(1);
  expect(sources[0].startsWith(" {")).toBe(true);
});

/** Open the source, find `text`, and leave the cursor `offset` characters
    into it, through the editor's own find bar (PP-323). */
async function cursorIn(page: Page, text: string, offset: number) {
  const content = page.locator(".editor__surface .cm-content");
  if (!(await content.isVisible())) await page.locator(".topbar__source").click();
  await expect(content).toContainText('"unique-id"');
  await content.click();
  await page.keyboard.press("ControlOrMeta+f");
  const find = page.locator(".cm-search [main-field]");
  // Typed, not filled: the find bar commits its query on key events.
  await find.fill("");
  await find.pressSequentially(text);
  await find.press("Enter");
  await find.press("Escape");
  await page.keyboard.press("ArrowLeft");
  for (let i = 0; i < offset; i++) await page.keyboard.press("ArrowRight");
}

test("completion offers CALM's values and the document's ids", async ({ page }) => {
  await open(page);
  // Retype mongodb's node type: the release's node types are offered.
  await cursorIn(page, '"node-type": "database"', '"node-type": "'.length);
  for (let i = 0; i < "database".length; i++) await page.keyboard.press("Delete");
  // Ctrl+Space asks with nothing typed; typing narrows the list.
  await page.keyboard.press("Control+Space");
  const list = page.locator(".cm-tooltip-autocomplete");
  await expect(list).toContainText("database");
  await page.keyboard.type("w");
  await expect(list).not.toContainText("database");
  await expect(list).toContainText("webclient");
  await list.getByText("webclient", { exact: true }).click();
  await expect(page.locator(".cm-activeLine")).toContainText('"node-type": "webclient"');

  // Where a node is expected, the nodes are offered, as you type.
  await cursorIn(page, '"actor": "calm-user"', '"actor": "'.length);
  for (let i = 0; i < "calm-user".length; i++) await page.keyboard.press("Delete");
  await page.keyboard.type("mon");
  await expect(list).toContainText("mongodb");
  // Clicked: CodeMirror ignores Enter for a moment after the list changes
  // (`interactionDelay`), which a fast run lands inside.
  await list.getByText("mongodb", { exact: true }).click();
  await expect(page.locator(".cm-activeLine")).toContainText('"actor": "mongodb"');
});

test("F12 goes from a reference to the node it names", async ({ page }) => {
  await open(page);
  await cursorIn(page, '"actor": "calm-user"', '"actor": "'.length + 3);
  await page.keyboard.press("F12");
  await expect(page.locator(".cm-activeLine")).toContainText('"unique-id": "calm-user"');
});

test("F2 renames a node and every reference to it", async ({ page }) => {
  const { sources } = await open(page);
  await cursorIn(page, '"unique-id": "mongodb"', '"unique-id": "'.length + 2);
  await page.keyboard.press("F2");
  const panel = page.locator(".calm-rename");
  await expect(panel).toContainText("Rename node “mongodb”");
  // A connection's destination and a composition's member.
  await expect(panel).toContainText("2 references");
  const input = panel.getByLabel("New id");
  await expect(input).toBeFocused();
  await input.fill("calm-hub");
  await input.press("Enter");
  await expect(panel).toContainText('There is already a node called "calm-hub"');
  await input.fill("document-store");
  await input.press("Enter");
  await expect(panel).toHaveCount(0);

  await page.locator(".editor__save").click();
  await expect.poll(() => sources.length).toBe(1);
  const saved = JSON.parse(sources[0]);
  expect(saved.nodes.map((n: { "unique-id": string }) => n["unique-id"])).toContain("document-store");
  expect(sources[0]).not.toContain('"mongodb"');
});

test("the card recolours a node type through a theme file it creates", async ({ page }) => {
  const { sources, paths } = await open(page);
  await page.getByRole("button", { name: "Details" }).click();
  await page.locator(".react-flow__node-element", { hasText: "CALM Server" }).click();
  await page.getByRole("button", { name: "Edit style" }).click();
  const editor = page.getByLabel("Edit style", { exact: true });
  // CALM has no tags to give one element, so the change is by node type.
  await expect(editor.getByRole("radio", { name: "Only this" })).toHaveCount(0);
  await expect(editor.getByText(/^All “CALM:service”/)).toBeVisible();
  await expect(
    editor.getByText("Adds a “CALM:service” style to the architecture's theme file"),
  ).toBeVisible();

  await editor.getByLabel("Background", { exact: true }).fill("#ff0000");
  await expect(editor.getByRole("status")).toContainText("Saved to finos/calm-architecture/calm-3.theme.json");
  // The theme first, so it exists when the architecture that names it reloads.
  expect(paths).toEqual([
    "finos/calm-architecture/calm-3.theme.json",
    "finos/calm-architecture/calm-3.json",
  ]);
  expect(JSON.parse(sources[0]).elements).toEqual([{ tag: "CALM:service", background: "#ff0000" }]);
  expect(JSON.parse(sources[1]).metadata["c4studio.calm.theme"]).toBe("calm-3.theme.json");
});

test("a locked architecture is badged and its source cannot be edited", async ({ page }) => {
  await open(page, { locked: true });
  await expect(page.locator(".topbar__mode")).toHaveText("CALM · locked");

  await page.locator(".topbar__source").click();
  const content = page.locator(".editor__surface .cm-content");
  await expect(content).toContainText('"unique-id"');
  await expect(content).toHaveAttribute("aria-readonly", "true");
  const before = await content.textContent();
  await content.click();
  await page.keyboard.type("typed");
  await expect(content).toHaveText(before!);
  await expect(page.locator(".topbar__source").getByLabel("Unsaved changes")).toHaveCount(0);
});

test("the diagram can still be arranged, and the arrangement is saved", async ({ page }) => {
  const { saves } = await open(page);
  const node = page.locator(".react-flow__node-element").first();
  const id = (await node.getAttribute("data-id"))!;
  const box = (await node.boundingBox())!;
  const x = box.x + box.width / 2;
  const y = box.y + 10;
  await page.mouse.move(x, y);
  await page.mouse.down();
  await page.mouse.move(x + 40, y + 30, { steps: 5 });
  await page.mouse.move(x + 80, y + 60, { steps: 5 });
  await page.mouse.up();
  await expect.poll(() => saves.at(-1)?.positions?.[id]).toBeDefined();
});

test("New offers both languages, and the file name follows", async ({ page }) => {
  // Nothing may reach the samples folder: the save is answered here.
  let saved: { path: string; content: string } | undefined;
  await page.route("**/api/source*", async (route) => {
    if (route.request().method() !== "PUT") return route.continue();
    saved = route.request().postDataJSON();
    await route.fulfill({ status: 409, json: { detail: "exists" } });
  });
  await page.goto(CALM_URL);
  await page.getByRole("button", { name: "+ New" }).click();
  const dialog = page.getByRole("dialog", { name: "New workspace" });
  const file = dialog.getByLabel("File", { exact: true });
  await expect(file).toHaveValue("my-workspace.dsl");

  await dialog.getByRole("radio", { name: /FINOS CALM/ }).check();
  await expect(file).toHaveValue("my-workspace.architecture.json");
  await dialog.getByLabel("Workspace name").fill("Acme Shop");
  await expect(file).toHaveValue("acme-shop.architecture.json");
  await dialog.getByRole("radio", { name: /^full-c4/ }).check();
  await dialog.getByRole("button", { name: "Create" }).click();

  await expect(dialog.getByText("already exists")).toBeVisible();
  expect(saved?.path).toBe("acme-shop.architecture.json");
  expect(JSON.parse(saved!.content).metadata.name).toBe("Acme Shop");

  // A name of the user's own keeps its stem.
  await file.fill("mine.architecture.json");
  await dialog.getByRole("radio", { name: /Structurizr DSL/ }).check();
  await expect(file).toHaveValue("mine.dsl");
});
