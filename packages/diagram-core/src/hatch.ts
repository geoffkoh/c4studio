// A hatched fill (`c4studio.fill.pattern: hatch`, PP-374): thin lines at 45
// degrees over whatever colour the box has. One pattern serves a whole
// drawing, so a file has one definition however many boxes use it.

import { prim, type Prim } from "./drawing";

const HATCH_ID = "c4-hatch";
const SPACING = 7;
const INK = "#111827";
const INK_OPACITY = 0.4;

/** The pattern, for a drawing's `<defs>`. */
export const hatchPattern = (): Prim => ({
  tag: "pattern",
  attrs: {
    id: HATCH_ID,
    width: SPACING,
    height: SPACING,
    patternUnits: "userSpaceOnUse",
    patternTransform: "rotate(45)",
  },
  children: [
    prim("path", {
      d: `M ${SPACING / 2} 0 V ${SPACING}`,
      stroke: INK,
      strokeOpacity: INK_OPACITY,
      strokeWidth: 1,
    }),
  ],
});

/** The same lines as a CSS background, for a swatch that is one. */
export const HATCH_CSS =
  "repeating-linear-gradient(-45deg, rgba(17,24,39,0.4) 0 1px, transparent 1px 5px)";

/** A fill that uses the pattern. */
export const HATCH_FILL = `url(#${HATCH_ID})`;

export const isHatched = (data: { notation?: { fillPattern?: string } }): boolean =>
  data.notation?.fillPattern === "hatch";

/**
 * `prims` with the lines laid over every part filled with `fill`, and that
 * part's outline over the lines. Each part is its own shape, so nothing
 * needs clipping.
 */
export const hatched = (prims: Prim[], fill: string): Prim[] =>
  prims.flatMap((part) =>
    part.attrs.fill === fill
      ? [
          { ...part, attrs: { ...part.attrs, stroke: "none" } },
          { ...part, attrs: { ...part.attrs, fill: HATCH_FILL, fillOpacity: undefined } },
        ]
      : [part],
  );
