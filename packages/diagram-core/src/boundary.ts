// Boundaries: a system or container drawn around its parts, a group, a
// deployment node, the enterprise (PP-364).
//
// One nobody styled keeps Structurizr's dashed grey line and its label at
// the bottom left. What a style sets comes from `_apply_boundary_styles`
// in `graph/view_graph.py`; both renderers draw it from here.

import type { ElementMarks, ElementNotation } from "./notation";
import { ringPrim } from "./ring";
import { hatched, isHatched } from "./hatch";
import { NODE_DEPTH, outlineOf } from "./outlines";
import { shadePrims } from "./shapes";
import { dashPaint, swatchDash, type DashPaint, prim, round, textPrim, type Prim } from "./drawing";
import { channels, inkOn, readableOn } from "./colour";
import { flatten } from "./alongPath";
import {
  BOUNDARY_LABEL_SIZE,
  boundaryLabelWidth,
  boundaryMeta,
  RING_GAP,
  RING_SIZE,
  measureText,
  wrap,
} from "./nodeMetrics";

const STROKE = "#90a4ae";
const LABEL_COLOUR = "#546e7a";
const RADIUS = 10;
/** The grey wash of a boundary with no colour of its own. */
const PLAIN_OPACITY = 0.07;
/** A boundary's own colour, unless a style says how strong: full strength
    would bury the elements inside it. */
const WASH_OPACITY = 0.16;
const INSET = 12;
const SECOND_LINE_SIZE = 10;
// A zone's name, in capitals in a tab filled with the line's colour.
const ZONE_RADIUS = 4;
const TAB_HEIGHT = 20;
const TAB_PAD = 10;
const TAB_SIZE = 10.5;

export interface BoundaryData {
  label?: string;
  boundaryLabel?: string;
  boundaryType?: string;
  technology?: string;
  description?: string;
  background?: string;
  textColor?: string;
  stroke?: string;
  strokeWidth?: number;
  border?: string;
  /** Percentage, over the whole boundary. */
  opacity?: number;
  notation?: ElementNotation;
  marks?: ElementMarks;
}

interface Box {
  x: number;
  y: number;
  width: number;
  height: number;
}

/** A place rather than a part: a network, an account, a security zone
    (`c4studio.boundary.style`, PP-365). */
export const isZone = (data: BoundaryData): boolean =>
  data.notation?.boundaryStyle === "zone";

/** A machine: `c4studio.shape: Node` on a deployment node, or on anything
    else drawn round its parts (PP-373). */
const isMachine = (data: BoundaryData): boolean => data.notation?.shape === "Node";

/** Where a label goes: the box, or a machine's front face. */
function face(data: BoundaryData, box: Box): Box {
  if (!isMachine(data)) return box;
  const { x, y, width, height } = box;
  return { x, y: y + NODE_DEPTH, width: width - NODE_DEPTH, height: height - NODE_DEPTH };
}

/** Whether any style draws this boundary's box. */
export function isStyledBoundary(data: BoundaryData): boolean {
  return Boolean(
    data.background ||
      data.stroke ||
      data.border ||
      data.strokeWidth !== undefined ||
      data.notation?.fillOpacity !== undefined ||
      isHatched(data) ||
      isZone(data) ||
      isMachine(data),
  );
}

export const labelAtTop = (data: BoundaryData): boolean =>
  isZone(data) || data.notation?.boundaryLabel === "top-left";

/** Room between a boundary's edge and what is inside it. The label's end
    has the most. */
export function boundaryPads(data: BoundaryData): { top: number; bottom: number } {
  const deep = isMachine(data) ? NODE_DEPTH : 0;
  if (isZone(data)) return { top: 44 + deep, bottom: 28 };
  return labelAtTop(data) ? { top: 56 + deep, bottom: 28 } : { top: 28 + deep, bottom: 56 };
}

interface Paint {
  fill: string;
  fillOpacity: number;
  stroke: string;
  strokeWidth: number;
  border: string;
}

