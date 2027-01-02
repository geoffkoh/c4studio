// How tall a node needs to be for its own text.
//
// Three places have to agree on this: dagre (which reserves the space),
// the SVG emitter (which draws the box) and the web app's CSS (which grows
// the box around its content). They disagreed before — dagre reserved a
// flat 110px while `.node` grew freely — so a long name pushed its box
// into the rank below, and the SVG emitter compensated by starving the
// description of lines until it fitted. Both failure modes come from the
// same missing number, so it is computed once, here.
//
import type { ElementMarks, ElementNotation } from "./notation";
import { GLYPH_CHARS, GLYPH_WIDTHS } from "./glyphWidths";

// The constants mirror `.node` and its children in the web app's
// index.css. Change one side and this file has to follow, or nodes will
// be measured as something other than what they render as.

export const NODE_WIDTH = 200;

// Floors, not fixed sizes: a node with little to say still gets a box big
// enough to read as one, and a Person's silhouette needs the extra room.
export const NODE_MIN_HEIGHT = 110;
export const PERSON_MIN_HEIGHT = 150;

export const NODE_PAD_TOP = 10;
export const NODE_PAD_BOTTOM = 10;
export const NODE_PAD_X = 12;
/** `.node`'s border, inside its width under `box-sizing: border-box`. */
export const NODE_BORDER = 1;
export const PERSON_PAD_TOP = 20;

// `.node__icon`: 30px square above the label, with 2px/4px margins.
export const ICON_SIZE = 30;
export const ICON_MARGIN_TOP = 2;
export const ICON_MARGIN_BOTTOM = 4;
/** Total vertical room an icon adds. */
export const ICON_ALLOWANCE = ICON_SIZE + ICON_MARGIN_TOP + ICON_MARGIN_BOTTOM;
/** What an icon beside the text takes from its column: itself and a gap. */
const ICON_BESIDE = ICON_SIZE + 8;

export const LABEL_SIZE = 13;
export const LABEL_LEADING = 16;
export const SMALL_SIZE = 10;
export const SMALL_LEADING = 13;
export const META_GAP = 3;
export const DESC_GAP = 5;

// Line caps per field. The web app's CSS clamps to exactly these, so the
// rendered box can never grow past what was measured for it. They are
// generous rather than tight: clipping a name is worse than a tall box,
// and the description no longer has to give up its lines to a long name.
export const LABEL_MAX_LINES = 4;
export const META_MAX_LINES = 2;
export const DESC_MAX_LINES = 4;

/**
 * Character width as a fraction of font size, for a character the glyph
 * table does not hold. Erring high keeps text inside the box rather than
 * overflowing it.
 */
export const CHAR_RATIO = 0.55;
export const BOLD_CHAR_RATIO = 0.58;

/**
 * Headroom when measuring how tall a box must be. The glyph table is one
 * machine's font; another platform resolves the stack to a slightly wider
 * one, and a line measured as fitting that the browser then wraps is a box
 * drawn too short. Only heights pay it — the text itself is broken where
 * the browser breaks it.
 */
const MEASURE_MARGIN = 1.02;

const GLYPH_INDEX = new Map([...GLYPH_CHARS].map((ch, i) => [ch, i]));

/** The table for a size and weight, or the nearest size of that weight. */
function glyphTable(fontSize: number, bold: boolean): readonly number[] | undefined {
  const weight = bold ? 600 : 400;
  const exact = GLYPH_WIDTHS[`${fontSize}/${weight}`];
  if (exact) return exact;
  let best: [number, readonly number[]] | undefined;
  for (const [key, table] of Object.entries(GLYPH_WIDTHS)) {
    const [size, w] = key.split("/").map(Number);
    if (w !== weight) continue;
    if (!best || Math.abs(size - fontSize) < Math.abs(best[0] - fontSize)) {
      best = [size, table];
    }
  }
  return best?.[1];
}

/**
 * How wide `text` draws in the Studio's font, without a DOM (PP-223).
 *
 * Summed from widths measured in the browser, per size, so the headless
 * renderer breaks lines where the canvas does. It used to assume a flat
 * 0.55em per character, which runs 8–26% wide.
 */
export function measureText(text: string, fontSize: number, bold = false): number {
  const table = glyphTable(fontSize, bold);
  const fallback = bold ? BOLD_CHAR_RATIO : CHAR_RATIO;
  let em = 0;
  for (const ch of text) {
    const index = GLYPH_INDEX.get(ch);
    em += index !== undefined && table ? table[index] : fallback;
  }
  return em * fontSize;
}

