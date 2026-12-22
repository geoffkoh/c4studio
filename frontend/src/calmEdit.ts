// Editing help for FINOS CALM architectures (PP-323), as pure functions.
//
// Like `dslComplete.ts`, there is no parse tree to ask: the buffer is often
// mid-edit and not valid JSON. So a small tolerant scanner tokenises it and
// walks the tokens keeping a stack of open objects and arrays, which is
// enough to say where the cursor is (`contextAt`), what a string means
// (`analyse`: a node's `unique-id`, a reference to one, …) and what renaming
// an id changes (`renameEdits`). Nothing here imports CodeMirror, so the
// Playwright spec exercises it with no page (`e2e/calm-edit.spec.ts`).
//
// The keys and enum values come from FINOS's meta-schemas, through the
// generated `calmVocabulary.json`; nothing here restates them.

import vocabularyFile from "./calmVocabulary.json";

/** One release's vocabulary, as `scripts/calm_vocabulary.py` writes it. */
export interface ReleaseVocabulary {
  objects: Record<string, string[]>;
  required: Record<string, string[]>;
  enums: Record<string, string[]>;
}

export const VOCABULARY = vocabularyFile.releases as Record<string, ReleaseVocabulary>;

/** The release assumed when `$schema` names none, as `calm/document.py`. */
export const DEFAULT_RELEASE = "1.4";

// ---------------------------------------------------------------- tokens

export type TokenType = "{" | "}" | "[" | "]" | ":" | "," | "string" | "number" | "literal";

export interface Token {
  type: TokenType;
  /** Offsets into the text; a string's include its quotes. */
  from: number;
  to: number;
  /** A string's decoded value; for an unterminated string, what there is. */
  value?: string;
  /** False for a string with no closing quote before the line ends. */
  closed?: boolean;
}

/** Tokenise JSON, tolerating anything: unknown characters are skipped. */
export function tokenise(text: string): Token[] {
  const tokens: Token[] = [];
  let i = 0;
  while (i < text.length) {
    const c = text[i];
    if (c === " " || c === "\t" || c === "\n" || c === "\r") {
      i++;
    } else if ("{}[]:,".includes(c)) {
      tokens.push({ type: c as TokenType, from: i, to: i + 1 });
      i++;
    } else if (c === '"') {
      const from = i;
      i++;
      let raw = "";
      let closed = false;
      while (i < text.length) {
        const d = text[i];
        if (d === "\\" && i + 1 < text.length) {
          raw += d + text[i + 1];
          i += 2;
          continue;
        }
        if (d === '"') {
          closed = true;
          i++;
          break;
        }
        if (d === "\n") break;
        raw += d;
        i++;
      }
      tokens.push({ type: "string", from, to: i, value: decode(raw), closed });
    } else if (c === "-" || (c >= "0" && c <= "9")) {
      const from = i;
      while (i < text.length && /[-+.eE0-9]/.test(text[i])) i++;
      tokens.push({ type: "number", from, to: i });
    } else if (/[a-z]/.test(c)) {
      const from = i;
      while (i < text.length && /[a-z]/.test(text[i])) i++;
      tokens.push({ type: "literal", from, to: i });
    } else {
      i++;
    }
  }
  return tokens;
}

function decode(raw: string): string {
  try {
    return JSON.parse(`"${raw}"`) as string;
  } catch {
    return raw;
  }
}

// ---------------------------------------------------------------- walking

/** A step into the document: an object key or an array index. */
export type Segment = string | number;

interface Frame {
  kind: "object" | "array";
  /** Where this container sits: the path of segments down to it. */
  path: Segment[];
  /** Objects: every key seen so far. */
  keys: string[];
  /** Arrays: the index of the item being read. */
  items: number;
  /** Objects: the key whose value comes next. */
  pendingKey: string | null;
  /** Objects: whether a key (rather than a value) comes next. */
  expectKey: boolean;
}

function last<T>(items: readonly T[]): T | undefined {
  return items[items.length - 1];
}

/** The path a value read now would have. */
function valuePath(frame: Frame | undefined): Segment[] {
  if (!frame) return [];
  return [...frame.path, frame.kind === "array" ? frame.items : (frame.pendingKey ?? "")];
}