function paintOf(data: BoundaryData): Paint {
  return {
    fill: data.background || STROKE,
    fillOpacity: data.notation?.fillOpacity ?? (data.background ? WASH_OPACITY : PLAIN_OPACITY),
    stroke: data.stroke || STROKE,
    strokeWidth: data.strokeWidth ?? (isZone(data) ? 1 : 2),
    // A line someone styled is solid unless they say otherwise.
    border: data.border || "Solid",
  };
}

/** A machine's box, with its top and right faces. `scale` as `Outline` has it. */
function machinePrims(data: BoundaryData, box: Box, scale?: number, dash?: DashPaint): Prim[] {
  const own = outlineOf("Node")!;
  const { border, ...paint } = paintOf(data);
  const line = {
    stroke: paint.stroke,
    strokeWidth: scale ? Math.min(paint.strokeWidth, 1.5) : paint.strokeWidth,
    ...(scale ? dash : dashPaint(border, paint.strokeWidth)),
  };
  return [
    prim("path", { d: own.path(box, scale), ...paint, ...line }),
    ...shadePrims(own, box, scale),
    prim("path", { d: own.lines!(box, scale), fill: "none", ...line }),
  ];
}

/** The boundary's box. */
export function boundaryPrims(data: BoundaryData, box: Box): Prim[] {
  const prims = plainBoundaryPrims(data, box);
  return isHatched(data) ? hatched(prims, paintOf(data).fill) : prims;
}

function plainBoundaryPrims(data: BoundaryData, { x, y, width, height }: Box): Prim[] {
  const radius = isZone(data) ? ZONE_RADIUS : RADIUS;
  const box = { x, y, width, height, rx: radius, ry: radius };
  if (!isStyledBoundary(data)) {
    return [
      prim("rect", {
        ...box,
        fill: "rgba(144,164,174,0.07)",
        stroke: STROKE,
        strokeWidth: 2,
        strokeDasharray: "6 4",
      }),
    ];
  }
  const { border, ...paint } = paintOf(data);
  if (isMachine(data)) return machinePrims(data, { x, y, width, height });
  return [
    prim("rect", { ...box, ...paint, ...dashPaint(border, paint.strokeWidth) }),
  ];
}

/** The label's colour: the style's, unless it cannot be read on the wash.
    White text chosen for a solid blue box is the usual case. */
export function boundaryLabelColour(data: BoundaryData): string {
  const { fill, fillOpacity } = paintOf(data);
  return (
    [data.textColor, isStyledBoundary(data) ? data.stroke : undefined].find(
      (colour): colour is string =>
        Boolean(colour) && readableOn(colour as string, fill, fillOpacity),
    ) ?? LABEL_COLOUR
  );
}

/** The colour and strength of a boundary's smaller text: what the style
    chose for it when that can be read here, else the label's, fainter. */
function secondPaint(data: BoundaryData): { fill: string; opacity?: number } {
  const chosen = data.notation?.secondaryColor;
  const { fill, fillOpacity } = paintOf(data);
  return chosen && readableOn(chosen, fill, fillOpacity)
    ? { fill: chosen }
    : { fill: boundaryLabelColour(data), opacity: 0.85 };
}

/** The boundary's type and description, cut to `width`. */
function aboutLine(data: BoundaryData, width: number): string {
  const meta = boundaryMeta(data);
  const about = [meta ? `[${meta}]` : "", data.description ?? ""].filter(Boolean).join(" ");
  return about && width > 0 ? (wrap(about, width, SECOND_LINE_SIZE, 1)[0] ?? "") : "";
}

const tabColour = (data: BoundaryData): string =>
  data.notation?.tabColor ?? paintOf(data).stroke;
const zoneName = (data: BoundaryData): string => (data.label ?? "").toUpperCase();
const tabWidth = (data: BoundaryData): number =>
  measureText(zoneName(data), TAB_SIZE, true) +
  2 * TAB_PAD +
  (data.marks?.proposed ? RING_GAP + RING_SIZE : 0);

/** The narrowest a boundary can be and hold its label. */
export function boundaryMinWidth(data: BoundaryData): number {
  return isZone(data)
    ? // Room for the Studio's collapse control past the tab.
      Math.ceil(tabWidth(data)) + 40
    : boundaryLabelWidth(data);
}

