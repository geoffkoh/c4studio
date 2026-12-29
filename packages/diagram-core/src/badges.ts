// Badges: short texts such as record ids, on a box's top edge or beside a
// line's label (`c4studio.badges`, PP-367).

import type { BadgeLook } from "./notation";
import { inkOn, inkOnCanvas } from "./colour";
import { group, prim, textPrim, type Prim } from "./drawing";

export const BADGE_COLOUR = "#b3261e";
/** Every platform's own fixed-width font, so one width fits them all. */
export const MONO =
  "ui-monospace, SFMono-Regular, Menlo, Consolas, 'Liberation Mono', monospace";
/** A fixed-width character per pixel of font size; the widest of those. */
const MONO_WIDTH = 0.61;
export const monoWidth = (text: string, size: number): number => text.length * size * MONO_WIDTH;

/** `text`, cut to `room` with an ellipsis. */
export function fitMono(text: string, size: number, room: number): string {
  const letters = Math.floor(room / (size * MONO_WIDTH));
  return text.length <= letters ? text : `${text.slice(0, Math.max(1, letters - 1))}…`;
}

const GAP = 4;

/** The size of a pill's text, its height and its padding at each side. */
export interface PillSize {
  font: number;
  height: number;
  pad: number;
}
export const BOX_PILL: PillSize = { font: 9, height: 14, pad: 5 };
export const LINE_PILL: PillSize = { font: 8, height: 11, pad: 4 };

const pillWidth = (text: string, { font, pad }: PillSize): number =>
  monoWidth(text, font) + 2 * pad;

const rowWidth = (pills: readonly string[], size: PillSize): number =>
  pills.reduce((sum, text) => sum + pillWidth(text, size) + GAP, -GAP);

/** The pills to draw: each badge up to two, `FIRST +n` for more or when
    they do not fit in `room`. */
export function badgePills(
  badges: readonly string[],
  size: PillSize,
  room = Number.POSITIVE_INFINITY,
): string[] {
  if (badges.length === 0) return [];
  if (badges.length <= 2 && rowWidth(badges, size) <= room) return [...badges];
  const rest = badges.length > 1 ? ` +${badges.length - 1}` : "";
  const letters = Math.floor((room - 2 * size.pad) / (size.font * MONO_WIDTH)) - rest.length;
  const [first] = badges;
  return [(first.length <= letters ? first : `${first.slice(0, Math.max(1, letters - 1))}…`) + rest];
}

/** The value for a badge: that of the longest prefix it starts with, and
    which one that is as written, or the plain value and -1. */
function forBadge(
  badge: string,
  values: string | Record<string, string> | undefined,
): [value: string | undefined, place: number] {
  if (typeof values !== "object") return [values, -1];
  const prefixes = Object.keys(values).filter(Boolean);
  const found = prefixes
    .filter((prefix) => badge.toLowerCase().startsWith(prefix.toLowerCase()))
    .sort((a, b) => b.length - a.length)[0];
  return found ? [values[found], prefixes.indexOf(found)] : [values[""], -1];
}

/** How one badge is drawn. An outlined one is white, so it reads the same
    on any box, and its text is its colour where that can be read. */
export function badgePaint(
  badge: string,
  look: BadgeLook = {},
): { fill: string; line: string; ink: string; dashed: boolean } {
  const colour = forBadge(badge, look.badgesColor)[0] ?? BADGE_COLOUR;
  const style = forBadge(badge, look.badgesStyle)[0] ?? "solid";
  return style === "solid"
    ? { fill: colour, line: colour, ink: inkOn(colour), dashed: false }
    : { fill: "#ffffff", line: colour, ink: inkOnCanvas(colour), dashed: style === "dashed" };
}

/** An outlined pill's line, which is inside the size a solid one has. */
const PILL_LINE = 1.2;

function pillPrim(x: number, y: number, width: number, height: number, badge: string, look?: BadgeLook): Prim {
  const { fill, line, dashed } = badgePaint(badge, look);
  const inset = fill === line ? 0 : PILL_LINE / 2;
  return prim("rect", {
    x: x + inset,
    y: y - height / 2 + inset,
    width: width - 2 * inset,
    height: height - 2 * inset,
    rx: height / 2 - inset,
    fill,
    ...(inset ? { stroke: line, strokeWidth: PILL_LINE } : {}),
    ...(dashed ? { strokeDasharray: "3 2" } : {}),
  });
}

/** Badges come in the order their colours do: the plain colour first, then
    the prefixes as written (PP-400). Pills in a row from `x`, their middle on `y`, with every badge in full
    as the tooltip; and how wide the row is. */
export function badgeRow(
  badges: readonly string[] | undefined,
  size: PillSize,
  look?: BadgeLook,
  room?: number,
): { width: number; prims: (x: number, y: number) => Prim[] } {
  const sorted = [...(badges ?? [])].sort(
    (a, b) => forBadge(a, look?.badgesColor)[1] - forBadge(b, look?.badgesColor)[1],
  );
  const pills = badgePills(sorted, size, room);
  if (pills.length === 0) return { width: 0, prims: () => [] };
  return {
    width: rowWidth(pills, size),
    prims: (x, y) => {
      let at = x;
      return [
        group({ className: "c4-badges" }, [
          prim("title", {}, sorted.join(", ")),
          ...pills.flatMap((text, i) => {
            const width = pillWidth(text, size);
            const left = at;
            at += width + GAP;
            // The first and a count is drawn as the first.
            return [
              pillPrim(left, y, width, size.height, sorted[i], look),
              textPrim(text, left + width / 2, y + size.font * 0.35, size.font, badgePaint(sorted[i], look).ink, {
                fontFamily: MONO,
                fontWeight: 700,
                textAnchor: "middle",
              }),
            ];
          }),
        ]),
      ];
    },
  };
}