/** Move the stack past one token. Returns the role the token played. */
function step(stack: Frame[], token: Token): "key" | "value" | "punctuation" {
  const top = last(stack);
  switch (token.type) {
    case "{":
    case "[":
      stack.push({
        kind: token.type === "{" ? "object" : "array",
        path: valuePath(top),
        keys: [],
        items: 0,
        pendingKey: null,
        expectKey: token.type === "{",
      });
      return "punctuation";
    case "}":
    case "]":
      stack.pop();
      return "punctuation";
    case ":":
      if (top?.kind === "object") top.expectKey = false;
      return "punctuation";
    case ",":
      if (top?.kind === "object") {
        top.expectKey = true;
        top.pendingKey = null;
      } else if (top?.kind === "array") {
        top.items++;
      }
      return "punctuation";
    case "string":
      if (top?.kind === "object" && top.expectKey) {
        top.pendingKey = token.value ?? "";
        top.keys.push(top.pendingKey);
        return "key";
      }
      return "value";
    default:
      return "value";
  }
}

/** A string value found in the document, with where it sits. */
export interface StringValue {
  token: Token;
  /** The container's path. */
  path: Segment[];
  /** The key it is the value of, or its index in an array. */
  at: Segment;
}

/** Every string value, and every key with its container's path. */
function walk(tokens: Token[]): {
  values: StringValue[];
  keys: { token: Token; path: Segment[] }[];
} {
  const stack: Frame[] = [];
  const values: StringValue[] = [];
  const keys: { token: Token; path: Segment[] }[] = [];
  for (const token of tokens) {
    const top = last(stack);
    const at = top ? last(valuePath(top)) : undefined;
    const role = step(stack, token);
    if (!top || token.type !== "string") continue;
    if (role === "key") keys.push({ token, path: top.path });
    else values.push({ token, path: top.path, at: at ?? "" });
  }
  return { values, keys };
}

// ---------------------------------------------------------------- where

/** Where the cursor is, for completion. */
export interface CursorContext {
  /** The path of the object or array the cursor is directly inside. */
  path: Segment[];
  /** Typing a key, a value in an object, or an item in an array. */
  role: "key" | "value" | "item";
  /** For a value, its key; for an item, the array's own key. */
  key: string | null;
  /** The string being typed, when the cursor is inside one. */
  token: Token | null;
  /** The object's other keys, including any written after the cursor. */
  siblings: string[];
}

/** What the cursor is in, or `null` outside any object or array. */
export function contextAt(text: string, pos: number): CursorContext | null {
  const stack: Frame[] = [];
  let frame: Frame | undefined;
  let role: CursorContext["role"] = "value";
  let key: string | null = null;
  let typing: Token | null = null;
  let decided = false;
  for (const token of tokenise(text)) {
    if (!decided) {
      const inside =
        token.type === "string" &&
        pos > token.from &&
        (pos < token.to || (pos === token.to && !token.closed));
      if (inside || token.from >= pos) {
        frame = last(stack);
        typing = inside ? token : null;
        if (frame?.kind === "array") {
          role = "item";
          key = lastKey(frame.path);
        } else if (frame?.expectKey) {
          role = "key";
        } else {
          role = "value";
          key = frame?.pendingKey ?? null;
        }
        decided = true;
      }
    }
    step(stack, token);
  }
  if (!decided) {
    frame = last(stack);
    if (frame?.kind === "array") {
      role = "item";
      key = lastKey(frame.path);
    } else if (frame?.expectKey) {
      role = "key";
    } else {
      role = "value";
      key = frame?.pendingKey ?? null;
    }
  }
  if (!frame) return null;
  // The frame went on collecting keys past the cursor; the key being typed
  // is not a sibling of itself.
  const siblings = [...frame.keys];
  if (role === "key" && typing) {
    const own = siblings.indexOf(typing.value ?? "");
    if (own >= 0) siblings.splice(own, 1);
  }
  return { path: frame.path, role, key, token: typing, siblings };
}

function lastKey(path: Segment[]): string | null {
  for (let i = path.length - 1; i >= 0; i--) {
    const segment = path[i];
    if (typeof segment === "string") return segment;
  }
  return null;
}

// ---------------------------------------------------------------- meaning

/** A path with array indices as `#`, for matching: `nodes.#.details`. */
export function shape(path: Segment[]): string {
  return path.map((s) => (typeof s === "number" ? "#" : s)).join(".");
}

const RT = "relationships.#.relationship-type";

