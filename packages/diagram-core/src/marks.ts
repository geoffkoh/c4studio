// What an element's own properties put on its box, over the drawing its
// style makes (PP-367 on). None of it takes room from the box's text: it
// sits on the outline, so both renderers draw it last.

import { BOX_PILL, badgeRow } from "./badges";
import type { Prim } from "./drawing";
import type { ElementMarks } from "./notation";
import { changeGlyph, GLYPH_SIZE, stateGlyph } from "./glyphs";
import { nodeWidth, textBelow } from "./nodeMetrics";
import { outlineOf, type Box } from "./outlines";
import { glyphCentre, topCorner, type ShapeData } from "./shapes";

export interface MarkedData extends ShapeData {
  marks?: ElementMarks;
}
/** Whether there is anything to draw. */
export const hasMarks = (data: MarkedData): boolean =>
  Boolean(data.marks?.badges?.length || data.marks?.glyph);

const HALF = GLYPH_SIZE / 2;
const GAP = 4;

/** Where a perspective's badge starts on the top edge: past a round
    corner, and past a change glyph, which it would otherwise cover. */
export function perspectiveInset(data: MarkedData, box?: { width: number; height: number }): number {
  if (textBelow(data)) return 0;
  const own = box && outlineOf(data.shape);
  if (!own) return data.marks?.glyph?.change ? 8 + GLYPH_SIZE : 8;
  const whole = { x: 0, y: 0, ...box };
  const { left, dy } = own.glyph(whole, HALF);
  const beside = data.marks?.glyph?.change && dy < box.height / 2 ? left + HALF : 0;
  return Math.max(8, own.top(whole).left, beside);
}

/**
 * The marks on a box. `box` is the box itself, without a person's head.
 * `taken` is how much of the top edge a perspective's badge already uses,
 * from the left.
 */
export function markPrims(data: MarkedData, box: Box, taken = 0): Prim[] {
  const corner = topCorner(data, box);
  const glyph = data.marks?.glyph;
  const { left, right, dy, dyRight = dy } = glyphCentre(data, box, HALF);
  // Badges stop short of a glyph in the same corner.
  const disc = glyph?.state && dyRight < box.height / 2 ? right + HALF + GAP : 0;
  const end = box.x + box.width - Math.max(corner.right, 8, disc);
  // A small shape with its text under it: over its middle, as wide as they are.
  const below = textBelow(data);
  const row = badgeRow(
    data.marks?.badges,
    BOX_PILL,
    data.notation?.badgesColor,
    below ? nodeWidth(data) : end - box.x - Math.max(corner.left, 8) - taken,
  );
  return [
    ...changeGlyph(glyph, box.x + left, box.y + dy),
    ...stateGlyph(glyph, box.x + box.width - right, box.y + dyRight),
    ...row.prims(
      corner.centred || below ? box.x + (box.width - row.width) / 2 : end - row.width,
      box.y + corner.drop,
    ),
  ];
}

/** A boundary's marks, in a row on its top edge: its corners hold its
    label, or the Studio's collapse control. */
export function boundaryMarkPrims(data: MarkedData, box: Box): Prim[] {
  const glyph = data.marks?.glyph;
  const row = badgeRow(data.marks?.badges, BOX_PILL, data.notation?.badgesColor, box.width / 2);
  let at = box.x + box.width - 14;
  const place = (width: number): number => {
    at -= width;
    const left = at;
    at -= GAP;
    return left;
  };
  return [
    ...(glyph?.state ? stateGlyph(glyph, place(GLYPH_SIZE) + HALF, box.y) : []),
    ...(row.width ? row.prims(place(row.width), box.y) : []),
    ...(glyph?.change ? changeGlyph(glyph, place(GLYPH_SIZE) + HALF, box.y) : []),
  ];
}