/**
 * Slack added to every measured height.
 *
 * The leading constants above are whole pixels while the CSS line-heights
 * are fractional (13px × 1.25 = 16.25 against a 16px leading, 10px × 1.35
 * = 13.5 against 13), so a fully-wrapped box renders a couple of pixels
 * taller than the arithmetic here suggests. Being under is the dangerous
 * direction — that is an overlap — so the difference is paid back with
 * interest and rounded up.
 */
const HEIGHT_SLACK = 10;

/** Extra vertical padding some shapes add on top of `.node`'s own. */
const SHAPE_EXTRA_HEIGHT: Record<string, number> = {
  // `.node--circle`: padding 18px rather than 10px, top and bottom.
  Circle: 16,
  Ellipse: 16,
  // `.node--cylinder`: 12px margin plus a 16px top padding for the cap.
  Cylinder: 18,
  Bucket: 18,
  // A folder's tab, and a window's title bar.
  Folder: 12,
  WebBrowser: 14,
  Window: 14,
  // `.node--mobile-*`: 14px padding, top and bottom.
  MobileDevicePortrait: 8,
  MobileDeviceLandscape: 8,
  // Its ends curve away from the first and last lines.
  Pill: 8,
  // Its top face.
  Node: 7,
};

/** Horizontal padding some shapes add, which narrows the text column. */
const SHAPE_EXTRA_PAD_X: Record<string, number> = {
  Circle: 8,
  Ellipse: 8,
  Pipe: 12,
  Hexagon: 22,
  // `.node--mobile-portrait`'s 7px sides; `-landscape`'s 20px padding.
  MobileDevicePortrait: 6,
  MobileDeviceLandscape: 8,
  Pill: 9,
  // Past the notch, and as far from the point.
  Chevron: 9,
  Parallelogram: 4,
  // Past the rule.
  Card: 3,
  // Its right face, and as much on the left.
  Node: 5,
};

/** The subset of node data that affects how much room the text needs. */
export interface NodeTextData {
  label?: string;
  kind?: string;
  technology?: string;
  description?: string;
  shape?: string;
  icon?: string;
  /** The style's `iconPosition`: over the text when absent or `Top`. */
  iconPosition?: string;
  showMetadata?: boolean;
  /** Structurizr's base text size, for an element a workspace JSON layout
      placed (PP-228); absent, the node uses c4studio's own type. */
  fontSize?: number;
  /** The style's `fontSize` as written, in Structurizr's units. */
  styleFontSize?: number;
  marks?: ElementMarks;
  notation?: ElementNotation;
  /** The style's `width` and `height` as written: pixels for a shape drawn at
      its own size, and for any other the least it is, in Structurizr's units. */
  styleSize?: { width?: number; height?: number };
}

/**
 * What Structurizr draws without a style (PP-436). A size in a style is in
 * proportion to these, as a diagram here is smaller than one of
 * Structurizr's: `fontSize 24` and `width 450` ask for what every box has,
 * and `fontSize 36` for text half as large again.
 */
const USUAL_FONT_SIZE = 24;
const USUAL_WIDTH = 450;
const USUAL_LINE_WIDTH = 200;

/** How many times the usual size a style's `fontSize` makes the text. */
const textScale = (fontSize: number | undefined): number =>
  fontSize ? fontSize / USUAL_FONT_SIZE : 1;

/** The least width and height a style gives a box that grows with its text. */
function leastSize(data: NodeTextData): { width: number; height: number } {
  const { width = 0, height = 0 } = data.styleSize ?? {};
  const unit = NODE_WIDTH / USUAL_WIDTH;
  // Larger text has a box wider in proportion, so its lines end where they did.
  const text = data.fontSize ? 1 : Math.max(1, textScale(data.styleFontSize));
  return {
    width: Math.round(Math.max(NODE_WIDTH * text, width * unit)),
    height: Math.round(height * unit),
  };
}

/** The room over or under the text for an icon, or beside it (PP-235). */
const iconTall = (data: NodeTextData): number =>
  data.icon && data.iconPosition !== "Left" ? ICON_ALLOWANCE : 0;
const iconWide = (data: NodeTextData): number =>
  data.icon && data.iconPosition === "Left" ? ICON_BESIDE : 0;

/** What an icon at the left takes from the text's column; none when the
    text is under the shape, where every icon is in the middle of it. */
export const iconRoom = (data: NodeTextData): number => (textBelow(data) ? 0 : iconWide(data));

/** What a glyph in a top corner takes from the name's column, on each side
    so the name stays centred (PP-368). */
const GLYPH_ROOM = 9;
/** Where a slanted side pushes the glyph further in. */
const SHAPE_GLYPH_ROOM: Record<string, number> = {
  Chevron: 14,
  Parallelogram: 14,
  Card: 13,
  Node: 11,
};
/** Shapes that have it beside the text instead (`glyphCentre`). */
const GLYPH_AT_SIDE = new Set(["Circle", "Ellipse", "Hexagon", "Pill"]);

