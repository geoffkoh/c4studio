// One description of a drawn thing, for both renderers (PP-363).
//
// The canvas is HTML and CSS, `c4 render` is an SVG string, and each shape
// used to be written once for each. What the notation features add is
// described once instead, as a list of SVG elements: `toMarkup` writes them
// into the headless document and `components/Drawing.tsx` hands them to
// React, so the two cannot disagree about what a hatch or a glyph looks
// like. Values reach the page as attributes, never as markup, so a colour
// or a name from a workspace cannot add an element of its own.

/** One SVG element. Attributes are named as React names them. */
export interface Prim {
  tag: string;
  attrs: Record<string, string | number | undefined>;
  text?: string;
  children?: Prim[];
}

export const prim = (tag: string, attrs: Prim["attrs"], text?: string): Prim => ({
  tag,
  attrs,
  ...(text === undefined ? {} : { text }),
});

export const group = (attrs: Prim["attrs"], children: Prim[]): Prim => ({
  tag: "g",
  attrs,
  children,
});

/** The Studio's font stack; the headless document names the same one. */
export const FONT =
  "-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif";

/** One line of text. */
export function textPrim(
  content: string,
  x: number,
  y: number,
  size: number,
  fill: string,
  more: Prim["attrs"] = {},
): Prim {
  return prim("text", { x, y, fontFamily: FONT, fontSize: size, ...more, fill }, content);
}

/** SVG attributes that really are camelCase; the rest are hyphenated. */
const CAMEL = new Set([
  "clipPathUnits",
  "markerHeight",
  "markerUnits",
  "markerWidth",
  "patternContentUnits",
  "patternTransform",
  "patternUnits",
  "preserveAspectRatio",
  "refX",
  "refY",
  "viewBox",
]);

const attributeName = (name: string): string =>
  name === "className" ? "class" : CAMEL.has(name) ? name : name.replace(/[A-Z]/g, (c) => `-${c.toLowerCase()}`);

export const round = (n: number): number => Math.round(n * 100) / 100;

export function escapeXml(text: string): string {
  return text
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

/** The elements as SVG markup. */
export function toMarkup(prims: readonly Prim[]): string {
  return prims
    .map(({ tag, attrs, text, children }) => {
      const written = Object.entries(attrs)
        .filter(([, value]) => value !== undefined)
        .map(
          ([name, value]) =>
            ` ${attributeName(name)}="${escapeXml(
              String(typeof value === "number" ? round(value) : value),
            )}"`,
        )
        .join("");
      const inner = (text === undefined ? "" : escapeXml(text)) + toMarkup(children ?? []);
      return inner ? `<${tag}${written}>${inner}</${tag}>` : `<${tag}${written}/>`;
    })
    .join("");
}

/**
 * Dash pattern for a Structurizr `border` or line style, scaled to the
 * width so a thick dashed line does not read as solid.
 */
export function dashes(style: string | undefined, width: number): string | undefined {
  switch (style?.toLowerCase()) {
    case "dashed":
      return `${round(width * 5)} ${round(width * 3)}`;
    case "dotted":
      return `${round(width)} ${round(width * 2.5)}`;
    default:
      return undefined;
  }
}
