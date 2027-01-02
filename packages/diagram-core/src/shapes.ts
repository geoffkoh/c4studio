// The outline of every element shape, for both renderers.
//
// `c4 render` draws each box from here. The Studio draws Structurizr's own
// shapes with CSS (`.node--*` in `index.css`) and these match it (PP-258);
// where CSS cannot draw what a style asks for, `isDrawn` says so and the
// Studio puts the same drawing behind the text instead (PP-363).

import type { ElementNotation } from "./notation";
import { dashPaint, swatchDash, prim, round, type Prim } from "./drawing";
import { hatched, isHatched } from "./hatch";
import { outlineOf, type Box, type Outline } from "./outlines";
import { isPersonNode, PERSON_HEAD, PERSON_HEAD_DROP, shapeSize, type NodeTextData } from "./nodeMetrics";

const NODE_RADIUS = 8;
const PERSON_RADIUS = 18;

/** An unstyled box's faint outline. */
export const NODE_STROKE = "rgba(0,0,0,0.12)";

/** What a node's style says about how its box is drawn. */
export interface ShapeData extends NodeTextData {
  border?: string;
  stroke?: string;
  strokeWidth?: number;
  notation?: ElementNotation;
}

/**
 * Whether the Studio draws this box from `shapePrims` rather than with
 * CSS: a CSS border is cut down to whole device pixels, so a 1.5px one
 * comes out as 1px, and a fill it can fade only with the text on it. A
 * shape of c4studio's own has no CSS at all, and a window's border goes
 * round its title bar, which is outside the CSS box.
 */
export function isDrawn(data: ShapeData): boolean {
  return (
    outlineOf(data.shape) !== undefined ||
    isWindow(data.shape) ||
    // The stylesheet knows one width and no least height.
    data.styleSize !== undefined ||
    data.styleFontSize !== undefined ||
    // Nor room beside the text.
    (data.icon !== undefined && data.iconPosition === "Left") ||
    // CSS draws a box round its text, not over it or at a size of its own.
    shapeSize(data) !== undefined ||
    data.notation?.strokeWidth !== undefined ||
    data.notation?.fillOpacity !== undefined ||
    // A browser draws and spaces CSS dots its own way.
    data.border?.toLowerCase() === "dotted" ||
    isHatched(data)
  );
}

const fillPaint = (data: ShapeData, fill: string): Prim["attrs"] => ({
  fill,
  fillOpacity: data.notation?.fillOpacity,
});

/** Fill and outline attributes for a node, honouring its element style. */
function paintOf(data: ShapeData, fill: string): Prim["attrs"] {
  const width = data.strokeWidth ?? 1;
  return {
    ...fillPaint(data, fill),
    stroke: data.stroke || NODE_STROKE,
    strokeWidth: width,
    ...dashPaint(data.border, width),
  };
}

/** A rectangle with its own radius at each corner, clockwise from the
    top left, as CSS's `border-radius` takes them; `[rx, ry]` per corner. */
function roundedRect(
  x: number,
  y: number,
  width: number,
  height: number,
  [tl, tr, br, bl]: [number, number][],
): string {
  const r = round;
  return (
    `M ${r(x + tl[0])} ${r(y)} L ${r(x + width - tr[0])} ${r(y)} ` +
    `A ${r(tr[0])} ${r(tr[1])} 0 0 1 ${r(x + width)} ${r(y + tr[1])} ` +
    `L ${r(x + width)} ${r(y + height - br[1])} ` +
    `A ${r(br[0])} ${r(br[1])} 0 0 1 ${r(x + width - br[0])} ${r(y + height)} ` +
    `L ${r(x + bl[0])} ${r(y + height)} ` +
    `A ${r(bl[0])} ${r(bl[1])} 0 0 1 ${r(x)} ${r(y + height - bl[1])} ` +
    `L ${r(x)} ${r(y + tl[1])} ` +
    `A ${r(tl[0])} ${r(tl[1])} 0 0 1 ${r(x + tl[0])} ${r(y)} Z`
  );
}

const corners = (rx: number, ry: number) => Array(4).fill([rx, ry]) as [number, number][];

