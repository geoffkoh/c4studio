// What an element's own properties put on its box, over the drawing its
// style makes (PP-367 on). None of it takes room from the box's text: it
// sits on the outline, so both renderers draw it last.

import { BOX_PILL, badgeRow } from "./badges";
import type { Prim } from "./drawing";
import type { ElementMarks } from "./notation";
import { topCorner, type ShapeData } from "./shapes";

export interface MarkedData extends ShapeData {
  marks?: ElementMarks;
}

interface Box {
  x: number;
  y: number;
  width: number;
  height: number;
}

/** Whether there is anything to draw. */
export const hasMarks = (data: MarkedData): boolean => Boolean(data.marks?.badges?.length);

/**
 * The marks on a box. `box` is the box itself, without a person's head.
 * `taken` is how much of the top edge a perspective's badge already uses,
 * from the left.
 */
export function markPrims(data: MarkedData, box: Box, taken = 0): Prim[] {
  const { inset, drop } = topCorner(data, box);
  const right = box.x + box.width - Math.max(inset, 8);
  const row = badgeRow(
    data.marks?.badges,
    BOX_PILL,
    data.notation?.badgesColor,
    right - box.x - Math.max(inset, 8) - taken,
  );
  return row.prims(right - row.width, box.y + drop);
}

/** A boundary's badges, on its top edge. */
export function boundaryMarkPrims(data: MarkedData, box: Box): Prim[] {
  const row = badgeRow(data.marks?.badges, BOX_PILL, data.notation?.badgesColor, box.width / 2);
  return row.prims(box.x + box.width - 14 - row.width, box.y);
}