/** How far in from the text column a node's name is set, at each side. */
export function labelInset(data: NodeTextData): number {
  const shape = data.shape ?? "";
  if (data.notation?.labelPosition === "below") return 0;
  const glyph =
    data.marks?.glyph && !GLYPH_AT_SIDE.has(shape) ? (SHAPE_GLYPH_ROOM[shape] ?? GLYPH_ROOM) : 0;
  // A document's name keeps off its fold, further with a ring at its end.
  const fold = shape === "Document" ? (data.marks?.proposed ? FOLD_ROOM_RINGED : FOLD_ROOM) : 0;
  return Math.max(glyph, fold);
}
/** From the text's column in to clear a document's folded corner. */
const FOLD_ROOM = 5;
const FOLD_ROOM_RINGED = 11;

/** A small ring after a name (`c4studio.proposed`, PP-377), and the gap
    before it. It never starts a line of its own: the last word wraps with it. */
export const RING_SIZE = 7;
export const RING_GAP = 6;
const ringRoom = (data: NodeTextData): number =>
  data.marks?.proposed ? RING_GAP + RING_SIZE : 0;

/** A name's last word, or part of one, which keeps its ring beside it. */
export function lastPiece(name: string): [before: string, last: string] {
  const last = /(?:[^\s-]+-*|-+)\s*$/.exec(name)?.[0] ?? "";
  return [name.slice(0, name.length - last.length), last.trimEnd()];
}

/** The identifier above a name (`c4studio.label.id`, PP-376). */
export const ID_SIZE = 9;
export const ID_LEADING = 12;
const idRoom = (data: NodeTextData): number => (data.marks?.labelId ? ID_LEADING : 0);

/** A row of tags under the type line (`c4studio.tags.show`, PP-375). */
export const TAG_HEIGHT = 14;
export const TAG_GAP = 4;
export const TAG_SIZE = 9.5;
export const TAG_PAD = 6;
/** Between two tags, and between two rows of them. */
export const TAG_BETWEEN = 4;

/**
 * The tags by row, in a column `room` wide. One or two share a row, cut to
 * fit; a box with protected tags (PP-412) can have more, which take the rows
 * they need so that none is cut to nothing.
 */
export function tagRows(tags: readonly string[] | undefined, room: number): string[][] {
  if (!tags?.length) return [];
  if (tags.length <= 2) return [[...tags]];
  const rows: string[][] = [[]];
  let used = 0;
  for (const tag of tags) {
    const width = Math.min(room, measureText(tag, TAG_SIZE) + 2 * TAG_PAD);
    const row = rows[rows.length - 1];
    if (row.length && used + TAG_BETWEEN + width > room) {
      rows.push([tag]);
      used = width;
    } else {
      row.push(tag);
      used += width + (row.length > 1 ? TAG_BETWEEN : 0);
    }
  }
  return rows;
}

/** How tall those rows are. */
export function tagsHeight(tags: readonly string[] | undefined, room: number): number {
  const rows = tagRows(tags, room).length;
  return rows && rows * TAG_HEIGHT + (rows - 1) * TAG_BETWEEN;
}

const tagRoom = (data: NodeTextData, column: number): number =>
  data.marks?.tags?.length ? TAG_GAP + tagsHeight(data.marks.tags, column) : 0;

/** The sizes a node's three text fields are drawn at, and the space
    between them. */
export interface NodeTypography {
  label: number;
  labelLeading: number;
  meta: number;
  metaLeading: number;
  description: number;
  descriptionLeading: number;
  metaGap: number;
  descriptionGap: number;
}

/** c4studio's own type, as `.node` and its children set it. */
export const DEFAULT_TYPOGRAPHY: NodeTypography = {
  label: LABEL_SIZE,
  labelLeading: LABEL_LEADING,
  meta: SMALL_SIZE,
  metaLeading: SMALL_LEADING,
  description: SMALL_SIZE,
  descriptionLeading: SMALL_LEADING,
  metaGap: META_GAP,
  descriptionGap: DESC_GAP,
};

/** c4studio's own type, larger or smaller as a style's `fontSize` asks. */
function scaledTypography(scale: number): NodeTypography {
  if (scale === 1) return DEFAULT_TYPOGRAPHY;
  const label = Math.round(LABEL_SIZE * scale * 10) / 10;
  const small = Math.round(SMALL_SIZE * scale * 10) / 10;
  return {
    label,
    labelLeading: label * 1.25,
    meta: small,
    metaLeading: small * 1.3,
    description: small,
    descriptionLeading: small * 1.35,
    metaGap: META_GAP * scale,
    descriptionGap: DESC_GAP * scale,
  };
}

