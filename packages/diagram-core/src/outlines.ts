// The shapes `c4studio.shape` adds to Structurizr's own (PP-369 on), and
// its diamond.
//
// Each is one entry here: its outline as a path, what its corners leave for
// marks and controls, and how far its edge is from the box a line is routed
// to. The room its text needs is in `nodeMetrics.ts`, with every other
// shape's. Both renderers draw them from the path, so the Studio has no CSS
// of its own for them.

import { round } from "./drawing";
import { shapeBox, textBelow, type NodeTextData } from "./nodeMetrics";
import type { Gap, Rect, Side } from "./orthogonal";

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
  /** Parts of it drawn darker, each by how much. */
  shades?(box: Box, scale?: number): { d: string; opacity: number }[];
  /** Lines drawn inside it. */
  lines?(box: Box, scale?: number): string;
  /** How far the outline is inside the box, at a point on one side. */
  gap: Gap;
  /** Where its flat top edge starts and ends, from the box's sides. */
  top(box: Box): { left: number; right: number };
  /** Centres for a glyph `half` its size across, from each side and the top;
      `dyRight` when the right-hand one is not level with the left. */
  glyph(
    box: Box,
    half: number,
  ): { left: number; right: number; dy: number; dyRight?: number };
  /** Extra room the Studio's corner buttons leave, from each side. */
  controls: { left: number; right: number; top?: number };
  /** The legend swatch's height, as a share of its width. */
  swatch: number;
  /** The swatch's `scale`, when the usual one leaves too little to see. */
  swatchScale?: number;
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

/** A closed path through `points`. */
const polygon = (points: [number, number][]): string =>
  `M ${points.map(([px, py]) => `${r(px)} ${r(py)}`).join(" L ")} Z`;

/** How far a chevron's point sticks out, and its notch goes in. */
const NOTCH = 16;

const chevron: Outline = {
  path({ x, y, width, height }, scale = 1) {
    const [notch, middle] = [NOTCH * scale, y + height / 2];
    return polygon([
      [x, y],
      [x + width - notch, y],
      [x + width, middle],
      [x + width - notch, y + height],
      [x, y + height],
      [x + notch, middle],
    ]);
  },
  gap(side: Side, at, { width, height }) {
    // 0 in the middle, 1 at the top and bottom edges.
    const fromMiddle = Math.min(1, Math.abs(at - height / 2) / (height / 2));
    if (side === "left") return NOTCH * (1 - fromMiddle);
    if (side === "right") return NOTCH * fromMiddle;
    return Math.max(0, (at - (width - NOTCH)) / NOTCH) * (height / 2);
  },
  top: () => ({ left: 8, right: NOTCH }),
  // Clear of the notch as far down as the glyph goes, and of the slant at
  // its top.
  glyph: ({ height }, half) => ({
    left: 3 + half + (NOTCH * (3 + 2 * half)) / (height / 2),
    right: 2 + half + NOTCH * (1 - 3 / (height / 2)),
    dy: half + 3,
  }),
  controls: { left: 6, right: 14 },
  swatch: 0.7,
};

/** A document's rounded corners, and its folded one. */
const PAGE_RADIUS = 10;
const FOLD = 16;

const document: Outline = {
  path({ x, y, width, height }, scale = 1) {
    const [radius, fold] = [PAGE_RADIUS * scale, FOLD * scale];
    const turn = `A ${r(radius)} ${r(radius)} 0 0 1`;
    const [right, bottom] = [x + width, y + height];
    return (
      `M ${r(x + radius)} ${r(y)} L ${r(right - fold)} ${r(y)} L ${r(right)} ${r(y + fold)} ` +
      `L ${r(right)} ${r(bottom - radius)} ${turn} ${r(right - radius)} ${r(bottom)} ` +
      `L ${r(x + radius)} ${r(bottom)} ${turn} ${r(x)} ${r(bottom - radius)} ` +
      `L ${r(x)} ${r(y + radius)} ${turn} ${r(x + radius)} ${r(y)} Z`
    );
  },
  lines({ x, y, width }, scale = 1) {
    const [from, fold] = [x + width - FOLD * scale, FOLD * scale];
    return `M ${r(from)} ${r(y)} L ${r(from)} ${r(y + fold)} L ${r(x + width)} ${r(y + fold)}`;
  },
  gap(side: Side, at, { width, height }) {
    if (side === "top" && at > width - FOLD) return at - (width - FOLD);
    if (side === "right" && at < FOLD) return FOLD - at;
    const length = side === "left" || side === "right" ? height : width;
    return arc(PAGE_RADIUS, Math.min(at, length - at));
  },
  top: () => ({ left: PAGE_RADIUS, right: FOLD }),
  // The right-hand one goes under the fold.
  glyph: (_box, half) => ({
    left: half + 3,
    right: half + 3,
    dy: half + 3,
    dyRight: FOLD + half + 2,
  }),
  controls: { left: 0, right: 12 },
  swatch: 0.95,
};

