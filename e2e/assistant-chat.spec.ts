import { expect, test, type Page, type Route } from "@playwright/test";

import { openFile } from "./helpers";

// A forwarded request still in flight when a test ends would otherwise fail
// the next one.
test.afterEach(({ page }) => page.unrouteAll({ behavior: "ignoreErrors" }));

/**
 * The assistant as a floating chat window (PP-301).
 *
 * The test server runs without `--assistant`, and no test may reach
 * Anthropic, so the capability probe and the chat routes are answered here.
 * What is under test is the window: that it opens with the editor closed,
 * drags and remembers where it was, keeps one conversation, and that an
 * applied proposal lands in the editor unsaved.
 */
const PATH = "complete/c4studio/workspace.dsl";

async function enableAssistant(page: Page) {
  await page.route("**/api/capabilities", async (route) => {
    const response = await route.fetch();
    const body = await response.json();
    await route.fulfill({
      response,
      json: { ...body, features: { ...body.features, assistant: true } },
    });
  });
}

/** Load the c4studio model, then leave the editor closed. */
async function loadWorkspace(page: Page) {
  await page.goto("/");
  const rail = page.locator(".rail--left");
  if (await rail.isVisible()) await rail.click();
  await page.getByRole("searchbox", { name: "Search files" }).fill(PATH);
  await openFile(page, "workspace.dsl");
  await expect(page.locator(".topbar__source")).toBeVisible();
  if ((await page.locator(".topbar__source").getAttribute("aria-pressed")) === "true") {
    await page.locator(".topbar__source").click();
  }
  await expect(page.locator(".editor__surface")).toHaveCount(0);
}

test("the window opens with the editor closed, drags, and is remembered", async ({ page }) => {
  await enableAssistant(page);
  await loadWorkspace(page);

  const chat = page.getByRole("dialog", { name: "Assistant" });
  await expect(chat).toBeHidden();
  await page.locator(".topbar__assistant").click();
  await expect(chat).toBeVisible();
  await expect(page.locator(".topbar__assistant")).toHaveAttribute("aria-pressed", "true");

  const before = (await chat.boundingBox())!;
  const bar = page.locator(".assistant-chat__title");
  const grip = (await bar.boundingBox())!;
  await page.mouse.move(grip.x + 5, grip.y + 5);
  await page.mouse.down();
  await page.mouse.move(grip.x - 195, grip.y + 85, { steps: 8 });
  await page.mouse.up();
  const after = (await chat.boundingBox())!;
  expect(Math.round(after.x - before.x)).toBe(-200);
  expect(Math.round(after.y - before.y)).toBe(80);

  await page.reload();
  await page.locator(".topbar__assistant").click();
  const reloaded = (await chat.boundingBox())!;
  expect(Math.round(reloaded.x)).toBe(Math.round(after.x));
  expect(Math.round(reloaded.y)).toBe(Math.round(after.y));

  await page.getByRole("button", { name: "Close assistant" }).click();
  await expect(chat).toBeHidden();
});