/**
 * The type a node is drawn in (PP-228).
 *
 * An element Structurizr placed is drawn as `structurizr-diagram.js` draws
 * it: the description at `fontSize`, the name at 1.4 times it and the
 * metadata at 0.7. Leadings are the CSS line-heights; the gaps grow in
 * proportion to c4studio's own at its 10px base.
 */
export function nodeTypography(data: NodeTextData): NodeTypography {
  const base = data.fontSize;
  if (!base) return scaledTypography(textScale(data.styleFontSize));
  // To a tenth of a pixel: 24 × 0.7 is 16.799999999999997 in floating
  // point, which would otherwise be written into every exported file.
  const label = Math.round(base * 14) / 10;
  const meta = Math.round(base * 7) / 10;
  return {
    label,
    labelLeading: label * 1.25,
    meta,
    metaLeading: meta * 1.3,
    description: base,
    descriptionLeading: base * 1.35,
    metaGap: (META_GAP * base) / SMALL_SIZE,
    descriptionGap: (DESC_GAP * base) / SMALL_SIZE,
  };
}

/** C4 metadata label per element kind, shown as `[Container: Java]`. */
const KIND_LABELS: Record<string, string> = {
  person: "Person",
  "person-external": "Person",
  system: "Software System",
  "system-external": "Software System",
  container: "Container",
  component: "Component",
  infrastructure: "Infrastructure Node",
  "container-instance": "Container",
  "system-instance": "Software System",
  group: "Group",
};

/**
 * The `[Kind: technology]` line, or null when an element style declares
 * `metadata false`. The backend blanks the technology in that case but the
 * kind is composed here, so the whole line has to be dropped explicitly.
 */
export function metaLine(data: NodeTextData): string | null {
  if (data.showMetadata === false) return null;
  if (data.marks?.type) return `[${data.marks.type}]`;
  // A custom element is no C4 kind: the line is its own metadata, or nothing.
  if (data.kind === "custom") return data.technology ? `[${data.technology}]` : null;
  const kindLabel = KIND_LABELS[data.kind ?? ""] ?? data.kind ?? "";
  if (!kindLabel) return null;
  return data.technology ? `[${kindLabel}: ${data.technology}]` : `[${kindLabel}]`;
}

/**
 * The bracketed part of a boundary's label: what it is, and its
 * technology when it has one, as `[Deployment Node: Pod]` (PP-260). Empty
 * when the style leaves it out.
 */
export function boundaryMeta(data: {
  boundaryLabel?: string;
  boundaryType?: string;
  technology?: string;
  marks?: ElementMarks;
  notation?: ElementNotation;
}): string {
  if (data.notation?.boundaryType === false) return "";
  if (data.marks?.type) return data.marks.type;
  const type = data.boundaryLabel ?? data.boundaryType ?? "";
  return data.technology ? `${type}: ${data.technology}` : type;
}

/** A boundary's label: 12px, bold name, 12px in from the left edge. */
export const BOUNDARY_LABEL_SIZE = 12;
const BOUNDARY_LABEL_INSET = 12;

/**
 * The narrowest a boundary can be and still hold its label on one line:
 * the bold name, then ` [Kind: technology]` in the regular weight, inset
 * on both sides. The label never wraps (`white-space: nowrap` on the
 * canvas), so a boundary narrower than this lets it run into whatever
 * sits beside it (PP-273).
 */
export function boundaryLabelWidth(data: {
  label?: string;
  boundaryLabel?: string;
  boundaryType?: string;
  technology?: string;
  marks?: ElementMarks;
  notation?: ElementNotation;
}): number {
  const meta = boundaryMeta(data);
  const name = measureText(data.label ?? "", BOUNDARY_LABEL_SIZE, true);
  const type = meta ? measureText(` [${meta}]`, BOUNDARY_LABEL_SIZE) : 0;
  return Math.ceil(name + type + 2 * BOUNDARY_LABEL_INSET);
}

/**
 * Split `text` into at most `maxLines` lines that fit `maxWidth`, marking
 * a clipped final line with an ellipsis as the CSS line clamp does.
 */
