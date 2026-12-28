// The small signs an element or a line can carry (`c4studio.glyph`,
// PP-368): a disc for what state it is in, a square for what changed.
// Paths, not characters, so no font can draw them differently.

import { group, prim, round, type Prim } from "./drawing";
import type { GlyphMarks } from "./notation";

/** How wide a glyph's disc or square is. */
export const GLYPH_SIZE = 16;
const INK = "#111827";

/** Each sign round 0,0, and what it says. */
const STATES: Record<string, { title: string; d: string; dot?: [number, number] }> = {
  "?": {
    title: "Not yet named",
    d: "M -2.4 -2.1 A 2.4 2.4 0 1 1 0.9 0.1 Q 0 0.6 0 1.7",
    dot: [0, 4],
  },
  hourglass: {
    title: "Interim",
    d:
      "M -3.2 -4.2 H 3.2 M -3.2 4.2 H 3.2 " +
      "M -2.4 -4.2 C -2.4 -1.4 2.4 1.4 2.4 4.2 M 2.4 -4.2 C 2.4 -1.4 -2.4 1.4 -2.4 4.2",
  },
  cross: { title: "Retiring", d: "M -2.8 -2.8 L 2.8 2.8 M 2.8 -2.8 L -2.8 2.8" },
};
const CHANGES: Record<string, { title: string; d: string }> = {
  "+": { title: "Added", d: "M -4 0 H 4 M 0 -4 V 4" },
  "~": { title: "Changed", d: "M -4 1 C -3 -2.2 -1.4 -2.2 0 0 S 3 2.2 4 -1" },
  "-": { title: "Removed", d: "M -4 0 H 4" },
};

const at = (cx: number, cy: number) => ({ transform: `translate(${round(cx)} ${round(cy)})` });
const line = { fill: "none", strokeLinecap: "round", strokeLinejoin: "round" };

/** The state disc, centred on `cx`,`cy`. */
export function stateGlyph(marks: GlyphMarks | undefined, cx: number, cy: number): Prim[] {
  const sign = STATES[marks?.state ?? ""];
  if (!sign) return [];
  return [
    group({ className: "c4-glyph", ...at(cx, cy) }, [
      prim("title", {}, sign.title),
      prim("circle", { r: (GLYPH_SIZE - 1) / 2, fill: "#ffffff", stroke: INK, strokeWidth: 1 }),
      prim("path", { d: sign.d, stroke: INK, strokeWidth: 1.4, ...line }),
      ...(sign.dot ? [prim("circle", { cx: sign.dot[0], cy: sign.dot[1], r: 0.9, fill: INK })] : []),
    ]),
  ];
}

/** The change square, centred on `cx`,`cy`. */
export function changeGlyph(marks: GlyphMarks | undefined, cx: number, cy: number): Prim[] {
  const sign = CHANGES[marks?.change ?? ""];
  if (!sign) return [];
  const half = GLYPH_SIZE / 2;
  return [
    group({ className: "c4-glyph", ...at(cx, cy) }, [
      prim("title", {}, sign.title),
      prim("rect", { x: -half, y: -half, width: GLYPH_SIZE, height: GLYPH_SIZE, rx: 2, fill: INK }),
      prim("path", { d: sign.d, stroke: "#ffffff", strokeWidth: 1.8, ...line }),
    ]),
  ];
}
