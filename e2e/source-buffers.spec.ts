import { expect, test } from "@playwright/test";

import {
  closeTab,
  edit,
  EMPTY,
  mergeFromSource,
  openDetached,
  tabPaths,
} from "../frontend/src/sourceBuffers";
import type { SourceFile } from "../frontend/src/types";

/**
 * What a reload does to unsaved edits (PP-340), as pure functions: no page.
 */
const file = (path: string, content = path): SourceFile =>
  ({ path, content, fingerprint: `fp-${content}`, editable: true }) as SourceFile;

const opened = mergeFromSource(EMPTY, [file("root.dsl"), file("part.dsl")]);

test("edits to a fragment outlive the removal of its !include", () => {
  const edited = edit(opened, "part.dsl", "unsaved");
  const after = mergeFromSource(edited, [file("root.dsl", "no include")]);
  expect(after.buffers["part.dsl"]).toMatchObject({
    text: "unsaved",
    disk: "part.dsl",
    fingerprint: "fp-part.dsl",
    attached: false,
    checkable: false,
  });
  expect(tabPaths(after)).toContain("part.dsl");
  expect(after.selectedPath).toBe("root.dsl");
});

test("edits outlive loading another workspace, which is then shown", () => {
  const edited = edit(opened, "root.dsl", "unsaved");
  const after = mergeFromSource(edited, [file("other.dsl")]);
  expect(after.buffers["root.dsl"].text).toBe("unsaved");
  expect(after.buffers["part.dsl"]).toBeUndefined();
  expect(after.selectedPath).toBe("other.dsl");
  expect(tabPaths(after)).toEqual(expect.arrayContaining(["root.dsl", "other.dsl"]));
});

test("a file that comes back is the workspace's again, edits and all", () => {
  const edited = edit(opened, "part.dsl", "unsaved");
  const away = mergeFromSource(edited, [file("root.dsl")]);
  const back = mergeFromSource(away, [file("root.dsl"), file("part.dsl", "moved on")]);
  expect(back.buffers["part.dsl"]).toMatchObject({
    text: "unsaved",
    attached: true,
    checkable: true,
    staleOnDisk: true,
  });
});

test("a clean file is dropped, and a discarded one goes for good", () => {
  expect(mergeFromSource(opened, [file("root.dsl")]).buffers["part.dsl"]).toBeUndefined();
  const away = mergeFromSource(edit(opened, "part.dsl", "x"), [file("root.dsl")]);
  expect(closeTab(away, "part.dsl", true).buffers["part.dsl"]).toBeUndefined();
});

test("a file opened from the tree stays selected across a reload", () => {
  const single = { content: "x", fingerprint: "f", editable: true };
  const state = openDetached(opened, "loose.dsl", single as never, "fragment");
  expect(mergeFromSource(state, [file("root.dsl")]).selectedPath).toBe("loose.dsl");
});

test("editing a Windows file keeps its line ends, and undoing it is clean (PP-350)", () => {
  const state = mergeFromSource(EMPTY, [file("w.dsl", "a\r\nb\r\n")]);
  const edited = edit(state, "w.dsl", "a\nc\nb\n");
  expect(edited.buffers["w.dsl"].text).toBe("a\r\nc\r\nb\r\n");
  const undone = edit(edited, "w.dsl", "a\nb\n");
  expect(undone.buffers["w.dsl"].text).toBe(undone.buffers["w.dsl"].disk);
  const unix = mergeFromSource(EMPTY, [file("u.dsl", "a\n")]);
  expect(edit(unix, "u.dsl", "b\n").buffers["u.dsl"].text).toBe("b\n");
});