export function wrap(
  text: string,
  maxWidth: number,
  fontSize: number,
  maxLines: number,
  bold = false,
  tail = 0,
): string[] {
  const fits = (line: string, after = 0) =>
    measureText(line, fontSize, bold) + after <= maxWidth;
  // As much of `line` as fits with an ellipsis after it.
  const clip = (line: string) => {
    let kept = line;
    while (kept && !fits(`${kept}…`)) kept = kept.slice(0, -1);
    return `${kept.trimEnd()}…`;
  };
  // A line may break at a space or, as the browser breaks it, after a
  // hyphen: "re-plans" is "re-" glued to "plans".
  const pieces: { text: string; glue: string }[] = [];
  for (const word of text.split(/\s+/).filter(Boolean)) {
    (word.match(/[^-]+-+|[^-]+$|-+/g) ?? [word]).forEach((part, i) =>
      pieces.push({ text: part, glue: i === 0 ? " " : "" }),
    );
  }
  const lines: string[] = [];
  let current = "";
  for (const [index, piece] of pieces.entries()) {
    const candidate = current ? `${current}${piece.glue}${piece.text}` : piece.text;
    if (fits(candidate, index === pieces.length - 1 ? tail : 0)) {
      current = candidate;
      continue;
    }
    if (current) lines.push(current);
    current = fits(piece.text) ? piece.text : clip(piece.text);
    if (lines.length === maxLines) break;
  }
  if (current && lines.length < maxLines) lines.push(current);
  if (lines.length > maxLines) lines.length = maxLines;
  const visible = (line: string) => line.replace(/\s+/g, "");
  const consumed = visible(lines.join("")).replace(/…$/, "");
  if (consumed.length < visible(text).length && lines.length) {
    const last = lines[lines.length - 1];
    if (!last.endsWith("…")) lines[lines.length - 1] = clip(last);
  }
  return lines;
}

/** Whether a node renders as the C4 person silhouette. */
export function isPersonNode(data: NodeTextData): boolean {
  return (
    data.shape === "Person" ||
    data.shape === "Robot" ||
    (data.shape === undefined && (data.kind ?? "").startsWith("person"))
  );
}

/** Between a shape and the text under it (PP-401). */
export const UNDER_GAP = 6;
/** The least column that text gets: a shape may be far narrower. */
const UNDER_WIDTH = 140;
/** A shape with its text under it, when no style sizes it. */
const UNDER_SIZE = { width: 72, height: 48 };

/** Shapes that keep the size a style gives them, and how much of each side
    is inside the rectangle their text can use. */
const INSCRIBED: Record<string, number> = { Circle: 0.7, Ellipse: 0.7, Diamond: 0.5 };
/** A gateway's, when no style sizes it: too small for most names, which go
    under it. */
const DIAMOND_SIZE = 56;

type Size = { width: number; height: number };

/** The size a style gives a shape that keeps it; one side alone is both. */
function styledSize(data: NodeTextData): Size | undefined {
  const { width, height } = data.styleSize ?? {};
  const either = width ?? height ?? (data.shape === "Diamond" ? DIAMOND_SIZE : undefined);
  return either && INSCRIBED[data.shape ?? ""]
    ? { width: width ?? either, height: height ?? either }
    : undefined;
}

/** Whether a node's text is under its shape: where a style puts it, and
    where a shape of a given size has no room for it. */
export function textBelow(data: NodeTextData): boolean {
  const wanted = data.notation?.labelPosition;
  if (wanted) return wanted === "below";
  const size = styledSize(data);
  if (!size) return false;
  const share = INSCRIBED[data.shape ?? ""];
  const column = size.width * share - iconWide(data);
  const cut = Object.values(nodeTextLines(data, column))
    .flat()
    .some((line) => line.endsWith("…"));
  return cut || textHeight(data, column) > size.height * share;
}

/** The size a node's shape has whatever its text; undefined for a box that
    grows with it. */
export function shapeSize(data: NodeTextData): Size | undefined {
  if (!textBelow(data)) return styledSize(data);
  const { width, height } = data.styleSize ?? {};
  const round = INSCRIBED[data.shape ?? ""] !== undefined;
  const usual = data.shape === "Diamond" ? DIAMOND_SIZE : UNDER_SIZE.height;
  const either = round ? (width ?? height ?? usual) : undefined;
  return {
    width: width ?? either ?? UNDER_SIZE.width,
    height: height ?? either ?? UNDER_SIZE.height,
  };
}

/** How big an icon is in a shape with its text under it. */
export const underIcon = (shape: Size): number =>
  Math.min(ICON_SIZE, Math.min(shape.width, shape.height) * 0.6);

/** Where a node's shape is drawn: the whole node, less what rises above it
    and any text under it. Made larger by hand, the shape grows. */
