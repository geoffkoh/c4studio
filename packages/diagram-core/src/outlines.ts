// The shapes `c4studio.shape` adds to Structurizr's own (PP-369 on).
//
// Each is one entry here: its outline as a path, what its corners leave for
// marks and controls, and how far its edge is from the box a line is routed
// to. The room its text needs is in `nodeMetrics.ts`, with every other
// shape's. Both renderers draw them from the path, so the Studio has no CSS
// of its own for them.

import { round } from "./drawing";
import type { Gap, Side } from "./orthogonal";

export interface Box {
  x: number;
  y: number;
  width: number;
  height: number;
}

export interface Outline {
  /** The closed outline. `scale` shrinks what does not follow the box's
      size, such as a notch, for the legend's swatch. */
  path(box: Box, scale?: number): string;
  /** Lines drawn inside it. */
  lines?(box: Box, scale?: number): string;
  /** How far the outline is inside the box, at a point on one side. */
  gap: Gap;
  /** Where its flat top edge starts and ends, from the box's sides. */
  top(box: Box): { left: number; right: number };
  /** Centres for a glyph `half` its size across, from each side and the top. */
  glyph(box: Box, half: number): { left: number; right: number; dy: number };
  /** Extra room the Studio's corner buttons leave, from each side. */
  controls: { left: number; right: number };
  /** The legend swatch's height, as a share of its width. */
  swatch: number;
}

const r = round;

/** How far a circle's edge has moved in, `along` from where it starts. */
const arc = (radius: number, along: number): number =>
  along >= radius ? 0 : radius - Math.sqrt(Math.max(0, radius ** 2 - (radius - along) ** 2));

const pill: Outline = {
  path({ x, y, width, height }) {
    const radius = Math.min(height, width) / 2;
    const turn = `A ${r(radius)} ${r(radius)} 0 0 1`;
    return (
      `M ${r(x + radius)} ${r(y)} L ${r(x + width - radius)} ${r(y)} ` +
      `${turn} ${r(x + width - radius)} ${r(y + height)} ` +
      `L ${r(x + radius)} ${r(y + height)} ${turn} ${r(x + radius)} ${r(y)} Z`
    );
  },
  gap(side: Side, at, { width, height }) {
    const radius = Math.min(height, width) / 2;
    const length = side === "left" || side === "right" ? height : width;
    return arc(radius, Math.min(at, length - at));
  },
  top: ({ width, height }) => {
    const radius = Math.min(height, width) / 2;
    return { left: radius, right: radius };
  },
  // In the round ends, beside the text.
  glyph: ({ height }, half) => ({ left: half + 4, right: half + 4, dy: height / 2 }),
  controls: { left: 14, right: 14 },
  swatch: 0.6,
};

const OUTLINES: Record<string, Outline> = { Pill: pill };

/** The drawing for one of these shapes; undefined for Structurizr's own. */
export const outlineOf = (shape: string | undefined): Outline | undefined =>
  OUTLINES[shape ?? ""];

/** `box` as a line's end sees it: with its outline, where that is not the
    box itself. */
export function endRect<T extends Box>(box: T, shape: string | undefined): T & { gap?: Gap } {
  const outline = outlineOf(shape);
  return outline ? { ...box, gap: outline.gap } : box;
}
