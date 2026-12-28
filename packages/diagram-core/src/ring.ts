// The ring after a proposed element's name (`c4studio.proposed`, PP-377).

import { prim, type Prim } from "./drawing";
import { RING_SIZE } from "./nodeMetrics";

const LINE = 1.5;

/** The ring, its left edge at `x` and its middle on `y`. */
export const ringPrim = (x: number, y: number, colour: string): Prim => ({
  ...prim("circle", {
    className: "c4-proposed",
    cx: x + RING_SIZE / 2,
    cy: y,
    r: (RING_SIZE - LINE) / 2,
    fill: "none",
    stroke: colour,
    strokeWidth: LINE,
  }),
  children: [prim("title", {}, "Proposed")],
});