export function shapeBox(data: NodeTextData, node: Size & { x: number; y: number }) {
  const { above } = nodeInsets(data);
  const y = node.y + above;
  const size = shapeSize(data);
  if (!size || !textBelow(data)) {
    return { x: node.x, y, width: node.width, height: node.height - above };
  }
  const room = node.height - above - UNDER_GAP - textHeight(data, node.width, false);
  // A browser's own rounding is not a resize.
  const scale =
    room > size.height + 2 ? Math.max(1, Math.min(room / size.height, node.width / size.width)) : 1;
  const [width, height] = [size.width * scale, size.height * scale];
  return { x: node.x + (node.width - width) / 2, y, width, height };
}

/** As wide as a shape that follows its name gets, before the name wraps. */
export const NODE_MAX_WIDTH = 320;
const GROWING = new Set(["Pill"]);

/**
 * How wide a node is drawn when nobody has sized it: every box the same,
 * but for a shape that grows to keep its name on one line (PP-369).
 */
export function nodeWidth(data: NodeTextData): number {
  const size = shapeSize(data);
  if (size) return textBelow(data) ? Math.max(size.width, UNDER_WIDTH) : size.width;
  const least = leastSize(data).width;
  if (!GROWING.has(data.shape ?? "")) return least;
  const beside = NODE_WIDTH - textWidth(data, NODE_WIDTH);
  const name =
    measureText(data.label ?? "", nodeTypography(data).label, true) * MEASURE_MARGIN +
    ringRoom(data);
  return Math.max(least, Math.min(NODE_MAX_WIDTH, Math.ceil(name + beside)));
}

/** Width of the text column inside a node of the given shape: `.node`'s
    width less its padding and border, as `box-sizing: border-box` has it. */
export function textWidth(data: NodeTextData, width: number = nodeWidth(data)): number {
  if (textBelow(data)) return width;
  if (styledSize(data)) return width * INSCRIBED[data.shape ?? ""] - iconWide(data);
  const extra = SHAPE_EXTRA_PAD_X[data.shape ?? ""] ?? 0;
  return width - 2 * (NODE_PAD_X + NODE_BORDER + extra) - iconWide(data);
}

/** The wrapped lines a node will show, each already capped and ellipsised,
    in a column `inner` wide. */
export function nodeTextLines(
  data: NodeTextData,
  inner: number = textWidth(data),
): {
  label: string[];
  meta: string[];
  description: string[];
} {
  const meta = metaLine(data);
  const type = nodeTypography(data);
  return {
    label: wrap(
      data.label ?? "",
      inner - 2 * labelInset(data),
      type.label,
      LABEL_MAX_LINES,
      true,
      ringRoom(data),
    ),
    meta: meta ? wrap(meta, inner, type.meta, META_MAX_LINES) : [],
    description: data.description
      ? wrap(data.description, inner, type.description, DESC_MAX_LINES)
      : [],
  };
}

/**
 * How tall a node's own text is, in a box `width` wide: the least a box can
 * be resized to (PP-224) without clipping it.
 */
export function nodeContentHeight(data: NodeTextData, width: number = nodeWidth(data)): number {
  const person = isPersonNode(data);
  if (shapeSize(data)) {
    const { height, bodyTop } = nodeDrawnBox(data, width);
    return Math.ceil(height - (person ? bodyTop : 0));
  }
  const lines = nodeTextLines(data, textWidth(data, width) / MEASURE_MARGIN);
  const type = nodeTypography(data);

  let height = iconTall(data);
  height += lines.label.length * type.labelLeading;
  if (lines.meta.length) {
    height += type.metaGap + lines.meta.length * type.metaLeading;
  }
  if (lines.description.length) {
    height += type.descriptionGap + lines.description.length * type.descriptionLeading;
  }
  height += tagRoom(data, textWidth(data, width)) + idRoom(data);
  if (iconWide(data)) height = Math.max(height, ICON_SIZE);
  height += (person ? PERSON_PAD_TOP : NODE_PAD_TOP) + NODE_PAD_BOTTOM;
  height += SHAPE_EXTRA_HEIGHT[data.shape ?? ""] ?? 0;
  height += HEIGHT_SLACK;
  return Math.ceil(height);
}

/** `.person__head`: 38px, pulled 16px into the box below it. */
export const PERSON_HEAD = 38;
export const PERSON_HEAD_DROP = PERSON_HEAD - 16;

/**
 * What `index.css` gives `.node` per shape, beyond its 10px padding and
 * 1px border: the room above the box that a cap, tab or title bar is
 * drawn in, and the padding and border that differ.
 */
const SHAPE_CSS: Record<
  string,
  { above?: number; padTop?: number; padBottom?: number; border?: number; minHeight?: number }
