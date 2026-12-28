// What an element's own properties put on its box, over the drawing its
// style makes (PP-367 on). None of it takes room from the box's text: it
// sits on the outline, so both renderers draw it last.

import { BOX_PILL, badgeRow } from "./badges";
import type { Prim } from "./drawing";
import type { ElementMarks } from "./notation";
import { changeGlyph, GLYPH_SIZE, stateGlyph } from "./glyphs";
import { glyphCentre, topCorner, type ShapeData } from "./shapes";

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
export const hasMarks = (data: MarkedData): boolean => 
  Boolean(data.marks?.badges?.length || data.marks?.glyph);

const HALF = GLYPH_SIZE / 2;
const GAP = 4;

/** Where a perspective's badge starts on the top edge: past a change
    glyph, which it would otherwise cover. */
export const perspectiveInset = (data: MarkedData): number =>
  data.marks?.glyph?.change ? 8 + GLYPH_SIZE : 8;

/**
 * The marks on a box. `box` is the box itself, without a person's head.
 * `taken` is how much of the top edge a perspective's badge already uses,
 * from the left.
 */
export function markPrims(data: MarkedData, box: Box, taken = 0): Prim[] {
  const { inset, drop, centred } = topCorner(data, box);
  const glyph = data.marks?.glyph;
  const { dx, dy } = glyphCentre(data, box, HALF);
  const discLeft = dx + HALF + GAP;
  // Badges stop short of a glyph in the same corner.
  const right = box.x + box.width - Math.max(inset, 8, glyph?.state && dy < box.height / 2 ? discLeft : 0);
  const row = badgeRow(
    data.marks?.badges,
    BOX_PILL,
    data.notation?.badgesColor,
    right - box.x - Math.max(inset, 8) - taken,
  );
  return [
    ...changeGlyph(glyph, box.x + dx, box.y + dy),
    ...stateGlyph(glyph, box.x + box.width - dx, box.y + dy),
    ...row.prims(
      centred ? box.x + (box.width - row.width) / 2 : right - row.width,
      box.y + drop,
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