/** The kind of object at a container path, for key completion. */
export function objectKind(path: Segment[]): string | null {
  const s = shape(path);
  const fixed: Record<string, string> = {
    "": "architecture",
    "nodes.#": "node",
    "nodes.#.details": "details",
    "nodes.#.interfaces.#": "interface",
    "relationships.#": "relationship",
    [RT]: "relationship-type",
    [`${RT}.interacts`]: "interacts",
    [`${RT}.connects`]: "connects",
    [`${RT}.connects.source`]: "node-interface",
    [`${RT}.connects.destination`]: "node-interface",
    [`${RT}.deployed-in`]: "deployed-in",
    [`${RT}.composed-of`]: "composed-of",
    [`${RT}.options.#`]: "decision",
    "flows.#": "flow",
    "flows.#.transitions.#": "transition",
  };
  if (s in fixed) return fixed[s];
  // A control can sit on the document, a node, a relationship, a flow or a
  // decision: `…controls.<id>`, and its requirements below it.
  const parts = s.split(".");
  if (parts.length >= 2 && parts[parts.length - 2] === "controls") return "control";
  if (parts.length >= 4 && parts[parts.length - 4] === "controls" && parts[parts.length - 2] === "requirements") {
    return "control-detail";
  }
  return null;
}

export type IdKind = "node" | "relationship" | "interface" | "flow";

/** Whether a string at (container `path`, `at`) defines an id, and of what. */
export function definitionKind(path: Segment[], at: Segment): IdKind | null {
  if (at !== "unique-id") return null;
  const kinds: Record<string, IdKind> = {
    "nodes.#": "node",
    "relationships.#": "relationship",
    "nodes.#.interfaces.#": "interface",
    "flows.#": "flow",
  };
  return kinds[shape(path)] ?? null;
}

/** Whether a string at (container `path`, `at`) refers to an id, and of what. */
export function referenceKind(path: Segment[], at: Segment): IdKind | null {
  const s = shape(path);
  const item = typeof at === "number";
  if (s === `${RT}.interacts` && at === "actor") return "node";
  if (s === `${RT}.interacts.nodes` && item) return "node";
  if ((s === `${RT}.connects.source` || s === `${RT}.connects.destination`) && at === "node") {
    return "node";
  }
  if ((s === `${RT}.connects.source.interfaces` || s === `${RT}.connects.destination.interfaces`) && item) {
    return "interface";
  }
  if ((s === `${RT}.deployed-in` || s === `${RT}.composed-of`) && at === "container") return "node";
  if ((s === `${RT}.deployed-in.nodes` || s === `${RT}.composed-of.nodes`) && item) return "node";
  if (s === `${RT}.options.#.nodes` && item) return "node";
  if (s === `${RT}.options.#.relationships` && item) return "relationship";
  if (s === "flows.#.transitions.#" && at === "relationship-unique-id") return "relationship";
  return null;
}

/** An id defined in the document. */
export interface Definition {
  kind: IdKind;
  id: string;
  token: Token;
  /** The defining object's `name`, when it has one, for completion detail. */
  name?: string;
  /** A node's `node-type`. */
  nodeType?: string;
}

/** Every definition and reference in the document. */
export interface Analysis {
  definitions: Definition[];
  references: { kind: IdKind; id: string; token: Token }[];
  /** The release `$schema` names, or the default. */
  release: string;
  /** Whether the document looks like a CALM architecture at all. */
  isCalm: boolean;
}

/** Read a document for its ids, tolerating anything. */
export function analyse(text: string): Analysis {
  const { values, keys } = walk(tokenise(text));
  const definitions: Definition[] = [];
  const references: Analysis["references"] = [];
  // Names and node types by the defining object's path, to label ids.
  const byObject = new Map<string, { name?: string; nodeType?: string }>();
  for (const v of values) {
    const key = JSON.stringify(v.path);
    if (v.at === "name" || v.at === "node-type") {
      const entry = byObject.get(key) ?? {};
      if (v.at === "name") entry.name = v.token.value;
      else entry.nodeType = v.token.value;
      byObject.set(key, entry);
    }
  }
  for (const v of values) {
    if (!v.token.closed) continue;
    const id = v.token.value ?? "";
    const def = definitionKind(v.path, v.at);
    if (def) {
      const extra = byObject.get(JSON.stringify(v.path)) ?? {};
      definitions.push({ kind: def, id, token: v.token, ...extra });
      continue;
    }
    const ref = referenceKind(v.path, v.at);
    if (ref) references.push({ kind: ref, id, token: v.token });
  }
  const schema = values.find((v) => v.path.length === 0 && v.at === "$schema")?.token.value;
  const topKeys = new Set(keys.filter((k) => k.path.length === 0).map((k) => k.token.value));
  return {
    definitions,
    references,
    release: releaseOf(schema),
    isCalm:
      topKeys.has("nodes") ||
      topKeys.has("relationships") ||
      (schema ?? "").includes("calm"),
  };
}

/** The release a `$schema` URL names, as `calm/document.py` reads it. */
export function releaseOf(schema: string | undefined | null): string {
  const match = /\/release\/(\d+\.\d+)\//.exec(schema ?? "");
  if (match && match[1] in VOCABULARY) return match[1];
  return DEFAULT_RELEASE;
}