> = {
  Cylinder: { above: 12, padTop: 16 },
  Bucket: { above: 12, padTop: 16 },
  Folder: { above: 12 },
  WebBrowser: { above: 14 },
  Window: { above: 14 },
  Circle: { padTop: 18, padBottom: 18, minHeight: 130 },
  Ellipse: { padTop: 18, padBottom: 18, minHeight: 130 },
  Hexagon: { border: 0 },
  MobileDevicePortrait: { padTop: 14, padBottom: 14 },
  MobileDeviceLandscape: { border: 7 },
  Pill: { padTop: 14, padBottom: 14 },
  Node: { padTop: NODE_PAD_TOP + 7 },
};

/** Where a node's box and text sit, and how tall it is drawn. */
export interface DrawnBox {
  /** The whole node: what the canvas measures and lines attach to. */
  height: number;
  /** From the node's top to its box's: a person's head, a cylinder's cap. */
  bodyTop: number;
  /** From the box's top to its first line of text (icon included). */
  textTop: number;
}

/** The room around a node's text: its border, its padding above and below,
    what is drawn above the box, and the least height its shape takes. */
export function nodeInsets(
  data: NodeTextData & { border?: string; stroke?: string; strokeWidth?: number },
): { border: number; padTop: number; padBottom: number; above: number; minHeight: number } {
  const person = isPersonNode(data);
  const css = (!person && SHAPE_CSS[data.shape ?? ""]) || {};
  // An outline from an element style is set inline, on every side.
  const outlined = data.border || data.stroke || data.strokeWidth !== undefined;
  const above = person ? PERSON_HEAD_DROP : (css.above ?? 0);
  const size = shapeSize(data);
  if (size) {
    // Its text is under it, or centred in it.
    const below = textBelow(data);
    return {
      border: 0,
      padTop: below ? size.height + UNDER_GAP : 0,
      padBottom: 0,
      above,
      minHeight: below ? 0 : insideHeight(data, size, size.width),
    };
  }
  const border = outlined ? (data.strokeWidth ?? 1) : (css.border ?? NODE_BORDER);
  const padTop = person ? PERSON_PAD_TOP : (css.padTop ?? NODE_PAD_TOP);
  const padBottom = css.padBottom ?? NODE_PAD_BOTTOM;
  return {
    border,
    padTop,
    padBottom,
    above,
    minHeight: Math.max(
      css.minHeight ?? 0,
      leastSize(data).height - above,
      // One line of text is shorter than the icon beside it.
      iconWide(data) ? 2 * border + padTop + padBottom + ICON_SIZE : 0,
    ),
  };
}

/** How tall a node's lines of text are, at the CSS line-heights, which the
    leadings above round to whole pixels. */
export function textHeight(data: NodeTextData, column: number, icon = true): number {
  const lines = nodeTextLines(data, column);
  const type = nodeTypography(data);
  let text = icon ? iconTall(data) : 0;
  text += lines.label.length * type.label * 1.25;
  if (lines.meta.length) text += type.metaGap + lines.meta.length * type.meta * 1.3;
  if (lines.description.length) {
    text += type.descriptionGap + lines.description.length * type.description * 1.35;
  }
  return text + tagRoom(data, column) + idRoom(data);
}

/** A sized shape told to keep its text grows taller only when it must. */
const insideHeight = (data: NodeTextData, size: Size, width: number): number =>
  Math.max(
    size.height,
    Math.max(textHeight(data, textWidth(data, width)), iconWide(data) && ICON_SIZE) /
      INSCRIBED[data.shape ?? ""],
  );

/**
 * The node exactly as the Studio's CSS draws it, for an element with no
 * size of its own (PP-257).
 *
 * `nodeHeight` is the slot dagre reserves, with a floor and some slack so
 * text can never overlap the rank below; the Studio draws a box only as
 * tall as its text, at the top of that slot. This is that box, worked out
 * the way the browser lays it out: `border-box` sizing, each field's lines
 * at its CSS line-height, the shape's own padding, border and margin. So
 * `c4 render` draws what the Studio shows, and lines end where they do
 * there.
 */
export function nodeDrawnBox(
  data: NodeTextData & { border?: string; stroke?: string; strokeWidth?: number },
  width: number = nodeWidth(data),
): DrawnBox {
  const { border, padTop, padBottom, above, minHeight } = nodeInsets(data);

  const size = shapeSize(data);
  const below = textBelow(data);
  const text = textHeight(data, textWidth(data, width), !below);
  if (size && below) {
    const textTop = size.height + UNDER_GAP;
    return { height: above + textTop + text, bodyTop: above, textTop };
  }
  if (size) {
    const box = insideHeight(data, size, width);
    return { height: box, bodyTop: 0, textTop: (box - text) / 2 };
  }

  const natural = 2 * border + padTop + padBottom + text;
  const box = Math.max(natural, minHeight);
  // A circle centres its text in whatever height is left over.
  const textTop = border + padTop + (box - natural) / 2;
  return { height: above + box, bodyTop: above, textTop };
}