/** An outline's darker faces, over its fill. */
export const shadePrims = (own: Outline, box: Box, scale?: number): Prim[] =>
  (own.shades?.(box, scale) ?? []).map(({ d, opacity }) =>
    prim("path", { d, fill: "#000000", fillOpacity: opacity }),
  );

/** `.node--mobile-*`'s thick sides, 7px of translucent black. */
const DEVICE_FRAME = 7;

/** How far a window's title bar rises above its box. */
const TITLE_BAR = 13;

const isWindow = (shape?: string): boolean => shape === "WebBrowser" || shape === "Window";

/**
 * The box outline, drawn as the Studio's CSS draws each shape. `box` is the
 * box itself; a cap, tab or title bar goes in the room above it. The
 * pseudo-elements that draw those are `content-box` (the global
 * `border-box` rule does not reach `::before`), so their 1px borders add to
 * the heights the CSS gives them.
 */
export function shapePrims(data: ShapeData, box: Box, fill: string): Prim[] {
  const { x, y, width, height } = box;
  const paint = paintOf(data, fill);
  const outlined = Boolean(data.border || data.stroke || data.strokeWidth !== undefined);
  const path = (d: string, attrs: Prim["attrs"] = paint) => prim("path", { d, ...attrs });
  const rect = (radius?: { rx: number; ry: number }) =>
    prim("rect", { x, y, width, height, ...radius, ...paint });
  const own = outlineOf(data.shape);
  if (own) {
    const lines = own.lines?.(box);
    return [
      path(own.path(box)),
      ...shadePrims(own, box),
      ...(lines ? [path(lines, { ...paint, fill: "none" })] : []),
    ];
  }
  switch (data.shape) {
    case "Circle":
    case "Ellipse":
      return [
        prim("ellipse", {
          cx: x + width / 2,
          cy: y + height / 2,
          rx: width / 2,
          ry: height / 2,
          ...paint,
        }),
      ];
    case "Hexagon": {
      // `clip-path: polygon(25% 0, 75% 0, 100% 50%, …)`, which also clips
      // away the border unless a style draws one.
      const inset = width * 0.25;
      const points = [
        [x + inset, y],
        [x + width - inset, y],
        [x + width, y + height / 2],
        [x + width - inset, y + height],
        [x + inset, y + height],
        [x, y + height / 2],
      ]
        .map(([px, py]) => `${round(px)},${round(py)}`)
        .join(" ");
      return [prim("polygon", { points, ...(outlined ? paint : fillPaint(data, fill)) })];
    }
    case "Cylinder":
    case "Bucket": {
      // `border-radius: 0 0 55px 55px / 0 0 14px 14px`, and a cap 24px
      // tall plus its borders, 11px up from the box's top edge.
      const rx = Math.min(55, width / 2);
      return [
        path(
          roundedRect(x, y, width, height, [
            [0, 0],
            [0, 0],
            [rx, 14],
            [rx, 14],
          ]),
        ),
        prim("ellipse", { cx: x + width / 2, cy: y + 2, rx: width / 2, ry: 13, ...paint }),
      ];
    }
    case "Pipe":
      // `border-radius: 18px / 50%`: round ends on a box lying down.
      return [rect({ rx: 18, ry: height / 2 })];
    case "Folder": {
      // `border-radius: 0 6px 6px 6px`, and a tab 42% of the inner width
      // with a 1px border, its top 10px above the box.
      const tabWidth = 0.42 * (width - 2) + 2;
      const tab =
        `M ${round(x)} ${round(y + 3)} L ${round(x)} ${round(y - 4)} ` +
        `A 6 6 0 0 1 ${round(x + 6)} ${round(y - 10)} L ${round(x + tabWidth - 6)} ${round(y - 10)} ` +
        `A 6 6 0 0 1 ${round(x + tabWidth)} ${round(y - 4)} L ${round(x + tabWidth)} ${round(y + 3)}`;
      return [
        path(
          roundedRect(x, y, width, height, [
            [0, 0],
            [6, 6],
            [6, 6],
            [6, 6],
          ]),
        ),
        // The tab is drawn over the box's top edge, as the pseudo-element is.
        path(`${tab} Z`, fillPaint(data, fill)),
        path(tab, { ...paint, fill: "none" }),
      ];
    }
    case "WebBrowser":
    case "Window": {
      // One outline round the title bar and the box, so a border goes
      // round the whole window, and a line where the bar meets the box.
      const top = y - TITLE_BAR;
      const line = data.strokeWidth ?? 1;
      const middle = y - TITLE_BAR / 2;
      const window = roundedRect(x, top, width, height + TITLE_BAR, corners(6, 6));
      const bar = roundedRect(x, top, width, TITLE_BAR, [
        [6, 6],
        [6, 6],
        [0, 0],
        [0, 0],
      ]);
      const light = { fill: "#ffffff", fillOpacity: 0.85 };
      const first = x + 9;
      const address = first + 21;
      return [
        path(window, fillPaint(data, fill)),
        path(bar, { fill: "#000000", fillOpacity: 0.22 }),
        ...[0, 6, 12].map((dx) =>
          prim("circle", { cx: round(first + dx), cy: middle, r: 1.75, ...light }),
        ),
        // The address, which is what makes a window a browser.
        ...(data.shape === "WebBrowser"
          ? [
              prim("rect", {
                x: round(address),
                y: middle - 3,
                width: round(x + width - 9 - address),
                height: 6,
                rx: 3,
                ry: 3,
                ...light,
              }),
            ]
          : []),
        path(`M ${round(x)} ${round(y)} H ${round(x + width)}`, {
          stroke: data.stroke || NODE_STROKE,
          strokeWidth: Math.min(line, 1.5),
        }),
        path(window, { ...paint, fill: "none", fillOpacity: undefined }),
      ];
    }
    case "MobileDevicePortrait":
    case "MobileDeviceLandscape": {
      // `border-radius: 16px` and two 7px sides, left and right or top and
      // bottom; a style's own border replaces them, as it does in CSS.
      const outer = rect({ rx: 16, ry: 16 });
      if (outlined) return [outer];
      const [sx, sy] =
        data.shape === "MobileDevicePortrait" ? [DEVICE_FRAME, 1] : [1, DEVICE_FRAME];
      // The padding box: CSS rounds its corners by the radius less the
      // border on each side.
      const inner = roundedRect(
        x + sx,
        y + sy,
        width - 2 * sx,
        height - 2 * sy,
        corners(16 - sx, 16 - sy),
      );
      return [
        outer,
        path(`${roundedRect(x, y, width, height, corners(16, 16))} ${inner}`, {
          fill: "#000000",
          fillOpacity: "0.28",
          fillRule: "evenodd",
        }),
      ];
    }
    case "Box":
      return [rect()];
    // Terminal, Shell and Component have no rule of their own in the
    // Studio, which draws them as the rounded box (PP-259).
    default: {
      const radius = isPersonNode(data) ? PERSON_RADIUS : NODE_RADIUS;
      return [rect({ rx: radius, ry: radius })];
    }
  }
}

