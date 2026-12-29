// What a relationship's own properties draw on its line: the dot at the end
// that starts the exchange (`c4studio.initiator`, PP-379).

import { flatten, lengthOf, pointAt } from "./alongPath";
import { prim, type Prim } from "./drawing";
import type { RelationshipMarks } from "./notation";

const DOT = 4.5;
const RING = 1.5;
/** From the end of the line to the middle of the dot: clear of the head. */
const FROM_END = 20;

/** Everything drawn on the line, over it. */
export function lineMarkPrims(
  marks: RelationshipMarks | undefined,
  path: string,
  colour: string,
): Prim[] {
  if (!marks?.initiator) return [];
  const points = flatten(path);
  const length = lengthOf(points);
  // A line too short for that has it in the middle.
  const inset = Math.min(FROM_END, length / 2);
  const at = pointAt(points, marks.initiator === "source" ? inset : length - inset);
  return [
    {
      ...prim("circle", {
        className: "c4-initiator",
        cx: at.x,
        cy: at.y,
        r: DOT + RING / 2,
        fill: colour,
        stroke: "#ffffff",
        strokeWidth: RING,
      }),
      children: [prim("title", {}, "Starts the exchange")],
    },
  ];
}
