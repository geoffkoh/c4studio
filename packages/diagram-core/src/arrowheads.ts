// The heads a relationship can end in (`c4studio.arrowhead`, PP-366).
//
// A line whose style names none keeps the renderers' own filled triangle:
// this file only draws what a style asked for.

import { group, prim, round, type Prim } from "./drawing";

export const ARROWHEADS = ["filled", "open", "hollow", "none"] as const;
export type Arrowhead = (typeof ARROWHEADS)[number];

export const asArrowhead = (value: unknown): Arrowhead | undefined =>
  ARROWHEADS.find((kind) => kind === value);

const SIZE = 12;
const HALF = SIZE / 2;

/** The strokes of an open or hollow head: as heavy as the line, within
    what still reads as a head. */
const headStroke = (width: number): number => Math.min(Math.max(width, 1.5), 3);

/** One marker per kind, colour and weight, so heads match their lines. */
export const arrowheadId = (kind: Arrowhead, colour: string, width: number): string =>
  `arrow-${kind}-${colour.replace(/[^A-Za-z0-9]/g, "")}-${String(round(headStroke(width))).replace(".", "_")}`;

/** The `<marker>` for a head, or null for a line with none. Its tip is on
    the box, whatever the line's weight. */
export function arrowheadMarker(kind: Arrowhead, colour: string, width: number): Prim | null {
  if (kind === "none") return null;
  const stroke = headStroke(width);
  const [shape, tip] = headShape(kind, colour, stroke);
  return {
    tag: "marker",
    attrs: {
      id: arrowheadId(kind, colour, width),
      viewBox: `0 0 ${SIZE + 4} ${SIZE}`,
      refX: tip,
      refY: HALF,
      markerWidth: SIZE + 4,
      markerHeight: SIZE,
      markerUnits: "userSpaceOnUse",
      orient: "auto-start-reverse",
    },
    children: [shape],
  };
}

/** The head pointing right in a 12px-high box, and where its tip is. */
function headShape(kind: Arrowhead, colour: string, stroke: number): [Prim, number] {
  if (kind === "filled") {
    return [prim("path", { d: "M 1 1 L 11 6 L 1 11 z", fill: colour }), 10];
  }
  const line = { stroke: colour, strokeWidth: stroke, strokeLinejoin: "round" };
  return kind === "open"
    ? [
        prim("path", { d: "M 3 2 L 11 6 L 3 10", fill: "none", strokeLinecap: "round", ...line }),
        11 + stroke / 2,
      ]
    : [
        // White, not clear: the line runs on to the tip underneath.
        prim("path", { d: "M 2 1.5 L 11 6 L 2 10.5 z", fill: "#ffffff", ...line, strokeWidth: 1.5 }),
        11.75,
      ];
}

/** The head at the end of a legend row's line, at `x`,`y`: the row is 18
    by 12, its line on y + 6. */
export function legendHeadPrims(kind: Arrowhead, colour: string, x: number, y: number): Prim[] {
  if (kind === "none") return [];
  const [shape] = headShape(kind, colour, 1.5);
  return [group({ transform: `translate(${round(x + 7.6)} ${round(y + 1.2)}) scale(0.8)` }, [shape])];
}
