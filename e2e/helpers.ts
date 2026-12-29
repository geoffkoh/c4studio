import { expect, type Page } from "@playwright/test";

/**
 * Click a file in the sidebar and wait until it has loaded.
 *
 * `path` may be the whole path the caller searched for; the list shows a
 * file by its name, then its language.
 *
 * The test server keeps whatever the previous spec loaded, so a page can
 * open already listing this file's views. A view clicked in that list
 * before the reload answers is thrown away when it does: loading a file
 * clears the selection and the default view opens instead. The file
 * buttons are disabled while a load is in flight, so waiting for this one
 * to be enabled again waits for the reload, views and selection included.
 * A file that is not a workspace opens without a load, and is enabled
 * throughout.
 */
export async function openFile(page: Page, path: string): Promise<void> {
  const name = path.split("/").pop()!;
  const button = page.getByRole("button", {
    name: new RegExp(`^${name.replace(/[.]/g, "\\.")}( DSL| JSON| CALM)?$`),
  });
  await button.click();
  await expect(button).toBeEnabled({ timeout: 20_000 });
}

/**
 * Fit the whole view on screen with the canvas's own control, and wait
 * until the canvas has stopped moving.
 *
 * Switching views keeps the zoom the previous view left, so where a box
 * lands depends on that view and on the layout engine: under ELK, boxes
 * a spec clicks have sat off screen or under the minimap. A spec that
 * clicks into a diagram fits it first, as a person would.
 */
export async function fitView(page: Page): Promise<void> {
  await page.locator(".react-flow__controls-fitview").click();
  const viewport = page.locator(".react-flow__viewport");
  let previous = "";
  await expect
    .poll(
      async () => {
        const now = (await viewport.getAttribute("style")) ?? "";
        const stable = now === previous && now !== "";
        previous = now;
        return stable;
      },
      { intervals: [100], timeout: 5_000 },
    )
    .toBe(true);
}

/**
 * Wait until no edge path changes for a while. Just after a view opens, a
 * late re-fetch of the same view tweens every node for ~320ms; a handle
 * located during it has moved (or been replaced) by the time it is
 * grabbed, and a "before" path read during it differs from "after" with
 * no drag at all. Both happened, intermittently, before this wait.
 */
export async function settled(page: Page): Promise<void> {
  const snapshot = () =>
    page
      .locator(".react-flow__edge-path")
      .evaluateAll((paths) => paths.map((p) => p.getAttribute("d")).join("|"));
  let previous = "";
  await expect
    .poll(
      async () => {
        const now = await snapshot();
        const stable = now === previous && now !== "";
        previous = now;
        return stable;
      },
      { intervals: [200], timeout: 10_000 },
    )
    .toBe(true);
}
