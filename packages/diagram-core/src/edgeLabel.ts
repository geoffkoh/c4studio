// A line's label with what its relationship's properties add: badges after
// the first line (PP-367). `c4 render` paints it, the Studio's label is
// built from the same rows, and both layout engines reserve its size.

import { LINE_PILL, badgeRow } from "./badges";
import { group, round, type Prim } from "./drawing";
import { changeGlyph, GLYPH_SIZE, stateGlyph } from "./glyphs";
import {
  EDGE_LABEL_INSET_X,
  EDGE_LABEL_LEADING,
  edgeLabelBox,
  edgeLabelType,
  measureText,
  type EdgeLabelType,
} from "./nodeMetrics";
import type { RelationshipMarks, RelationshipNotation } from "./notation";

/** Between a label's text and what follows it. */
export const LABEL_GAP = 6;

export interface EdgeLabelData {
  label?: string;
  marks?: RelationshipMarks;
  notation?: RelationshipNotation;
  /** The style's `fontSize` and `width`, as written. */
  styleFontSize?: number;
  styleWidth?: number;
}

/** The colour the style chose for the label's words, if it did. */
export const labelColour = (data: EdgeLabelData, line: string): string | undefined =>
  data.notation?.labelColor === "line" ? line : data.notation?.labelColor;

/** A glyph beside words is no taller than their line. */
const SMALL = EDGE_LABEL_LEADING / GLYPH_SIZE;
const GLYPH_GAP = 3;

/** The line's glyphs in a row from `x`, their middle on `y`. */
function glyphRow(marks: RelationshipMarks | undefined, scale: number) {
  const drawn = [changeGlyph, stateGlyph].filter((glyph) => glyph(marks?.glyph, 0, 0).length);
  const size = GLYPH_SIZE * scale;
  return {
    width: drawn.length ? drawn.length * (size + GLYPH_GAP) - GLYPH_GAP : 0,
    prims: (x: number, y: number): Prim[] =>
      drawn.map((glyph, i) => {
        const cx = x + i * (size + GLYPH_GAP) + size / 2;
        return group(
          { transform: `translate(${round(cx)} ${round(y)}) scale(${scale})` },
          glyph(marks?.glyph, 0, 0),
        );
      }),
  };
}

/** Whether the line has a label to draw, words or not. */
export const hasLabel = (data: EdgeLabelData): boolean =>
  Boolean(data.label || data.marks?.badges?.length || data.marks?.glyph);

export interface EdgeLabelLayout {
  /** Whether anything but the words is drawn. */
  marked: boolean;
  /** A glyph alone, which is drawn on the line without a box. */
  bare: boolean;
  type: EdgeLabelType;
  lines: string[];
  /** How wide what follows the first line is, its gap included. */
  after: number;
  /** What follows the first line, from `x`, its middle on `y`. */
  afterPrims: (x: number, y: number) => Prim[];
  width: number;
  height: number;
}

export function edgeLabelLayout(data: EdgeLabelData): EdgeLabelLayout {
  const type = edgeLabelType(data);
  if (data.marks?.glyph && !data.label && !data.marks.badges?.length) {
    const alone = glyphRow(data.marks, 1);
    return {
      marked: true,
      bare: true,
      type,
      lines: [""],
      after: alone.width,
      afterPrims: alone.prims,
      width: alone.width,
      height: GLYPH_SIZE,
    };
  }
  const box = data.label
    ? edgeLabelBox(data.label, type)
    : { lines: [""], width: 2 * EDGE_LABEL_INSET_X, height: type.leading + 4 };
  const row = badgeRow(data.marks?.badges, LINE_PILL, data.notation);
  const signs = glyphRow(data.marks, SMALL);
  const gap = (row.width || signs.width) && data.label ? LABEL_GAP : 0;
  const between = row.width && signs.width ? GLYPH_GAP : 0;
  const after = gap + signs.width + between + row.width;
  const first = measureText(box.lines[0], type.size) + after;
  return {
    marked: after > 0,
    bare: false,
    type,
    lines: box.lines,
    after,
    afterPrims: (x, y) => [
      ...signs.prims(x + gap, y),
      ...(row.width ? [group({}, row.prims(x + gap + signs.width + between, y))] : []),
    ],
    width: Math.max(box.width, first + 2 * EDGE_LABEL_INSET_X),
    height: box.height,
  };
}