/** A zone's tab, and its type and description beside it. */
function zoneLabel(data: BoundaryData, { x, y, width }: Box): Prim[] {
  const fill = tabColour(data);
  const tab = tabWidth(data);
  const about = aboutLine(data, width - tab - TAB_PAD - 40);
  const second = secondPaint(data);
  const [right, bottom, r] = [x + tab, y + TAB_HEIGHT, isMachine(data) ? 0 : ZONE_RADIUS];
  return [
    prim("path", {
      d:
        `M ${round(x)} ${round(bottom)} V ${round(y + r)} Q ${round(x)} ${round(y)} ` +
        `${round(x + r)} ${round(y)} H ${round(right)} V ${round(bottom - r)} ` +
        `Q ${round(right)} ${round(bottom)} ${round(right - r)} ${round(bottom)} Z`,
      fill,
    }),
    textPrim(zoneName(data), x + TAB_PAD, y + 14, TAB_SIZE, inkOn(fill), { fontWeight: 600 }),
    ...(data.marks?.proposed
      ? [ringPrim(right - TAB_PAD - RING_SIZE, y + 14 - TAB_SIZE * 0.36, inkOn(fill))]
      : []),
    ...(about
      ? [textPrim(about, right + TAB_PAD, y + 14, SECOND_LINE_SIZE, second.fill, { opacity: second.opacity })]
      : []),
  ];
}

/** The boundary's label. */
export function boundaryLabelPrims(data: BoundaryData, box: Box): Prim[] {
  const { x, y, width, height } = face(data, box);
  const colour = boundaryLabelColour(data);
  const second = secondPaint(data);
  if (isZone(data)) return zoneLabel(data, { x, y, width, height });
  const nameEnd = x + INSET + measureText(data.label ?? "", BOUNDARY_LABEL_SIZE, true);
  const ring = (baseline: number) =>
    data.marks?.proposed
      ? [ringPrim(nameEnd + RING_GAP, baseline - BOUNDARY_LABEL_SIZE * 0.35, colour)]
      : [];
  if (labelAtTop(data)) {
    const about = aboutLine(data, width - 2 * INSET);
    return [
      ...ring(y + 20),
      textPrim(data.label ?? "", x + INSET, y + 20, BOUNDARY_LABEL_SIZE, colour, { fontWeight: 600 }),
      ...(about
        ? [textPrim(about, x + INSET, y + 35, SECOND_LINE_SIZE, second.fill, { opacity: second.opacity })]
        : []),
    ];
  }
  const meta = boundaryMeta(data);
  return [
    ...ring(y + height - 9),
    {
      ...textPrim(data.label ?? "", x + INSET, y + height - 9, BOUNDARY_LABEL_SIZE, colour, {
        fontWeight: 600,
      }),
      children: meta
        ? [
            prim(
              "tspan",
              {
                fontWeight: 400,
                fontStyle: "italic",
                // As text: the plain drawing has always written it so.
                opacity: second.opacity === undefined ? undefined : String(second.opacity),
                fill: second.fill === colour ? undefined : second.fill,
                dx: data.marks?.proposed ? RING_GAP + RING_SIZE : undefined,
              },
              ` [${meta}]`,
            ),
          ]
        : [],
    },
  ];
}

// --- a title a line runs through (PP-397) -------------------------------------
//
// The words go over the lines, on a plate in the colour the boundary has
// there, as a line's label has its own. The plate only shows where it covers
// something, so a boundary no line crosses looks as it always did.

/** Where a title's words are, a zone's tab included. */
export function boundaryTitleBoxes(data: BoundaryData, box: Box): Box[] {
  const { x, y, width, height } = face(data, box);
  const row = (left: number, baseline: number, size: number, length: number): Box => ({
    x: left - 4,
    y: baseline - size - 1,
    width: length + 8,
    height: size + 6,
  });
  const small = (left: number, baseline: number, room: number): Box[] => {
    const about = aboutLine(data, room);
    return about ? [row(left, baseline, SECOND_LINE_SIZE, measureText(about, SECOND_LINE_SIZE))] : [];
  };
  if (isZone(data)) {
    const tab = tabWidth(data);
    return [
      { x, y, width: tab, height: TAB_HEIGHT },
      ...small(x + tab + TAB_PAD, y + 14, width - tab - TAB_PAD - 40),
    ];
  }
  const ring = data.marks?.proposed ? RING_GAP + RING_SIZE : 0;
  if (labelAtTop(data)) {
    const name = measureText(data.label ?? "", BOUNDARY_LABEL_SIZE, true) + ring;
    return [
      row(x + INSET, y + 20, BOUNDARY_LABEL_SIZE, name),
      ...small(x + INSET, y + 35, width - 2 * INSET),
    ];
  }
  const length = boundaryLabelWidth(data) - 2 * INSET + ring;
  return [row(x + INSET, y + height - 9, BOUNDARY_LABEL_SIZE, length)];
}

