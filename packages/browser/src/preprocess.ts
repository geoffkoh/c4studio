/** `!include`, `!const` and `!var`, before the text is read: `dsl/preprocess.py`. */
import { MissingFile, SourceError, type Files } from "./model";

const clean = (s: string) => s.replace(/^﻿/, "").replaceAll("\r\n", "\n");

/** `a/b/../c` as `a/c`, from the folder the including file is in. */
export function resolve(folder: string, name: string): string {
  const parts: string[] = [];
  for (const p of `${folder}/${name}`.split("/")) p === ".." ? (parts.length && parts.at(-1) !== ".." ? parts.pop() : parts.push(p)) : p && p !== "." && parts.push(p);
  return parts.join("/");
}

export function expandIncludes(source: string, files: Files, folder = "", stack: string[] = []): string {
  return clean(source).split("\n").map((line) => {
    const m = /^[ \t]*!include[ \t]+("[^"]+"|\S+)[ \t]*$/.exec(line);
    if (!m) return line;
    const path = resolve(folder, m[1].replaceAll('"', ""));
    if (stack.includes(path)) throw new SourceError(`'${path}' includes itself`);
    const text = files[path];
    if (text == null) throw new MissingFile(path, "included file");
    return expandIncludes(text, files, path.split("/").slice(0, -1).join("/"), [...stack, path]);
  }).join("\n");
}

const CONST = /^[ \t]*!(const|constant|var)[ \t]+("[^"]+"|\S+)[ \t]+("""[ \t]*\n(?:[^\n]*\n)*?[^\n]*"""|"(?:[^"\\]|\\.)*"|\S+)[ \t]*$/gm;

export function applyConstants(source: string, textBlock: (raw: string) => string): string {
  const values = new Map<string, string>(), constants = new Set<string>();
  const substitute = (s: string) => s.replace(/\$\{([A-Za-z0-9_.-]+)\}/g, (all, name) => values.get(name) ?? all);
  let out = "", done = 0;
  for (const m of source.matchAll(CONST)) {
    out += substitute(source.slice(done, m.index));
    done = m.index + m[0].length;
    const name = m[2].replaceAll('"', ""), raw = m[3], constant = m[1] !== "var";
    if (constants.has(name) || (constant && values.has(name))) throw new SourceError(`cannot redefine '${name}'`);
    values.set(name, substitute(raw.startsWith('"""') ? textBlock(raw) : raw.startsWith('"') && raw.length > 1 ? raw.slice(1, -1) : raw));
    if (constant) constants.add(name);
    out += "\n".repeat(raw.split("\n").length - 1);
  }
  return values.size ? substitute(out + substitute(source.slice(done))) : source;
}
