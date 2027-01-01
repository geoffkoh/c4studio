/**
 * One block of a document: an optional `---` header, then the model.
 *
 *   ---
 *   source: docs/workspace.dsl     a file to read, in place of a model below
 *   view: Context, Containers      which views; all of them when left out
 *   ---
 *
 * Nothing here fetches. A file the block needs is asked of the site showing it.
 */
import { MissingFile, SourceError, Unsupported, type Files, type View, type Workspace } from "./model";
import { resolve } from "./preprocess";
import { readSource } from "./read";

/** Gives a file's text by its path from the top of the repository, or nothing when there is no such file. */
export type ReadFile = (path: string) => Promise<string | null | undefined> | string | null | undefined;
/** The model as written: a file's text and its path, or the block's own with no path. */
export interface Source { text: string; path: string }
export interface Block { source: string; views: string[]; model: string }

const MOST_FILES = 50;
const KEYS = ["source", "view"];

export function parseBlock(text: string): Block {
  const lines = text.replace(/^﻿/, "").replaceAll("\r\n", "\n").split("\n");
  const start = lines.findIndex((l) => l.trim());
  const found: Record<string, string> = {};
  let model = lines.join("\n");
  if (start >= 0 && lines[start].trim() === "---") {
    const end = lines.findIndex((l, i) => i > start && l.trim() === "---");
    if (end < 0) throw new SourceError("the header is never closed: it needs a second `---`", start + 1);
    for (let i = start + 1; i < end; i++) {
      const line = lines[i].trim();
      if (!line || line.startsWith("#")) continue;
      const m = /^([\w-]+)\s*:\s*(.*)$/.exec(line);
      if (!m || !KEYS.includes(m[1])) throw new SourceError(`the header has '${m?.[1] ?? line}'; it may have ${KEYS.join(" and ")}`, i + 1);
      if (m[1] in found) throw new SourceError(`the header has '${m[1]}' twice`, i + 1);
      found[m[1]] = m[2].replace(/^(["'])(.*)\1$/, "$2").trim();
      if (!found[m[1]]) throw new SourceError(`'${m[1]}' in the header is empty`, i + 1);
    }
    // Blank lines in its place, so a mistake in the model is reported on the block's own line.
    model = "\n".repeat(end + 1) + lines.slice(end + 1).join("\n");
  }
  if (found.source && model.trim()) throw new SourceError("give `source` or a model below the header, not both");
  if (!found.source && !model.trim()) throw new SourceError("there is no model: write one, or name a file with `source`");
  return { source: found.source ?? "", views: (found.view ?? "").split(",").map((v) => v.trim()).filter(Boolean), model };
}

/** The block's model and the views it asks for, its files read through `readFile`. */
export async function loadBlock(text: string, readFile?: ReadFile): Promise<{ workspace: Workspace; views: View[]; source: Source }> {
  const block = parseBlock(text);
  const outside = (path: string) => /^([/\\]|[a-z][a-z0-9+.-]*:)/i.test(path);
  const fetch = async (path: string): Promise<string> => {
    if (outside(path) || path.split("/")[0] === "..")
      throw new Unsupported(`'${path}' is not a file in this repository`);
    if (!readFile) throw new Unsupported(`this block needs the file '${path}', and this site does not give files to diagrams. Put the model in the block instead`);
    const content = await readFile(path);
    if (content == null) throw new SourceError(`there is no file '${path}'`);
    return content;
  };
  const at = resolve("", block.source), folder = at.split("/").slice(0, -1).join("/");
  const model = block.source ? await fetch(outside(block.source) ? block.source : at) : block.model;
  const name = at.split("/").pop()!.split(".")[0] || undefined;
  // Which files a model needs is known only by reading it, so each one missed is read and the model tried again.
  const files: Files = Object.create(null);
  let workspace: Workspace | undefined;
  while (!workspace) {
    try { workspace = readSource(model, files, name); }
    catch (e) {
      if (!(e instanceof MissingFile) || e.path in files) throw e;
      if (Object.keys(files).length >= MOST_FILES) throw new Unsupported(`this model needs more than ${MOST_FILES} files`);
      const path = outside(e.path) ? e.path : resolve(folder, e.path);
      // A drawing can do without a theme, and not without the rest.
      files[e.path] = e.what === "theme" ? await fetch(path).catch(() => null) : await fetch(path);
    }
  }
  const has = workspace.views.map((v) => v.key);
  for (const v of block.views) if (!has.includes(v)) throw new SourceError(`there is no view '${v}'; there is ${has.join(", ") || "none"}`);
  const views = block.views.length ? [...new Set(block.views)].map((k) => workspace.views.find((v) => v.key === k)!) : workspace.views;
  if (!views.length) throw new SourceError("this model has no views");
  // Without the header's place, which is blank lines.
  return { workspace, views, source: { text: model.replace(/^(?:[ \t]*\r?\n)+/, "").trimEnd(), path: block.source ? at : "" } };
}
