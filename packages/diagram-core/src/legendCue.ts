// A key row that explains one rule and not a whole box
// (`c4studio.legend.mode: cues`, PP-383): a plain white box, but for what
// the rule sets.

import { prim, swatchDash, textPrim, type Prim } from "./drawing";
import { hatched, isHatched } from "./hatch";
import { changeGlyph, stateGlyph } from "./glyphs";
import type { ElementNotation, GlyphMarks } from "./notation";
import { outlineOf } from "./outlines";

export interface CueEntry {
  cue?: boolean;
  colour?: string;
  textColour?: string;
  shape?: string;
  stroke?: string;
  strokeWidth?: number;
  border?: string;
  opacity?: number;
  notation?: ElementNotation;
}

const PLAIN_STROKE = "#8590a2";
/** As heavy as a line can be in a 14px box and still leave a box. */
const MAX_STROKE = 3;

/** Whether the row is drawn here; a boundary's has its own swatch. */
export const isCue = (entry: CueEntry): boolean =>
  Boolean(entry.cue) && entry.shape !== "Boundary";

export function cueSwatchPrims(entry: CueEntry, x: number, y: number, size: number): Prim[] {
  const width = Math.min(entry.strokeWidth ?? 1, MAX_STROKE);
  // Inside the swatch, however heavy.
  const box = { x: x + width / 2, y: y + width / 2, width: size - width, height: size - width };
  const strength = entry.notation?.fillOpacity;
  const paint = {
    fill: entry.colour ?? "#ffffff",
    fillOpacity: strength === undefined || strength === 1 ? undefined : strength,
    stroke: entry.stroke ?? PLAIN_STROKE,
    strokeWidth: width,
    ...swatchDash(entry.border, width),
    opacity: entry.opacity === undefined ? undefined : entry.opacity / 100,
  };
  const outline = shapeOf(entry.shape, box, size).map(([tag, attrs]) =>
    prim(tag, { ...attrs, ...paint, fill: attrs.fill ?? paint.fill }),
  );
  const prims = isHatched(entry) ? hatched(outline, paint.fill) : outline;
  const sign = signPrims(entry.notation?.glyph, x + size / 2, y + size / 2);
  if (sign.length) {
    // On a box that shows what else the rule sets, or on its own.
    const alone = !entry.colour && !entry.stroke && !entry.shape && !entry.border && !entry.strokeWidth;
    return alone && !isHatched(entry) ? sign : [...prims, ...sign];
  }
  // A rule that sets nothing but the text's colour has only that to show.
  const onlyText =
    entry.textColour && !entry.colour && !entry.stroke && !entry.shape && !entry.border;
  return onlyText
    ? [
        ...prims,
        textPrim("a", x + size / 2, y + size / 2 + 3, 10, entry.textColour!, {
          fontWeight: 600,
          textAnchor: "middle",
        }),
      ]
    : prims;
}

/** The sign a row's rule gives; of two, the state's. */
export const signPrims = (glyph: GlyphMarks | undefined, cx: number, cy: number): Prim[] =>
  glyph?.state ? stateGlyph(glyph, cx, cy) : changeGlyph(glyph, cx, cy);

type Shape = [tag: string, attrs: Record<string, string | number | undefined>];

function shapeOf(
  shape: string | undefined,
  { x, y, width, height }: { x: number; y: number; width: number; height: number },
  size: number,
): Shape[] {
  const own = outlineOf(shape);
  if (own) {
    const tall = height * own.swatch;
    const box = { x, y: y + (height - tall) / 2, width, height: tall };
    const scale = own.swatchScale ?? size / 70;
    const lines = own.lines?.(box, scale);
    return [
      ["path", { d: own.path(box, scale) }],
      ...(lines ? [["path", { d: lines, fill: "none" }] as Shape] : []),
    ];
  }
  const [cx, cy] = [x + width / 2, y + height / 2];
  switch (shape) {
    case "Person":
    case "Robot":
      return [
        ["circle", { cx, cy: y + 3.5, r: 3.5 }],
        ["rect", { x, y: y + 6, width, height: height - 6, rx: 3 }],
      ];
    case "Cylinder":
    case "Bucket":
    case "Pipe":
      return [
        ["rect", { x, y: y + 3, width, height: height - 3 }],
        ["ellipse", { cx, cy: y + 3, rx: width / 2, ry: 3 }],
      ];
    case "Circle":
    case "Ellipse":
      return [["circle", { cx, cy, r: width / 2 }]];
    case "Hexagon":
      return [
        [
          "path",
          {
            d:
              `M ${x + 3} ${y} H ${x + width - 3} L ${x + width} ${cy} L ${x + width - 3} ${y + height} ` +
              `H ${x + 3} L ${x} ${cy} Z`,
          },
        ],
      ];
    case "Box":
      return [["rect", { x, y, width, height }]];
    default:
      return [["rect", { x, y, width, height, rx: 3 }]];
  }
}
