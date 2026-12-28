// Boundaries: a system or container drawn around its parts, a group, a
// deployment node, the enterprise (PP-364).
//
// One nobody styled keeps Structurizr's dashed grey line and its label at
// the bottom left. What a style sets comes from `_apply_boundary_styles`
// in `graph/view_graph.py`; both renderers draw it from here.

import type { ElementNotation } from "./notation";
import { dashes, prim, round, textPrim, type Prim } from "./drawing";
import { inkOn, readableOn } from "./colour";
import {
  BOUNDARY_LABEL_SIZE,
  boundaryLabelWidth,
  boundaryMeta,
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
  notation?: ElementNotation;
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

/** Whether any style draws this boundary's box. */
export function isStyledBoundary(data: BoundaryData): boolean {
  return Boolean(
    data.background ||
      data.stroke ||
      data.border ||
      data.strokeWidth !== undefined ||
      data.notation?.fillOpacity !== undefined ||
      isZone(data),
  );
}

export const labelAtTop = (data: BoundaryData): boolean =>
  isZone(data) || data.notation?.boundaryLabel === "top-left";

/** Room between a boundary's edge and what is inside it. The label's end
    has the most. */
export function boundaryPads(data: BoundaryData): { top: number; bottom: number } {
  if (isZone(data)) return { top: 44, bottom: 28 };
  return labelAtTop(data) ? { top: 56, bottom: 28 } : { top: 28, bottom: 56 };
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

/** The boundary's box. */
export function boundaryPrims(data: BoundaryData, { x, y, width, height }: Box): Prim[] {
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
  return [
    prim("rect", { ...box, ...paint, strokeDasharray: dashes(border, paint.strokeWidth) }),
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

/** The boundary's type and description, cut to `width`. */
function aboutLine(data: BoundaryData, width: number): string {
  const meta = boundaryMeta(data);
  const about = [meta ? `[${meta}]` : "", data.description ?? ""].filter(Boolean).join(" ");
  return about && width > 0 ? (wrap(about, width, SECOND_LINE_SIZE, 1)[0] ?? "") : "";
}

const zoneName = (data: BoundaryData): string => (data.label ?? "").toUpperCase();
const tabWidth = (data: BoundaryData): number =>
  measureText(zoneName(data), TAB_SIZE, true) + 2 * TAB_PAD;

/** The narrowest a boundary can be and hold its label. */
export function boundaryMinWidth(data: BoundaryData): number {
  return isZone(data)
    ? // Room for the Studio's collapse control past the tab.
      Math.ceil(tabWidth(data)) + 40
    : boundaryLabelWidth(data);
}

/** A zone's tab, and its type and description beside it. */
function zoneLabel(data: BoundaryData, { x, y, width }: Box): Prim[] {
  const { stroke } = paintOf(data);
  const tab = tabWidth(data);
  const about = aboutLine(data, width - tab - TAB_PAD - 40);
  const [right, bottom, r] = [x + tab, y + TAB_HEIGHT, ZONE_RADIUS];
  return [
    prim("path", {
      d:
        `M ${round(x)} ${round(bottom)} V ${round(y + r)} Q ${round(x)} ${round(y)} ` +
        `${round(x + r)} ${round(y)} H ${round(right)} V ${round(bottom - r)} ` +
        `Q ${round(right)} ${round(bottom)} ${round(right - r)} ${round(bottom)} Z`,
      fill: stroke,
    }),
    textPrim(zoneName(data), x + TAB_PAD, y + 14, TAB_SIZE, inkOn(stroke), { fontWeight: 600 }),
    ...(about
      ? [textPrim(about, right + TAB_PAD, y + 14, SECOND_LINE_SIZE, boundaryLabelColour(data), { opacity: 0.85 })]
      : []),
  ];
}

/** The boundary's label. */
export function boundaryLabelPrims(data: BoundaryData, { x, y, width, height }: Box): Prim[] {
  const colour = boundaryLabelColour(data);
  if (isZone(data)) return zoneLabel(data, { x, y, width, height });
  if (labelAtTop(data)) {
    const about = aboutLine(data, width - 2 * INSET);
    return [
      textPrim(data.label ?? "", x + INSET, y + 20, BOUNDARY_LABEL_SIZE, colour, { fontWeight: 600 }),
      ...(about
        ? [textPrim(about, x + INSET, y + 35, SECOND_LINE_SIZE, colour, { opacity: 0.85 })]
        : []),
    ];
  }
  const meta = boundaryMeta(data);
  return [
    {
      ...textPrim(data.label ?? "", x + INSET, y + height - 9, BOUNDARY_LABEL_SIZE, colour, {
        fontWeight: 600,
      }),
      children: meta
        ? [
            prim(
              "tspan",
              { fontWeight: 400, fontStyle: "italic", opacity: "0.85" },
              ` [${meta}]`,
            ),
          ]
        : [],
    },
  ];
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
  const dash = { Dashed: "3 2", Dotted: "1 2" }[border];
  return [
    ...(isZone(data)
      ? [prim("rect", { x, y, width: size * 0.6, height: size * 0.35, fill: paint.stroke })]
      : []),
    prim("rect", {
      ...box,
      ...paint,
      strokeWidth: Math.min(paint.strokeWidth, 2),
      strokeDasharray: dash,
    }),
  ];
}