// ---------------------------------------------------------------- at cursor

/** The id under the cursor: a definition or a reference, and of what. */
export interface IdAtCursor {
  kind: IdKind;
  id: string;
  token: Token;
  isDefinition: boolean;
}

export function idAt(analysis: Analysis, pos: number): IdAtCursor | null {
  const within = (t: Token) => pos >= t.from && pos <= t.to;
  const def = analysis.definitions.find((d) => within(d.token));
  if (def) return { kind: def.kind, id: def.id, token: def.token, isDefinition: true };
  const ref = analysis.references.find((r) => within(r.token));
  if (ref) return { ...ref, isDefinition: false };
  return null;
}

/** Where an id is defined: the first definition of that kind. */
export function definitionOf(analysis: Analysis, kind: IdKind, id: string): Definition | null {
  return analysis.definitions.find((d) => d.kind === kind && d.id === id) ?? null;
}

// ---------------------------------------------------------------- rename

export interface TextEdit {
  from: number;
  to: number;
  insert: string;
}

export type RenameResult = { edits: TextEdit[] } | { error: string };

/** What an id is checked against: CALM's own rule for a control id. */
const ID_PATTERN = /^[A-Za-z0-9_.:-]+$/;

/**
 * Rename an id: its definition and every reference of the same kind.
 *
 * Only the text between the quotes changes, so formatting is untouched.
 * A name another id of that kind already has is refused rather than merged.
 */
export function renameEdits(
  analysis: Analysis,
  kind: IdKind,
  from: string,
  to: string,
): RenameResult {
  const next = to.trim();
  if (!next) return { error: "An id cannot be empty" };
  if (!ID_PATTERN.test(next)) {
    return { error: "Use letters, digits and - _ . : only" };
  }
  if (next === from) return { edits: [] };
  if (analysis.definitions.some((d) => d.kind === kind && d.id === next)) {
    return { error: `There is already a ${kind} called "${next}"` };
  }
  const tokens = [
    ...analysis.definitions.filter((d) => d.kind === kind && d.id === from).map((d) => d.token),
    ...analysis.references.filter((r) => r.kind === kind && r.id === from).map((r) => r.token),
  ];
  const edits = tokens
    .map((t) => ({ from: t.from + 1, to: t.to - 1, insert: next }))
    .sort((a, b) => a.from - b.from);
  return { edits };
}

// ---------------------------------------------------------------- completion

/** One offered completion, independent of CodeMirror. */
export interface Offer {
  label: string;
  /** The text to put in place of [from, to). */
  apply: string;
  /** Just inside the opening quote when typing in a string, so what has
      been typed so far filters the list; the cursor otherwise. */
  from: number;
  /** The end of what has been typed: the string's content, before its
      closing quote, or the cursor. What lies between `from` and `to`
      filters the list. */
  to: number;
  /** Where the replacement ends: past the closing quote, so an offer that
      closes the string does not leave a second quote behind. */
  replaceTo: number;
  detail?: string;
  type: "property" | "enum" | "variable" | "snippet";
  /** A snippet template in CodeMirror's `${field}` syntax, for snippets. */
  snippet?: string;
}

/** The values an id-valued key offers: which kind of id. */
function idKindForValue(context: CursorContext): IdKind | null {
  return referenceKind(context.path, context.role === "item" ? 0 : (context.key ?? ""));
}

/**
 * What to offer at `pos`: keys, enum values, ids, or snippets.
 *
 * `null` when the document is not CALM, or the cursor is nowhere useful.
 */