/**
 * Where a shape's top edge meets its corners: how far in from the side, and
 * how far below the box's top (`drop`). What sits on the outline goes there, so it
 * touches the shape rather than the rectangle round it.
 */
export function topCorner(
  data: ShapeData,
  box: Box,
): { left: number; right: number; drop: number; centred?: boolean } {
  const own = outlineOf(data.shape);
  // A point has one place to sit on.
  if (own) return { ...own.top(box), drop: 0, centred: data.shape === "Diamond" };
  const { inset, ...rest } = evenCorner(data, box);
  return { left: inset, right: inset, ...rest };
}

/** The same, for the shapes that are the same on both sides. */
function evenCorner(
  data: ShapeData,
  { width }: Box,
): { inset: number; drop: number; centred?: boolean } {
  switch (data.shape) {
    case "Circle":
    case "Ellipse":
      // No corner: the middle of the top, the only edge that lies flat.
      return { inset: 0, drop: 2, centred: true };
    case "Hexagon":
      return { inset: width * 0.25, drop: 0 };
    case "Cylinder":
    case "Bucket": {
      // On the cap's far edge, a little way in.
      const inset = 16;
      const across = 1 - inset / (width / 2);
      return { inset, drop: 2 - 13 * Math.sqrt(Math.max(0, 1 - across * across)) };
    }
    case "WebBrowser":
    case "Window":
      return { inset: 8, drop: -TITLE_BAR };
    case "Pipe":
      return { inset: 18, drop: 0 };
    default:
      return { inset: isPersonNode(data) ? PERSON_RADIUS : NODE_RADIUS, drop: 0 };
  }
}

