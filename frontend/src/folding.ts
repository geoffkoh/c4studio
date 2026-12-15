// Code folding for the source editor, DSL and JSON alike (PP-299).
//
// Both languages are StreamLanguages, which give CodeMirror tokens but no
// tree of blocks to fold, so the fold points come from brackets: a line
// that opens a `{` (DSL, JSON) or `[` (JSON) closed on a later line folds
// up to the closing bracket. The matching is CodeMirror's own
// `matchBrackets`, the one the editor already uses to highlight a pair,
// which skips any bracket whose token type differs from the opening one's —
// so a `{` in a string, a comment or a DSL text block neither opens a fold
// nor closes one.

import {
  codeFolding,
  ensureSyntaxTree,
  foldGutter,
  foldService,
  matchBrackets,
  syntaxTree,
} from "@codemirror/language";
import type { EditorState, Extension } from "@codemirror/state";
import { EditorView } from "@codemirror/view";

/** Scan this far for a closing bracket: past any block a person writes. */
const MAX_SCAN = 2_000_000;

/** Parse this long, at most, to find where strings and comments are. */
const PARSE_BUDGET_MS = 50;

/** How many opening brackets on one line to try, rightmost first. */
const MAX_CANDIDATES = 4;

/** The node types an opening bracket may have: unstyled (DSL) or `bracket` (JSON). */
function isStructural(state: EditorState, pos: number): boolean {
  const tree = ensureSyntaxTree(state, state.doc.length, PARSE_BUDGET_MS) ?? syntaxTree(state);
  const type = tree.resolveInner(pos, 1).type;
  return type.isTop || type.name === "bracket";
}

/**
 * The range to fold for a line, if it opens a block closed on a later line.
 *
 * The rightmost unclosed opening bracket wins, so `"nodes": [ {` folds the
 * object and a line that opens and closes `{ }` before opening another
 * folds the last one.
 */
export function bracketFoldRange(
  state: EditorState,
  lineStart: number,
  lineEnd: number,
): { from: number; to: number } | null {
  const text = state.sliceDoc(lineStart, lineEnd);
  let tried = 0;
  for (let i = text.length - 1; i >= 0 && tried < MAX_CANDIDATES; i--) {
    const ch = text[i];
    if (ch !== "{" && ch !== "[") continue;
    const pos = lineStart + i;
    if (!isStructural(state, pos)) continue;
    tried++;
    const match = matchBrackets(state, pos, 1, { maxScanDistance: MAX_SCAN });
    if (!match?.matched || !match.end) continue;
    // Closed on this line: nothing to fold here, try a bracket further left.
    if (match.end.from <= lineEnd) continue;
    return { from: pos + 1, to: match.end.from };
  }
  return null;
}

/** Folding for the editor: fold points, the gutter, and its look. */
export const editorFolding: Extension = [
  foldService.of(bracketFoldRange),
  codeFolding({ placeholderText: "…" }),
  foldGutter({ openText: "▾", closedText: "▸" }),
  EditorView.theme({
    ".cm-foldGutter .cm-gutterElement": {
      padding: "0 4px 0 2px",
      cursor: "pointer",
      color: "#b3bcc7",
    },
    ".cm-foldGutter .cm-gutterElement:hover": { color: "var(--text)" },
    ".cm-foldPlaceholder": {
      backgroundColor: "rgba(0, 120, 212, 0.1)",
      border: "1px solid rgba(0, 120, 212, 0.3)",
      borderRadius: "3px",
      color: "var(--muted)",
      padding: "0 4px",
      margin: "0 2px",
    },
  }),
];