/** The colour behind a title: the boundary's wash over those of the ones it
    is in, outermost first, on `canvas`. None where a hatch is drawn, which a
    plate would cut a hole in. */
export function titleBackground(
  chain: readonly BoundaryData[],
  canvas = "#ffffff",
): string | undefined {
  if (chain.some(isHatched)) return undefined;
  let under = channels(canvas)!;
  for (const data of chain) {
    const { fill, fillOpacity } = paintOf(data);
    const over = channels(fill);
    if (!over) return undefined;
    const strength = fillOpacity * (Math.min(Math.max(data.opacity ?? 100, 0), 100) / 100);
    under = under.map((c, i) => c + (over[i] - c) * strength);
  }
  return `#${under.map((c) => Math.round(c).toString(16).padStart(2, "0")).join("")}`;
}

/** What a title is on when it is drawn over the lines. A zone's name has its
    tab already. */
export function titlePlatePrims(data: BoundaryData, box: Box, background?: string): Prim[] {
  if (!background) return [];
  return boundaryTitleBoxes(data, box)
    .slice(isZone(data) ? 1 : 0)
    .map((plate) => prim("rect", { ...plate, fill: background }));
}

/** Whether a line drawn as `path` runs through a title. */
export function crossesTitle(path: string, data: BoundaryData, box: Box): boolean {
  const points = flatten(path);
  return boundaryTitleBoxes(data, box).some((area) =>
    points.slice(1).some((to, i) => meets(points[i], to, area)),
  );
}

/** Whether the straight run from `a` to `b` touches `area`. */
function meets(a: { x: number; y: number }, b: { x: number; y: number }, area: Box): boolean {
  let [from, to] = [0, 1];
  for (const [start, step, low, high] of [
    [a.x, b.x - a.x, area.x, area.x + area.width],
    [a.y, b.y - a.y, area.y, area.y + area.height],
  ]) {
    if (step === 0) {
      if (start < low || start > high) return false;
      continue;
    }
    const [t, u] = [(low - start) / step, (high - start) / step];
    from = Math.max(from, Math.min(t, u));
    to = Math.min(to, Math.max(t, u));
  }
  return from <= to;
}

/** What the legend shows for a boundary: `size` square, at `x`,`y`. */
export function boundarySwatchPrims(
  entry: { colour?: string; stroke?: string; border?: string; strokeWidth?: number; notation?: ElementNotation },
  x: number,
  y: number,
  size: number,
): Prim[] {
  const data: BoundaryData = { ...entry, background: entry.colour };
  const box = { x, y, width: size, height: size, rx: 3 };
  // Only a styled boundary's row names its line.
  if (!data.stroke) {
    return [
      prim("rect", { ...box, fill: "none", stroke: STROKE, strokeWidth: 1.5, strokeDasharray: "3 2" }),
    ];
  }
  const { border, ...paint } = paintOf(data);
  const dash = swatchDash(border, Math.min(paint.strokeWidth, 2));
  if (isMachine(data)) return machinePrims(data, { x, y, width: size, height: size }, 0.45, dash);
  const prims = [
    ...(isZone(data)
      ? [prim("rect", { x, y, width: size * 0.6, height: size * 0.35, fill: tabColour(data) })]
      : []),
    prim("rect", {
      ...box,
      ...paint,
      strokeWidth: Math.min(paint.strokeWidth, 2),
      ...dash,
    }),
  ];
  return isHatched(data) ? hatched(prims, paint.fill) : prims;
}
