// The tags a box shows under its type line (`c4studio.tags.show`, PP-375):
// neutral outlined pills, for a fact worth reading on the diagram that is
// not worth a colour.

import { group, prim, textPrim, type Prim } from "./drawing";
import {
  measureText,
  TAG_BETWEEN as GAP,
  TAG_HEIGHT,
  TAG_PAD as PAD,
  TAG_SIZE as SIZE,
  tagRows,
} from "./nodeMetrics";

const OUTLINE = "#5b6474";
const INK = "#3f4856";

/** `text`, cut to `room` with an ellipsis. */
function fitted(text: string, room: number): string {
  if (measureText(text, SIZE) <= room) return text;
  let kept = text;
  while (kept && measureText(`${kept}…`, SIZE) > room) kept = kept.slice(0, -1);
  return `${kept.trimEnd()}…`;
}

/** One row's pills, centred on `cx` with their top at `top`. */
function rowPrims(tags: string[], cx: number, top: number, room: number): Prim[] {
  const each = (room - GAP * (tags.length - 1)) / tags.length - 2 * PAD;
  // Cut only when the row does not fit; one short tag leaves room for the other.
  const total = tags.reduce((sum, t) => sum + measureText(t, SIZE) + 2 * PAD + GAP, -GAP);
  const pills = (total <= room ? tags : tags.map((t) => fitted(t, each))).map((text) => ({
    text,
    width: measureText(text, SIZE) + 2 * PAD,
  }));
  let at = cx - pills.reduce((sum, { width }) => sum + width + GAP, -GAP) / 2;
  return pills.flatMap(({ text, width }) => {
    const left = at;
    at += width + GAP;
    return [
      prim("rect", {
        x: left + 0.5,
        y: top + 0.5,
        width: width - 1,
        height: TAG_HEIGHT - 1,
        rx: (TAG_HEIGHT - 1) / 2,
        fill: "#ffffff",
        stroke: OUTLINE,
        strokeWidth: 1,
      }),
      textPrim(text, left + width / 2, top + TAG_HEIGHT / 2 + SIZE * 0.36, SIZE, INK, {
        textAnchor: "middle",
      }),
    ];
  });
}

/** The tags, centred on `cx` with their top at `top`, no wider than `room`. */
export function tagPrims(
  tags: readonly string[] | undefined,
  cx: number,
  top: number,
  room: number,
): Prim[] {
  if (!tags?.length) return [];
  return [
    group({ className: "c4-tags" }, [
      prim("title", {}, tags.join(", ")),
      ...tagRows(tags, room).flatMap((row, index) =>
        rowPrims(row, cx, top + index * (TAG_HEIGHT + GAP), room),
      ),
    ]),
  ];
}
