/**
 * Seeing the diagram as others do (PP-387): in greyscale, as a black and
 * white printout, or with one kind of cone missing.
 *
 * The filter goes on an ancestor of what is exported, never on the drawing,
 * so an export keeps its colours. It is not remembered either: a diagram
 * opened tomorrow in the wrong colours would be a mystery.
 */

export type Vision = "protanopia" | "deuteranopia" | "tritanopia" | "greyscale";

type Row = readonly [number, number, number];

/** Each kind's name, and the matrix its colours go through, in linear RGB. */
export const VISIONS: Record<Vision, { label: string; matrix: readonly [Row, Row, Row] }> = {
  greyscale: {
    label: "Greyscale",
    // Relative luminance, as WCAG's contrast is measured.
    matrix: [
      [0.2126, 0.7152, 0.0722],
      [0.2126, 0.7152, 0.0722],
      [0.2126, 0.7152, 0.0722],
    ],
  },
  // Machado, Oliveira and Fernandes (2009), severity 1.0.
  protanopia: {
    label: "Protanopia (no red cones)",
    matrix: [
      [0.152286, 1.052583, -0.204868],
      [0.114503, 0.786281, 0.099216],
      [-0.003882, -0.048116, 1.051998],
    ],
  },
  deuteranopia: {
    label: "Deuteranopia (no green cones)",
    matrix: [
      [0.367322, 0.860646, -0.227968],
      [0.280085, 0.672501, 0.047413],
      [-0.01182, 0.04294, 0.968881],
    ],
  },
  tritanopia: {
    label: "Tritanopia (no blue cones)",
    matrix: [
      [1.255528, -0.076749, -0.178779],
      [-0.078411, 0.930809, 0.147602],
      [0.004733, 0.691367, 0.3039],
    ],
  },
};

export const VISION_KEYS = Object.keys(VISIONS) as Vision[];

const filterId = (vision: Vision): string => `c4-vision-${vision}`;

/** The CSS `filter` that shows a canvas as `vision` sees it. */
export function visionFilter(vision: Vision | null): string {
  return vision === null ? "none" : `url(#${filterId(vision)})`;
}

/** The filters `visionFilter` names, for the page to hold once. */
export function VisionDefs() {
  return (
    <svg width={0} height={0} style={{ position: "absolute" }} aria-hidden>
      <defs>
        {VISION_KEYS.map((vision) => (
          <filter key={vision} id={filterId(vision)} colorInterpolationFilters="linearRGB">
            <feColorMatrix
              type="matrix"
              values={[
                ...VISIONS[vision].matrix.map((row) => `${row.join(" ")} 0 0`),
                "0 0 0 1 0",
              ].join(" ")}
            />
          </filter>
        ))}
      </defs>
    </svg>
  );
}
