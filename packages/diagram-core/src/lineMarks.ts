// What a relationship's own properties draw on its line: the dot at the end
// that starts the exchange (`c4studio.initiator`, PP-379) and the number its
// line has in the key (`c4studio.ref`, PP-382).

import { flatten, lengthOf, pointAt } from "./alongPath";
import { prim, type Prim } from "./drawing";
import { edgeLabelLayout, hasLabel, type EdgeLabelData } from "./edgeLabel";
import type { RelationshipMarks } from "./notation";
import { refDisc } from "./notes";
import type { Pt, Rect } from "./orthogonal";

const DOT = 4.5;
const RING = 1.5;
/** From the end of the line to the middle of the dot: clear of the head. */
const FROM_END = 20;

/** Everything drawn on the line, over it. */
export function lineMarkPrims(
  marks: RelationshipMarks | undefined,
  path: string,
  colour: string,
  label?: Rect,
): Prim[] {
  if (!marks?.initiator && !marks?.ref) return [];
  const points = flatten(path);
  const number = marks.ref
    ? (({ x, y }) => refDisc(marks.ref!, x, y, REF_RADIUS, colour))(
        refPoint(points, marks.initiator === "source", label),
      )
    : [];
  return [...initiatorDot(marks, points, colour), ...number];
}

const REF_RADIUS = 9;
/** From the ends of the line to the middle of a number: clear of the box
    and of the head, and of a dot at the source. */
const REF_FROM_SOURCE = 24;
const REF_PAST_DOT = 38;
const REF_FROM_TARGET = 28;

/** Where the line's label is drawn, if it has one. */
export function labelBox(
  data: EdgeLabelData & { labelOffset?: readonly [number, number] },
  at: { labelX: number; labelY: number },
): Rect | undefined {
  if (!hasLabel(data)) return undefined;
  const { width, height } = edgeLabelLayout(data);
  return {
    x: at.labelX + (data.labelOffset?.[0] ?? 0) - width / 2,
    y: at.labelY + (data.labelOffset?.[1] ?? 0) - height / 2,
    width,
    height,
  };
}

/** The first place from the source where the number is on nothing else. */
function refPoint(points: Pt[], dotted: boolean, label: Rect | undefined): Pt {
  const length = lengthOf(points);
  const first = dotted ? REF_PAST_DOT : REF_FROM_SOURCE;
  const room = REF_RADIUS + 2;
  for (let along = first; along <= length - REF_FROM_TARGET; along += 4) {
    const at = pointAt(points, along);
    const covered =
      label &&
      at.x > label.x - room &&
      at.x < label.x + label.width + room &&
      at.y > label.y - room &&
      at.y < label.y + label.height + room;
    if (!covered) return at;
  }
  return pointAt(points, Math.min(first, length / 2));
}

function initiatorDot(marks: RelationshipMarks, points: Pt[], colour: string): Prim[] {
  if (!marks.initiator) return [];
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