/**
 * Where a glyph's centre goes, from each side of the box, for the whole
 * glyph (`half` its size) to sit inside the outline. A shape with no
 * corners to speak of has it halfway down, in its side point.
 */
export function glyphCentre(
  data: ShapeData,
  box: Box,
  half: number,
): { left: number; right: number; dy: number; dyRight?: number } {
  const own = outlineOf(data.shape);
  if (own) return own.glyph(box, half);
  const { dx, dy } = evenGlyph(data, box, half);
  return { left: dx, right: dx, dy };
}

function evenGlyph(data: ShapeData, box: Box, half: number): { dx: number; dy: number } {
  const near = half + 3;
  const { width, height } = box;
  switch (data.shape) {
    case "Circle":
    case "Ellipse":
      return { dx: near + 1, dy: height / 2 };
    case "Hexagon": {
      // Far enough from the point for both slanted sides to clear it.
      const slope = Math.atan2(height / 2, width * 0.25);
      return { dx: half / Math.sin(slope) + 6, dy: height / 2 };
    }
    case "Pipe": {
      const above = 1 - (near - half) / (height / 2);
      return { dx: 18 * (1 - Math.sqrt(Math.max(0, 1 - above * above))) + half, dy: near };
    }
    case "Cylinder":
    case "Bucket":
      // Under the cap.
      return { dx: near, dy: 15 + half };
    case "WebBrowser":
    case "Window":
      return { dx: near, dy: near + 1 };
    case "MobileDevicePortrait":
    case "MobileDeviceLandscape":
      return { dx: near + DEVICE_FRAME, dy: near + DEVICE_FRAME };
    default:
      return isPersonNode(data) ? { dx: near + 3, dy: near + 2 } : { dx: near, dy: near };
  }
}

/** The whole node: a person's head behind the box, then the box. `box` is
    the box alone, below the head. */
export function nodeShapePrims(data: ShapeData, box: Box, fill: string): Prim[] {
  const prims = plainShapePrims(data, box, fill);
  return isHatched(data) ? hatched(prims, fill) : prims;
}

function plainShapePrims(data: ShapeData, box: Box, fill: string): Prim[] {
  const body = shapePrims(data, box, fill);
  if (!isPersonNode(data)) return body;
  return [
    prim("circle", {
      cx: box.x + box.width / 2,
      cy: box.y - PERSON_HEAD_DROP + PERSON_HEAD / 2,
      r: PERSON_HEAD / 2,
      ...paintOf(data, fill),
    }),
    ...body,
  ];
}

/** A legend row's swatch for a shape drawn from its outline. */
export function shapeSwatchPrims(
  entry: { colour?: string; shape?: string; border?: string; notation?: ElementNotation },
  x: number,
  y: number,
  size: number,
): Prim[] {
  const own = outlineOf(entry.shape);
  if (!own) return [];
  const height = round(size * own.swatch);
  const box = { x, y: y + (size - height) / 2, width: size, height };
  const scale = own.swatchScale ?? size / 70;
  const fill = entry.colour || "#90a4ae";
  // As the other swatches: a pattern has to be dark enough to see.
  const patterned = entry.border === "Dashed" || entry.border === "Dotted";
  const stroke = {
    stroke: patterned ? "#1c2b4a" : NODE_STROKE,
    strokeWidth: patterned ? 1.25 : 1,
    ...swatchDash(entry.border, 1.25),
  };
  const lines = own.lines?.(box, scale);
  const prims = [
    prim("path", { d: own.path(box, scale), fill, ...stroke }),
    ...shadePrims(own, box, scale),
    ...(lines ? [prim("path", { d: lines, fill: "none", ...stroke })] : []),
  ];
  return isHatched(entry) ? hatched(prims, fill) : prims;
}