test("a conversation keeps its id, and an applied proposal is unsaved in the editor", async ({
  page,
}) => {
  await enableAssistant(page);
  const original = await (await page.request.get(`/api/file?path=${PATH}`)).json();
  const proposed = `${original.content.trimEnd()}\n// Added by the assistant\n`;

  const requests: Record<string, unknown>[] = [];
  const decisions: string[] = [];
  let cleared = false;
  await page.route("**/api/assistant/chat", async (route: Route) => {
    const body = route.request().postDataJSON() as Record<string, unknown>;
    requests.push(body);
    const first = requests.length === 1;
    await route.fulfill({
      json: {
        conversationId: "conv-1",
        text: first
          ? "The **Studio** serves:\n\n- the API\n- the SPA"
          : "Here is the comment.",
        proposal: first
          ? null
          : {
              id: "toolu_1",
              path: PATH,
              content: proposed,
              summary: "Add a comment",
              original: original.content,
            },
        note: null,
        refused: false,
        refusalReason: null,
        model: "claude-opus-5-5",
        usage: { inputTokens: 1200, outputTokens: 80, cacheReadTokens: 0 },
        filesSent: first ? [PATH] : [],
      },
    });
  });
  await page.route("**/api/assistant/chat/conv-1/proposals/*", async (route) => {
    decisions.push((route.request().postDataJSON() as { decision: string }).decision);
    await route.fulfill({ json: { ok: true } });
  });
  await page.route("**/api/assistant/chat/conv-1", async (route) => {
    if (route.request().method() === "DELETE") cleared = true;
    await route.fulfill({ status: 204, body: "" });
  });

  await loadWorkspace(page);
  await page.locator(".topbar__assistant").click();
  const chat = page.getByRole("dialog", { name: "Assistant" });
  const input = chat.getByRole("textbox", { name: "Message to the assistant" });

  await input.fill("What does the Studio serve?");
  await input.press("Enter");
  await expect(chat.locator(".assistant-chat__msg--user")).toHaveText(
    "What does the Studio serve?",
  );
  const reply = chat.locator(".assistant-chat__msg--assistant").first();
  await expect(reply.locator("strong")).toHaveText("Studio");
  await expect(reply.locator("li")).toHaveCount(2);
  expect(requests[0].conversation_id ?? null).toBeNull();
  expect(requests[0].editor_path ?? null).toBeNull();

  await input.fill("Add a comment at the end");
  await chat.getByRole("button", { name: "Send" }).click();
  const proposal = chat.locator(".assistant-chat__proposal");
  await expect(proposal.locator(".assistant-chat__path")).toHaveText(PATH);
  await expect(proposal.locator(".assistant__line--added")).toContainText(
    "// Added by the assistant",
  );
  expect(requests[1].conversation_id).toBe("conv-1");

  await proposal.getByRole("button", { name: "Apply to editor" }).click();
  await expect(proposal.locator(".assistant-chat__decided")).toHaveText(
    "Applied to the editor. Save to keep it.",
  );
  await expect(page.locator(".editor__badge", { hasText: "Unsaved" })).toBeVisible();
  // The editor draws only the lines in view; the new one is the last.
  await page.locator(".editor__surface .cm-content").press("ControlOrMeta+End");
  await expect(
    page.locator(".editor__surface .cm-line", { hasText: "// Added by the assistant" }),
  ).toBeVisible();
  expect(decisions).toEqual(["applied"]);

  await chat.getByRole("button", { name: "Clear" }).click();
  await expect(chat.locator(".assistant-chat__msg")).toHaveCount(0);
  await expect(chat.locator(".assistant-chat__empty")).toBeVisible();
  await expect.poll(() => cleared).toBe(true);
});

test("a proposal's findings are shown above its diff", async ({ page }) => {
  await enableAssistant(page);
  const original = await (await page.request.get(`/api/file?path=${PATH}`)).json();
  await page.route("**/api/assistant/chat", async (route: Route) => {
    await route.fulfill({
      json: {
        conversationId: "conv-2",
        text: "Here it is.",
        proposal: {
          id: "toolu_2",
          path: PATH,
          content: `${original.content}// x\n`,
          summary: "Change the actor",
          original: original.content,
          // What the server's CALM checks report (PP-325).
          findings: ["line 12: relationships[0]: actor \"nobody\" is not a node"],
        },
        note: null,
        refused: false,
        refusalReason: null,
        model: "claude-opus-5-5",
        usage: { inputTokens: 10, outputTokens: 10, cacheReadTokens: 0 },
        filesSent: [],
      },
    });
  });
  await loadWorkspace(page);
  await page.locator(".topbar__assistant").click();
  const chat = page.getByRole("dialog", { name: "Assistant" });
  const input = chat.getByRole("textbox", { name: "Message to the assistant" });
  await input.fill("Change the actor");
  await input.press("Enter");
  const findings = chat.locator(".assistant-chat__findings");
  await expect(findings).toContainText("c4studio found problems in this edit");
  await expect(findings.locator("li")).toHaveText(['line 12: relationships[0]: actor "nobody" is not a node']);
});

test("without the capability there is no assistant", async ({ page }) => {
  await loadWorkspace(page);
  await expect(page.locator(".topbar__assistant")).toHaveCount(0);
  await expect(page.getByRole("dialog", { name: "Assistant" })).toHaveCount(0);
});