/** How far a parallelogram's top edge leans over its bottom one. */
const SKEW = 12;

const parallelogram: Outline = {
  path({ x, y, width, height }, scale = 1) {
    const skew = SKEW * scale;
    return polygon([
      [x + skew, y],
      [x + width, y],
      [x + width - skew, y + height],
      [x, y + height],
    ]);
  },
  gap(side: Side, at, { width, height }) {
    if (side === "left") return SKEW * (1 - at / height);
    if (side === "right") return (SKEW * at) / height;
    const over = side === "top" ? SKEW - at : at - (width - SKEW);
    return (Math.max(0, over) / SKEW) * height;
  },
  top: () => ({ left: SKEW, right: 8 }),
  // Clear of the slant at the glyph's top on the left, its foot on the right.
  glyph: ({ height }, half) => ({
    left: 2 + half + SKEW * (1 - 3 / height),
    right: 3 + half + (SKEW * (3 + 2 * half)) / height,
    dy: half + 3,
  }),
  controls: { left: 10, right: 8 },
  swatch: 0.7,
};

/** A card's corners, and how far in its rule is. */
const CARD_RADIUS = 2;
const RULE = 7;

const card: Outline = {
  path({ x, y, width, height }) {
    const radius = CARD_RADIUS;
    const turn = `A ${radius} ${radius} 0 0 1`;
    const [right, bottom] = [x + width, y + height];
    return (
      `M ${r(x + radius)} ${r(y)} L ${r(right - radius)} ${r(y)} ${turn} ${r(right)} ${r(y + radius)} ` +
      `L ${r(right)} ${r(bottom - radius)} ${turn} ${r(right - radius)} ${r(bottom)} ` +
      `L ${r(x + radius)} ${r(bottom)} ${turn} ${r(x)} ${r(bottom - radius)} ` +
      `L ${r(x)} ${r(y + radius)} ${turn} ${r(x + radius)} ${r(y)} Z`
    );
  },
  lines({ x, y, height }, scale = 1) {
    // Never so close to a swatch's edge that the two read as one line.
    const at = x + Math.max(3.5, RULE * scale);
    return `M ${r(at)} ${r(y)} L ${r(at)} ${r(y + height)}`;
  },
  gap(side: Side, at, { width, height }) {
    const length = side === "left" || side === "right" ? height : width;
    return arc(CARD_RADIUS, Math.min(at, length - at));
  },
  top: () => ({ left: RULE, right: 8 }),
  glyph: (_box, half) => ({ left: RULE + 3 + half, right: half + 3, dy: half + 3 }),
  controls: { left: RULE, right: 0 },
  swatch: 0.8,
};

/** How deep a node's top and right faces are. */
export const NODE_DEPTH = 7;

