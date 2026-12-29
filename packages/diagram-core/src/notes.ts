// The key to merged lines (PP-229).
//
// Collapsing a group merges every line between its members and one other
// element into a single line. When their descriptions differ, the line
// reads "3 relationships [1]" and the legend lists what [1] stands for.
// An exported image has no hover and no details card, so the key is the
// only place those relationships can be read; the Studio, the export and
// `c4 render` all word it here so they cannot disagree.

import { group, prim, textPrim, type Prim } from "./drawing";
import { measureText } from "./nodeMetrics";

/** One of the relationships a merged line stands for. */
export interface MergedRelationship {
  /** Element names, not ids: the members the line was lifted from. */
  source: string;
  target: string;
  description: string;
  technology: string;
  /** A numbered reference's own facts, as the workspace wrote them. */
  properties?: Record<string, string>;
}

/** What one numbered marker on a merged line stands for. */
export interface MergedNote {
  marker: number;
  /** The number is `c4studio.ref`'s, drawn as a disc on its line, and not
      a merged line's `[n]` (PP-382). The two never share a number. */
  reference?: boolean;
  relationships: MergedRelationship[];
}

/** `Order Service → Kafka: Publishes events [Avro]`, leaving out the
    parts a relationship does not have. */
export function noteLine(relationship: MergedRelationship): string {
  const ends = `${relationship.source} → ${relationship.target}`;
  const description = relationship.description ? `: ${relationship.description}` : "";
  const technology = relationship.technology ? ` [${relationship.technology}]` : "";
  const facts = Object.entries(relationship.properties ?? {})
    .map(([key, value]) => `${key}: ${value}`)
    .join(", ");
  return `${ends}${description}${technology}${facts ? ` (${facts})` : ""}`;
}

/** The marker as the line's label prints it. */
export const noteMarker = (marker: number): string => `[${marker}]`;

/** The size of a reference's disc in the key: a line of its text. */
const KEY_DISC = 13;

/** How wide a note's marker is in the key. */
export const markerWidthOf = (note: MergedNote, size: number): number =>
  note.reference ? KEY_DISC : measureText(noteMarker(note.marker), size, true);

/** A numbered disc on `cx`,`cy`: white, ringed in `colour` (PP-382). */
export function refDisc(
  number: number,
  cx: number,
  cy: number,
  radius: number,
  colour: string,
): Prim[] {
  const ring = radius / 6;
  const size = radius * 1.1;
  return [
    group({ className: "c4-ref" }, [
      prim("circle", {
        cx,
        cy,
        r: radius - ring / 2,
        fill: "#ffffff",
        stroke: colour,
        strokeWidth: ring,
      }),
      textPrim(String(number), cx, cy + size * 0.36, size, "#111827", {
        fontWeight: 600,
        textAnchor: "middle",
      }),
    ]),
  ];
}

/** The disc before a reference in the key, in the first line's box. */
export const keyDisc = (note: MergedNote, x: number, y: number): Prim[] =>
  refDisc(note.marker, x + KEY_DISC / 2, y + KEY_DISC / 2, KEY_DISC / 2, "#44546f");
