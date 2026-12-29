// Badges: short texts such as record ids, on a box's top edge or beside a
// line's label (`c4studio.badges`, PP-367).

import type { BadgeColours } from "./notation";
import { inkOn } from "./colour";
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

/** The badge's colour, and where its colour comes in the order they are
    drawn: the plain colour first, then the prefixes as written (PP-400). */
function colourOf(badge: string, colours: BadgeColours | undefined): [colour: string, place: number] {
  if (typeof colours !== "object") return [colours ?? BADGE_COLOUR, 0];
  const prefixes = Object.keys(colours).filter(Boolean);
  const found = prefixes
    .filter((prefix) => badge.toLowerCase().startsWith(prefix.toLowerCase()))
    .sort((a, b) => b.length - a.length)[0];
  return found
    ? [colours[found], 1 + prefixes.indexOf(found)]
    : [colours[""] ?? BADGE_COLOUR, 0];
}

export const badgeColour = (badge: string, colours?: BadgeColours): string =>
  colourOf(badge, colours)[0];

/** Pills in a row from `x`, their middle on `y`, with every badge in full
    as the tooltip; and how wide the row is. */
export function badgeRow(
  badges: readonly string[] | undefined,
  size: PillSize,
  colours?: BadgeColours,
  room?: number,
): { width: number; prims: (x: number, y: number) => Prim[] } {
  const sorted = [...(badges ?? [])].sort(
    (a, b) => colourOf(a, colours)[1] - colourOf(b, colours)[1],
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
            // The first and a count is the first's colour.
            const [colour] = colourOf(sorted[i], colours);
            return [
              prim("rect", {
                x: left,
                y: y - size.height / 2,
                width,
                height: size.height,
                rx: size.height / 2,
                fill: colour,
              }),
              textPrim(text, left + width / 2, y + size.font * 0.35, size.font, inkOn(colour), {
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
