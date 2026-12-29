// Whether text can be read on a colour. Hex colours only, which is all a
// style may use; anything else is taken as readable.

export const channels = (hex: string): number[] | null => {
  const digits = /^#([0-9a-f]{3}|[0-9a-f]{6})$/i.exec(hex.trim())?.[1];
  if (!digits) return null;
  const full = digits.length === 3 ? [...digits].map((c) => c + c).join("") : digits;
  return [0, 2, 4].map((i) => parseInt(full.slice(i, i + 2), 16));
};

const luminance = (rgb: number[]): number => {
  const [r, g, b] = rgb.map((value) => {
    const v = value / 255;
    return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
};

/** The WCAG contrast between two colours, from 1 to 21. */
function contrast(a: number[], b: number[]): number {
  const [light, dark] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (light + 0.05) / (dark + 0.05);
}

/** Whether `colour` is legible as small text on `fill`, itself drawn on
    white at `opacity`. */
export function readableOn(colour: string, fill: string, opacity = 1): boolean {
  const text = channels(colour);
  const on = channels(fill)?.map((c) => 255 + (c - 255) * opacity);
  return !text || !on || contrast(text, on) >= 4.5;
}

/** What the Studio draws on: `--bg` in its stylesheet, and what its exports
    have behind them. `c4 render` draws on white. */
export const CANVAS = "#f5f6f8";

const INK = "#111827";

/** `colour` for text on the canvas itself, or near-black where it was
    chosen to be read on a box. */
export const inkOnCanvas = (colour: string | undefined): string =>
  colour && channels(colour) && readableOn(colour, "#ffffff") ? colour : INK;

/** White or near-black, whichever reads better on `fill`. */
export function inkOn(fill: string): string {
  return readableOn("#ffffff", fill) ? "#ffffff" : INK;
}
