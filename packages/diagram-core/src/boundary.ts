// Boundaries: a system or container drawn around its parts, a group, a
// deployment node, the enterprise (PP-364).
//
// One nobody styled keeps Structurizr's dashed grey line and its label at
// the bottom left. What a style sets comes from `_apply_boundary_styles`
// in `graph/view_graph.py`; both renderers draw it from here.

import { dashes, prim, textPrim, type Prim } from "./drawing";
import { BOUNDARY_LABEL_SIZE, boundaryMeta, wrap } from "./nodeMetrics";
import type { ElementNotation } from "./shapes";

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

/** Whether any style draws this boundary's box. */
export function isStyledBoundary(data: BoundaryData): boolean {
  return Boolean(
    data.background ||
      data.stroke ||
      data.border ||
      data.strokeWidth !== undefined ||
      data.notation?.fillOpacity !== undefined,
  );
}

export const labelAtTop = (data: BoundaryData): boolean =>
  data.notation?.boundaryLabel === "top-left";

/** Room between a boundary's edge and what is inside it. The label's end
    has the most. */
export function boundaryPads(data: BoundaryData): { top: number; bottom: number } {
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
    strokeWidth: data.strokeWidth ?? 2,
    // A line someone styled is solid unless they say otherwise.
    border: data.border || "Solid",
  };
}

/** The boundary's box. */
export function boundaryPrims(data: BoundaryData, { x, y, width, height }: Box): Prim[] {
  const box = { x, y, width, height, rx: RADIUS, ry: RADIUS };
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

const channels = (hex: string): number[] | null => {
  const digits = /^#([0-9a-f]{3}|[0-9a-f]{6})$/i.exec(hex.trim())?.[1];
  if (!digits) return null;
  const full = digits.length === 3 ? [...digits].map((c) => c + c).join("") : digits;
  return [0, 2, 4].map((i) => parseInt(full.slice(i, i + 2), 16));
};

const luminance = (rgb: number[]): number => {
  const [r, g, b] = rgb.map((value) => {
    const v = value / 255;
    return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
};

/** The label's colour: the style's, unless it cannot be read on the wash.
    White text chosen for a solid blue box is the usual case. */
export function boundaryLabelColour(data: BoundaryData): string {
  const { fill, fillOpacity } = paintOf(data);
  const on = channels(fill)?.map((c) => 255 + (c - 255) * fillOpacity);
  const readable = (colour: string | undefined): colour is string => {
    const rgb = colour ? channels(colour) : null;
    if (!rgb || !on) return Boolean(colour);
    const [light, dark] = [luminance(rgb), luminance(on)].sort((a, b) => b - a);
    return (light + 0.05) / (dark + 0.05) >= 4.5;
  };
  return [data.textColor, isStyledBoundary(data) ? data.stroke : undefined].find(readable) ?? LABEL_COLOUR;
}

/** The label's two lines when it sits at the top left: the name, then the
    type and the description, cut to the boundary's width. */
export function topLabel(data: BoundaryData, width: number): { name: string; about: string } {
  const meta = boundaryMeta(data);
  const about = [meta ? `[${meta}]` : "", data.description ?? ""].filter(Boolean).join(" ");
  return {
    name: data.label ?? "",
    about: about ? (wrap(about, width - 2 * INSET, SECOND_LINE_SIZE, 1)[0] ?? "") : "",
  };
}

/** The boundary's label. */
export function boundaryLabelPrims(data: BoundaryData, { x, y, width, height }: Box): Prim[] {
  const colour = boundaryLabelColour(data);
  if (labelAtTop(data)) {
    const { name, about } = topLabel(data, width);
    return [
      textPrim(name, x + INSET, y + 20, BOUNDARY_LABEL_SIZE, colour, { fontWeight: 600 }),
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
  if (!data.stroke) {
    return [
      prim("rect", { ...box, fill: "none", stroke: STROKE, strokeWidth: 1.5, strokeDasharray: "3 2" }),
    ];
  }
  const { border, ...paint } = paintOf(data);
  const dash = { Dashed: "3 2", Dotted: "1 2" }[border];
  return [
    prim("rect", {
      ...box,
      ...paint,
      strokeWidth: Math.min(paint.strokeWidth, 2),
      strokeDasharray: dash,
    }),
  ];
}