/** Structurizr's and UML's node: a box seen from its corner. */
const machine: Outline = {
  path({ x, y, width, height }, scale = 1) {
    const deep = NODE_DEPTH * scale;
    const [right, bottom] = [x + width, y + height];
    return polygon([
      [x, y + deep],
      [x + deep, y],
      [right, y],
      [right, bottom - deep],
      [right - deep, bottom],
      [x, bottom],
    ]);
  },
  shades({ x, y, width, height }, scale = 1) {
    const deep = NODE_DEPTH * scale;
    const [right, bottom] = [x + width, y + height];
    const top = polygon([
      [x, y + deep],
      [x + deep, y],
      [right, y],
      [right - deep, y + deep],
    ]);
    const side = polygon([
      [right - deep, y + deep],
      [right, y],
      [right, bottom - deep],
      [right - deep, bottom],
    ]);
    return [
      { d: top, opacity: 0.06 },
      { d: side, opacity: 0.16 },
    ];
  },
  lines({ x, y, width, height }, scale = 1) {
    const deep = NODE_DEPTH * scale;
    const [edge, front] = [r(x + width - deep), r(y + deep)];
    return (
      `M ${r(x)} ${front} L ${edge} ${front} L ${edge} ${r(y + height)} ` +
      `M ${edge} ${front} L ${r(x + width)} ${r(y)}`
    );
  },
  gap(side: Side, at, { width, height }) {
    if (side === "left" || side === "top") return Math.max(0, NODE_DEPTH - at);
    const length = side === "right" ? height : width;
    return Math.max(0, at - (length - NODE_DEPTH));
  },
  top: () => ({ left: NODE_DEPTH + 1, right: 8 }),
  // On the front face.
  glyph: (_box, half) => ({
    left: half + 3,
    right: NODE_DEPTH + half + 3,
    dy: NODE_DEPTH + half + 3,
  }),
  controls: { left: 0, right: NODE_DEPTH, top: NODE_DEPTH },
  swatch: 0.9,
  swatchScale: 0.45,
};

/** Structurizr's diamond: a decision, or a process's gateway (PP-402). */
const diamond: Outline = {
  path: ({ x, y, width, height }) =>
    polygon([
      [x + width / 2, y],
      [x + width, y + height / 2],
      [x + width / 2, y + height],
      [x, y + height / 2],
    ]),
  gap(side: Side, at, { width, height }) {
    const [along, across] =
      side === "left" || side === "right" ? [height, width] : [width, height];
    return (across / 2) * Math.min(1, Math.abs(at - along / 2) / (along / 2));
  },
  top: ({ width }) => ({ left: width / 2, right: width / 2 }),
  // In its side points, clear of both slants.
  glyph: ({ width, height }, half) => {
    const slope = Math.atan2(height, width);
    const inset = half / Math.sin(slope) + 4;
    return { left: inset, right: inset, dy: height / 2 };
  },
  controls: { left: 0, right: 0 },
  swatch: 1,
};

const OUTLINES: Record<string, Outline> = {
  Card: card,
  Chevron: chevron,
  Diamond: diamond,
  Document: document,
  Node: machine,
  Parallelogram: parallelogram,
  Pill: pill,
};

/** The drawing for one of these shapes; undefined for Structurizr's own. */
export const outlineOf = (shape: string | undefined): Outline | undefined =>
  OUTLINES[shape ?? ""];

/** How far an ellipse's edge is inside its box. */
const roundGap: Gap = (side, at, { width, height }) => {
  const [along, across] = side === "left" || side === "right" ? [height, width] : [width, height];
  const off = Math.min(1, Math.abs(at - along / 2) / (along / 2));
  return (across / 2) * (1 - Math.sqrt(1 - off * off));
};

const isRound = (shape: string | undefined): boolean => shape === "Circle" || shape === "Ellipse";

/** `box` as a line's end sees it: with its outline, where that is not the
    box itself. */
export function endRect<T extends Box>(box: T, shape: string | undefined): T & { gap?: Gap } {
  const gap = isRound(shape) ? roundGap : outlineOf(shape)?.gap;
  return gap ? { ...box, gap } : box;
}

/** The same for an element: its shape alone, when its text is under it. */
export function nodeEnd<T extends Box>(box: T, data: NodeTextData): T & Pick<Rect, "gap" | "below"> {
  if (!textBelow(data)) return endRect(box, data.shape);
  const shape = shapeBox(data, box);
  const height = shape.y + shape.height - box.y;
  const below = { width: box.width, height: box.height - height };
  return endRect({ ...box, x: shape.x, width: shape.width, height, below }, data.shape);
}
