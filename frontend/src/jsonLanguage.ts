// CodeMirror 6 language support for JSON, with FINOS CALM emphasis (PP-296).
//
// A StreamLanguage, like the DSL's: `@codemirror/lang-json` would be a new
// dependency, and colour is all the editor needs from it. It paints through
// the same `dsl-*` classes (`dslHighlighting`), so the colours stay defined
// once, in index.css.
//
// Every JSON file gets keys, strings, numbers and literals. On top of that,
// CALM's structure stands out: its structural keys are keywords, a
// `unique-id` and the ids that refer back to one are definitions, and a
// `node-type` is a type. In a Structurizr JSON workspace or a lint config
// those keys rarely occur, and where one does the colour is only emphasis.

import { StreamLanguage } from "@codemirror/language";
import type { StringStream } from "@codemirror/language";
import { tags } from "@lezer/highlight";

/** CALM's structural keys, from the 1.x meta-schema. */
export const CALM_KEYS: ReadonlySet<string> = new Set([
  "$schema",
  "unique-id",
  "node-type",
  "relationship-type",
  "nodes",
  "relationships",
  "flows",
  "controls",
  "interfaces",
  "metadata",
  "adrs",
  "details",
  "detailed-architecture",
  "connects",
  "interacts",
  "deployed-in",
  "composed-of",
  "options",
  "source",
  "destination",
  "container",
  "actor",
  "transitions",
  "requirement-url",
  "config-url",
]);

/** Keys whose string value (or array of strings) names a node or interface. */
const ID_KEYS: ReadonlySet<string> = new Set([
  "unique-id",
  "node",
  "nodes",
  "actor",
  "container",
  "interfaces",
  "relationship-unique-id",
]);

/** Keys whose string value is a CALM type. */
const TYPE_KEYS: ReadonlySet<string> = new Set(["node-type"]);

type Frame = { kind: "object"; key: string | null } | { kind: "array"; key: string | null };

interface JsonState {
  /** Open objects and arrays, innermost last; each remembers its key. */
  stack: Frame[];
}

export type JsonTokenClass =
  | "key"
  | "calmKey"
  | "string"
  | "id"
  | "type"
  | "number"
  | "literal"
  | "bracket"
  | "punctuation";

const STRING = /^"(?:[^"\\]|\\.)*"/;
const NUMBER = /^-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?/;
const LITERAL = /^(?:true|false|null)\b/;

/** The key a value at this point belongs to: the object's, or the array's. */
function contextKey(state: JsonState): string | null {
  const top = state.stack[state.stack.length - 1];
  return top ? top.key : null;
}

/** Classify a string value by the key it sits under. */
function valueClass(key: string | null): JsonTokenClass {
  if (key !== null && ID_KEYS.has(key)) return "id";
  if (key !== null && TYPE_KEYS.has(key)) return "type";
  return "string";
}

function token(stream: StringStream, state: JsonState): JsonTokenClass | null {
  if (stream.eatSpace()) return null;
  const top = state.stack[state.stack.length - 1];

  if (stream.match(STRING)) {
    if (top?.kind === "object" && stream.match(/^\s*:/, false)) {
      // The key as written, quotes off. CALM's keys carry no escapes, so
      // the raw text is what the sets above are compared with.
      const key = stream.current().slice(1, -1);
      top.key = key;
      return CALM_KEYS.has(key) ? "calmKey" : "key";
    }
    return valueClass(contextKey(state));
  }
  if (stream.peek() === '"') {
    // Unterminated: paint to the end of the line, as the DSL does, rather
    // than leaving the quote bare while the closing one is being typed.
    stream.skipToEnd();
    return "string";
  }
  if (stream.match(NUMBER)) return "number";
  if (stream.match(LITERAL)) return "literal";

  const ch = stream.next();
  if (ch === "{") {
    state.stack.push({ kind: "object", key: null });
    return "bracket";
  }
  if (ch === "[") {
    // An array's strings take the key it is the value of.
    state.stack.push({ kind: "array", key: contextKey(state) });
    return "bracket";
  }
  if (ch === "}" || ch === "]") {
    state.stack.pop();
    return "bracket";
  }
  if (ch === "," && top?.kind === "object") top.key = null;
  return ch === "," || ch === ":" ? "punctuation" : null;
}

/** JSON, and FINOS CALM in particular, as a CodeMirror language. */
export const jsonLanguage = StreamLanguage.define<JsonState>({
  name: "json",
  startState: () => ({ stack: [] }),
  token,
  copyState: (state) => ({ stack: state.stack.map((frame) => ({ ...frame })) }),
  languageData: {
    closeBrackets: { brackets: ["[", "{", '"'] },
  },
  tokenTable: {
    key: tags.propertyName,
    calmKey: tags.keyword,
    string: tags.string,
    id: tags.definition(tags.variableName),
    type: tags.typeName,
    number: tags.number,
    literal: tags.bool,
    bracket: tags.bracket,
    punctuation: tags.punctuation,
  },
});