/**
 * How tall a node must be to show its text without clipping it.
 *
 * Never smaller than the kind's floor, so short-labelled nodes keep the
 * proportions the diagram is used to; taller whenever the content needs
 * it, which is the whole point.
 */
export function nodeHeight(data: NodeTextData, width: number = nodeWidth(data)): number {
  const floor =
    (isPersonNode(data) ? PERSON_MIN_HEIGHT : NODE_MIN_HEIGHT) +
    iconTall(data);
  return Math.max(floor, leastSize(data).height, nodeContentHeight(data, width));
}

/** The full box a node occupies in the layout. */
export function nodeBox(data: NodeTextData): { width: number; height: number } {
  const width = nodeWidth(data);
  // One with a size of its own needs no slack: its text is measured to fit.
  if (shapeSize(data)) return { width, height: Math.ceil(nodeDrawnBox(data, width).height) };
  return { width, height: nodeHeight(data) };
}

/**
 * The node's text in full, but only when the box could not show all of it.
 *
 * Boxes grow to fit, so this is now the exception rather than the rule —
 * a description longer than four lines, or a name longer than four. What
 * is left is genuinely long prose, and a diagram is the wrong place to
 * read it; being able to hover and see it is enough.
 */
export function nodeTooltip(data: NodeTextData): string | null {
  const lines = nodeTextLines(data);
  const meta = metaLine(data);
  const clipped =
    lines.label.some((line) => line.endsWith("…")) ||
    lines.meta.some((line) => line.endsWith("…")) ||
    lines.description.some((line) => line.endsWith("…"));
  if (!clipped) return null;
  return [data.label, meta, data.description].filter(Boolean).join("\n");
}

/** Widest an edge label's plate grows before its text wraps, padding and
    border included — `.edge-label`'s max-width, set from here (PP-222).
    `c4 render` once cut a label to one 220px line instead, losing the end
    of every long one. */
export const EDGE_LABEL_MAX_WIDTH = 160;

/** `.edge-label`'s horizontal padding plus border, each side. */
export const EDGE_LABEL_INSET_X = 6;

/** An edge label's font size; from edgeDefaults.ts' `.edge-label`. */
export const EDGE_LABEL_SIZE = 10;

/** `normal` line height at 10px, as the canvas lays a wrapped label out. */
export const EDGE_LABEL_LEADING = 12;

/**
 * The plate an edge label draws as: wrapped as the canvas wraps it, plus
 * padding. `c4 render` paints exactly this box, and the ELK layout engine
 * reserves it between ranks so labels have somewhere to go (PP-277).
 */
export function edgeLabelBox(
  text: string,
  { size, leading, maxWidth }: EdgeLabelType,
): {
  lines: string[];
  width: number;
  height: number;
} {
  const lines = wrap(text, maxWidth - 2 * EDGE_LABEL_INSET_X, size, Number.POSITIVE_INFINITY);
  const widest = Math.max(...lines.map((line) => measureText(line, size)));
  return {
    lines,
    width: widest + 2 * EDGE_LABEL_INSET_X,
    height: lines.length * leading + 4,
  };
}

/** The text a line's label is drawn in, and how wide it grows before it wraps. */
export interface EdgeLabelType {
  size: number;
  leading: number;
  maxWidth: number;
}

/**
 * The same, as a relationship style's `fontSize` and `width` have it (PP-436).
 * The leading is never less than the usual, which badges beside the text fit.
 */
export function edgeLabelType(data: {
  label?: string;
  styleFontSize?: number;
  styleWidth?: number;
}): EdgeLabelType {
  if (!data.styleFontSize && !data.styleWidth) {
    return { size: EDGE_LABEL_SIZE, leading: EDGE_LABEL_LEADING, maxWidth: EDGE_LABEL_MAX_WIDTH };
  }
  const scale = textScale(data.styleFontSize);
  const size = Math.round(EDGE_LABEL_SIZE * scale * 10) / 10;
  // No word is cut, however narrow the label is asked to be.
  const words = (data.label ?? "").split(/\s+/).map((word) => measureText(word, size));
  return {
    size,
    leading: Math.max(EDGE_LABEL_LEADING, Math.round(EDGE_LABEL_LEADING * scale)),
    maxWidth: Math.max(
      Math.round((EDGE_LABEL_MAX_WIDTH * (data.styleWidth ?? USUAL_LINE_WIDTH)) / USUAL_LINE_WIDTH),
      Math.ceil(Math.max(...words) * MEASURE_MARGIN) + 2 * EDGE_LABEL_INSET_X,
    ),
  };
}