export function offersAt(text: string, pos: number, explicit = false): Offer[] | null {
  const analysis = analyse(text);
  if (!analysis.isCalm) return null;
  const context = contextAt(text, pos);
  if (!context) return null;
  const vocabulary = VOCABULARY[analysis.release] ?? VOCABULARY[DEFAULT_RELEASE];
  const token = context.token;
  const from = token ? token.from + 1 : pos;
  const to = token ? (token.closed ? token.to - 1 : pos) : pos;
  const replaceTo = token ? (token.closed ? token.to : pos) : pos;
  // In a string, the opening quote stays and the offer closes it.
  const quoted = (value: string, suffix = "") =>
    (token ? "" : '"') + JSON.stringify(value).slice(1, -1) + '"' + suffix;
  if (!token && !explicit && context.role !== "item") {
    // Outside a string, wait for a quote or an explicit request, so typing
    // punctuation never pops a list.
    return null;
  }

  if (context.role === "key") {
    const kind = objectKind(context.path);
    if (!kind) return null;
    const required = new Set(vocabulary.required[kind] ?? []);
    const after = text.slice(token ? token.to : pos).match(/^\s*:/) !== null;
    return (vocabulary.objects[kind] ?? [])
      .filter((key) => !context.siblings.includes(key))
      .map((key) => ({
        label: key,
        apply: quoted(key, after ? "" : ": "),
        from,
        to,
        replaceTo,
        detail: required.has(key) ? `${kind}, required` : kind,
        type: "property" as const,
      }));
  }

  const enumValues = context.role === "value" && context.key ? vocabulary.enums[context.key] : undefined;
  if (enumValues) {
    return enumValues.map((value) => ({
      label: value,
      apply: quoted(value),
      from,
      to,
      replaceTo,
      detail: context.key ?? undefined,
      type: "enum" as const,
    }));
  }

  const idKind = idKindForValue(context);
  if (idKind) {
    const seen = new Set<string>();
    return analysis.definitions
      .filter((d) => d.kind === idKind && !seen.has(d.id) && seen.add(d.id))
      .map((d) => ({
        label: d.id,
        apply: quoted(d.id),
        from,
        to,
        replaceTo,
        detail: [d.nodeType, d.name].filter(Boolean).join(" · ") || idKind,
        type: "variable" as const,
      }));
  }

  if (context.role === "item" && !token) {
    return snippetsFor(shape(context.path), analysis, vocabulary, pos);
  }
  return null;
}

/** New objects for an array, with ids and required keys as fields. */
function snippetsFor(
  arrayShape: string,
  analysis: Analysis,
  vocabulary: ReleaseVocabulary,
  pos: number,
): Offer[] | null {
  const node = (id: string) => analysis.definitions.find((d) => d.kind === "node")?.id ?? id;
  const offer = (label: string, detail: string, snippet: string): Offer => ({
    label,
    apply: "",
    from: pos,
    to: pos,
    replaceTo: pos,
    detail,
    type: "snippet",
    snippet,
  });
  if (arrayShape === "nodes") {
    const types = vocabulary.enums["node-type"] ?? ["service"];
    return [
      offer(
        "node",
        "new node",
        [
          "{",
          '\t"unique-id": "${new-node}",',
          `\t"node-type": "\${${types.includes("service") ? "service" : types[0]}}",`,
          '\t"name": "${Name}",',
          '\t"description": "${Description}"',
          "}",
        ].join("\n"),
      ),
    ];
  }
  if (arrayShape === "relationships") {
    const a = node("source-node");
    return [
      offer(
        "connects",
        "new relationship",
        [
          "{",
          '\t"unique-id": "${new-relationship}",',
          '\t"description": "${Description}",',
          '\t"relationship-type": {',
          '\t\t"connects": {',
          `\t\t\t"source": { "node": "\${${a}}" },`,
          '\t\t\t"destination": { "node": "${destination-node}" }',
          "\t\t}",
          "\t}",
          "}",
        ].join("\n"),
      ),
      offer(
        "interacts",
        "new relationship",
        [
          "{",
          '\t"unique-id": "${new-relationship}",',
          '\t"description": "${Description}",',
          '\t"relationship-type": {',
          '\t\t"interacts": { "actor": "${actor}", "nodes": ["${node}"] }',
          "\t}",
          "}",
        ].join("\n"),
      ),
      ...(["deployed-in", "composed-of"] as const).map((type) =>
        offer(
          type,
          "new relationship",
          [
            "{",
            '\t"unique-id": "${new-relationship}",',
            '\t"description": "${Description}",',
            '\t"relationship-type": {',
            `\t\t"${type}": { "container": "\${container}", "nodes": ["\${node}"] }`,
            "\t}",
            "}",
          ].join("\n"),
        ),
      ),
    ];
  }
  if (arrayShape === "flows") {
    return [
      offer(
        "flow",
        "new flow",
        [
          "{",
          '\t"unique-id": "${new-flow}",',
          '\t"name": "${Name}",',
          '\t"description": "${Description}",',
          '\t"transitions": []',
          "}",
        ].join("\n"),
      ),
    ];
  }
  if (arrayShape === "flows.#.transitions") {
    const rel = analysis.definitions.find((d) => d.kind === "relationship")?.id ?? "relationship";
    return [
      offer(
        "transition",
        "new step",
        [
          "{",
          `\t"relationship-unique-id": "\${${rel}}",`,
          '\t"sequence-number": ${1},',
          '\t"description": "${Description}"',
          "}",
        ].join("\n"),
      ),
    ];
  }
  return null;
}
