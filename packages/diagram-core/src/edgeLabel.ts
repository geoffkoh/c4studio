// A line's label with what its relationship's properties add: badges after
// the first line (PP-367). `c4 render` paints it, the Studio's label is
// built from the same rows, and both layout engines reserve its size.

import { LINE_PILL, badgeRow } from "./badges";
import { group, type Prim } from "./drawing";
import {
  EDGE_LABEL_INSET_X,
  EDGE_LABEL_LEADING,
  EDGE_LABEL_SIZE,
  edgeLabelBox,
  measureText,
} from "./nodeMetrics";
import type { RelationshipMarks, RelationshipNotation } from "./notation";

/** Between a label's text and what follows it. */
export const LABEL_GAP = 6;

export interface EdgeLabelData {
  label?: string;
  marks?: RelationshipMarks;
  notation?: RelationshipNotation;
}

/** Whether the line has a label to draw, words or not. */
export const hasLabel = (data: EdgeLabelData): boolean =>
  Boolean(data.label || data.marks?.badges?.length);

export interface EdgeLabelLayout {
  /** Whether anything but the words is drawn. */
  marked: boolean;
  lines: string[];
  /** How wide what follows the first line is, its gap included. */
  after: number;
  /** What follows the first line, from `x`, its middle on `y`. */
  afterPrims: (x: number, y: number) => Prim[];
  width: number;
  height: number;
}

export function edgeLabelLayout(data: EdgeLabelData): EdgeLabelLayout {
  const box = data.label
    ? edgeLabelBox(data.label)
    : { lines: [""], width: 2 * EDGE_LABEL_INSET_X, height: EDGE_LABEL_LEADING + 4 };
  const row = badgeRow(data.marks?.badges, LINE_PILL, data.notation?.badgesColor);
  const gap = row.width && data.label ? LABEL_GAP : 0;
  const after = row.width + gap;
  const first = measureText(box.lines[0], EDGE_LABEL_SIZE) + after;
  return {
    marked: after > 0,
    lines: box.lines,
    after,
    afterPrims: (x, y) => (after ? [group({}, row.prims(x + gap, y))] : []),
    width: Math.max(box.width, first + 2 * EDGE_LABEL_INSET_X),
    height: box.height,
  };
}
