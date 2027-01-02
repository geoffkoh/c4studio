/**
 * Headless SVG rendering.
 *
 * The SPA draws a diagram as HTML in a React Flow canvas; `export.ts`
 * rasterises that live canvas with html-to-image, which needs a browser.
 * This module draws the same diagram as pure SVG markup from the graph
 * payload alone, so `c4 render` works in CI, in a Forge
 * resolver, or anywhere else with no DOM.
 *
 * Layout is the *same* code the SPA runs (`layout.ts`), so node positions
 * are identical rather than merely similar. What is re-implemented here is
 * only the painting: the CSS in `index.css` and the JSX in the node and
 * edge components, expressed as SVG.
 *
 * Deliberately self-contained: no external fonts or stylesheets, and theme
 * icons arrive already embedded as `data:` URIs (the Python side fetches
 * them), so an exported file renders the same wherever it is opened —
 * offline, in a wiki, or attached to a ticket.
 */

import type { Edge, Node } from "reactflow";

import type {
  ElementMarks,
  ElementNotation,
  RelationshipMarks,
  RelationshipNotation,
} from "./notation";
import { boundaryMarkPrims, markPrims, perspectiveInset } from "./marks";
import { edgeLabelLayout, hasLabel, labelColour } from "./edgeLabel";
import {
  EDGE_COLOUR,
  asEdgeLineStyle,
  EDGE_WIDTH,
} from "./edgeDefaults";
import {
  chromePlacement,
  asLayoutEngine,
  layoutGraphWithRoutes,
  needsAutoLayout,
  normalizeStoredPositions,
  withLayoutRoute,
  type RankDirection,
} from "./layout";
import { type ElkLoader } from "./layoutElk";
import { type Pins } from "./orthogonal";
import {
  asLineStyle,
  curveOffsets,
  edgeGeometry,
  type EdgeRouting,
  type LineStyle,
} from "./edgePath";
import { LOGO_GAP, LOGO_HEIGHT, logoWidth, type WorkspaceLogo } from "./logo";
import { keyDisc, markerWidthOf, noteLine, noteMarker, type MergedNote } from "./notes";
import { applyHighlight, applyPerspective, type Perspective } from "./perspective";
import { arrowheadId, arrowheadMarker, asArrowhead, legendHeadPrims } from "./arrowheads";
import {
  boundaryLabelPrims,
  boundaryPrims,
  boundarySwatchPrims,
  crossesTitle,
  titleBackground,
  titlePlatePrims,
} from "./boundary";
import { dashMarkup, dashPaint, escapeXml, FONT, swatchDash, round, textPrim, toMarkup } from "./drawing";
import { fitMono, MONO } from "./badges";
import { ringPrim } from "./ring";
import { labelBox, lineMarkPrims } from "./lineMarks";
import { cueSwatchPrims, isCue } from "./legendCue";
import { tagPrims } from "./tags";
import { HATCH_FILL, hatchPattern, isHatched } from "./hatch";
import { inkOnCanvas } from "./colour";
import { endRect, nodeEnd, outlineOf } from "./outlines";
import { NODE_STROKE, nodeShapePrims, shapeSwatchPrims } from "./shapes";
import {
  ICON_ALLOWANCE,
  EDGE_LABEL_INSET_X,
  ICON_MARGIN_BOTTOM,
  ICON_MARGIN_TOP,
  ICON_SIZE,
  iconRoom,
  nodeInsets,
  NODE_PAD_TOP,
  NODE_WIDTH,
  PERSON_PAD_TOP,
  isPersonNode,
  measureText,
  nodeDrawnBox,
  shapeBox,
  shapeSize,
  textBelow,
  textHeight,
  UNDER_GAP,
  underIcon,
  nodeTextLines,
  nodeTypography,
  DEFAULT_TYPOGRAPHY,
  nodeWidth,
  ID_LEADING,
  RING_GAP,
  RING_SIZE,
  ID_SIZE,
  labelInset,
  TAG_GAP,
  tagsHeight,
  textWidth,
  wrap,
} from "./nodeMetrics";

// ---------------------------------------------------------------------------
// The payload, matching what `webapp/graph.py` serves the SPA.
// ---------------------------------------------------------------------------

export interface GraphPayloadNode {
  id: string;
  parentId?: string;
  position?: { x: number; y: number };
  size?: { width: number; height: number };
  data: {
    label: string;
    kind: string;
    color?: string | null;
    technology?: string;
    description?: string;
    background?: string;
    textColor?: string;
    shape?: string;
    boundaryLabel?: string;
    /** Per-boundary auto-layout override (`c4studio.autolayout`). */
    rankDirection?: string;
    showMetadata?: boolean;
    /** A `data:` URI — the Python side embeds theme icons before render. */
    icon?: string;
    iconPosition?: string;
    /** Paint the icon in this one colour (`c4studio.iconTint`, PP-234). */
    iconTint?: string;
    /** Outline properties from the element style: "Solid" | "Dashed" | "Dotted". */
    border?: string;
    stroke?: string;
    strokeWidth?: number;
    /** Percentage, as Structurizr spells it. */
    opacity?: number;
    /** What `c4studio.*` keys in the element's styles ask for (PP-363). */
    notation?: ElementNotation;
    /** What the element's own `c4studio.*` properties add (PP-367 on). */
    marks?: ElementMarks;
    /** Left out by the view's highlight (PP-413). */
    muted?: boolean;
    /** Perspectives the element carries, with any `Perspective:` style
        already resolved by the server. */
    perspectives?: Perspective[];
    /** Set by `applyPerspective`: the value to badge this node with. */
    perspectiveBadge?: string;
    /** Structurizr's base text size, for an element a workspace JSON
        layout placed (PP-228). */
    fontSize?: number;
    /** A style's `fontSize`, `width` and `height` as written (PP-436). */
    styleFontSize?: number;
    styleSize?: { width?: number; height?: number };
    /** A page to open when the box is clicked: `c4 publish` links a box
        to the view that zooms into it or to its element page (PP-304).
        Wrapped as an SVG `<a>`, so the link needs no script. */
    href?: string;
  };
}

export interface GraphPayloadEdge {
  id: string;
  source: string;
  target: string;
  label?: string;
  waypoints?: [number, number][];
  /** Set when the edge was re-routed orthogonally (PP-196) or keeps ELK's
      route (PP-278), from the sidecar's `routing` section: `waypoints` are
      then the route's corners. */
  routing?: EdgeRouting;
  /** A relationship style's `routing Orthogonal` (PP-209). */
  styleRouting?: "orthogonal";
  /** A relationship style's `fontSize` and `width` as written (PP-436). */
  styleFontSize?: number;
  styleWidth?: number;
  /** Sides a re-routed edge's ends are pinned to, from the sidecar's
      `sides` section (PP-201). */
  sides?: Pins;
  /** Dragged offset from the label's computed place, from the sidecar. */
  labelOffset?: [number, number];
  /** Resolved relationship-style paint; absent fields use the defaults
      (dashed, per upstream Structurizr). */
  color?: string;
  perspectives?: Perspective[];
  lineStyle?: string;
  thickness?: number;
  /** What a style's `c4studio.*` properties set (PP-363 on). */
  notation?: RelationshipNotation;
  /** What its own `c4studio.*` properties add (PP-367 on). */
  marks?: RelationshipMarks;
  /** Left out by the view's highlight (PP-413). */
  muted?: boolean;
  /** Percentage, as Structurizr spells it (0–100). */
  opacity?: number;
  /** Faded for want of the shown perspective: the label fades too, as
      `.edge-label--future` fades it on the canvas. */
  dimmed?: boolean;
  /** Set by `applyPerspective`: the value to badge this line's label with,
      drawn after the text as the canvas's `.edge-label__perspective` is
      (PP-272). A line with no label gets none, as on the canvas. */
  perspectiveBadge?: string;
  /** A dynamic view's step number. */
  order?: number;
}

export interface LegendEntry {
  /** What the row explains; a relationship row draws a line, not a box. */
  kind?: "element" | "relationship";
  label: string;
  colour?: string;
  /** Element rows only. */
  shape?: string;
  /** "Dashed" | "Dotted" | "Solid" | "" — the swatch must show what the row claims. */
  border?: string;
  /** A styled boundary's outline (PP-364). */
  stroke?: string;
  strokeWidth?: number;
  notation?: ElementNotation & RelationshipNotation;
  /** The row explains one style rule, which sets only these (PP-383). */
  cue?: boolean;
  textColour?: string;
  opacity?: number;
  /** Relationship rows only; absent fields fall back to the line defaults. */
  lineStyle?: string;
  thickness?: number;
  /** More swatches, for other rules with this label (PP-406). */
  also?: LegendEntry[];
}

export interface GraphPayload {
  nodes: GraphPayloadNode[];
  edges: GraphPayloadEdge[];
  rankDirection?: RankDirection;
  /** Spacing the view declared via `autoLayout`, honoured by the layout. */
  rankSeparation?: number;
  nodeSeparation?: number;
  /** `c4studio.layout.engine` for this view: `elk` or `dagre`. The server
      names one for every view (ELK unless chosen, PP-305); none means dagre. */
  layoutEngine?: string;
  /** Distinct styles used by this view, derived in the graph layer. */
  legend?: LegendEntry[];
  /** What each merged line's `[n]` stands for (PP-229), keyed in the
      legend panel under its swatches. */
  notes?: MergedNote[];
  /** Dragged title/legend positions from the layout sidecar, in diagram
      coordinates, keyed "title" / "legend". Absent chrome keeps the
      placement this renderer computes (PP-180). */
  chrome?: Record<string, [number, number]>;
  /** The view's line style from the layout sidecar (PP-222); Bezier when
      absent, as in the Studio. */
  lineStyle?: string;
  /** The workspace logo, drawn before the title (PP-237). Embedded as a
      `data:` URI by the Python side, as node icons are. */
  workspaceIcon?: WorkspaceLogo;
}

export interface RenderOptions {
  /** Draw the title as a heading above the diagram (default: true). */
  showTitle?: boolean;
  /** Draw the legend below the diagram (default: true when entries exist). */
  showLegend?: boolean;
  /** Show one perspective: fade what lacks it, badge what carries it, and
      rebuild the legend from its values (PP-178). */
  perspective?: string;
  /** Blank margin around the diagram bounds. */
  padding?: number;
  /** Page background; `null` leaves it transparent. */
  background?: string | null;
  /** `<title>` element, for accessibility and image viewers. */
  title?: string;
  /** How to load elkjs when the payload asks for the ELK engine; without
      one such a view is laid out with dagre (PP-277). */
  loadElk?: ElkLoader;
}

// ---------------------------------------------------------------------------
// Paint, mirroring index.css and the node components.
// ---------------------------------------------------------------------------



const FALLBACK_FILL = "#78909c";
const TEXT_COLOUR = "#ffffff";

// `.boundary__label`: bottom-left, the type italicised beside the name.

// Title band and legend. Both sit outside the diagram bounds, so they
// extend the canvas rather than overlapping any element.
const TITLE_SIZE = 18;
const TITLE_COLOUR = "#172b4d";
const TITLE_GAP = 20;
const LEGEND_SWATCH = 14;
const LEGEND_LABEL_SIZE = 11;
const LEGEND_LABEL_COLOUR = "#44546f";
const LEGEND_MAX_ROWS = 6;
// The perspective value badge, matching `.node__perspective` in the app.
const BADGE_SIZE = 10;
const BADGE_HEIGHT = 16;
// The legend as `.legend` and its children lay it out in the Studio
// (PP-264): a grid filled down six rows at a time, each column as wide as
// its widest row, 6px between rows and 22 between columns, inside 10px by
// 12px of padding and a 1px border. A label is at most 200px wide and
// wraps past it; a note line at 420. Text is 11px at the font's `normal`
// line height, which the browser rounds to whole pixels: 13, measured.
const LEGEND_PAD_Y = 10;
const LEGEND_PAD_X = 12;
const LEGEND_BORDER = 1;
const LEGEND_ROW_GAP = 6;
const LEGEND_COLUMN_GAP = 22;
const LEGEND_SWATCH_GAP = 8;
const LEGEND_LABEL_MAX_WIDTH = 200;
const LEGEND_LEADING = 13;
/** `.legend__swatch--line`, the miniature relationship. */
const LEGEND_LINE_SWATCH = { width: 18, height: 12 };
// The key to merged lines under the swatches (PP-229), `.legend__notes`:
// 6px between notes and between a marker and its lines, and a rule 8px
// below the swatches with 8px under it.
const NOTE_LINE_WIDTH = 420;
const NOTE_GAP = 6;
const NOTE_RULE_GAP = 8;
const NOTE_MARKER_GAP = 6;
// From edgeDefaults.ts, which deliberately imports no reactflow so this
// headless path can share it. They used to be separate copies.
const ARROW = 10;
const EDGE_LABEL_COLOUR = "#6b7684"; // --muted
const EDGE_LABEL_BG = "rgba(255,255,255,0.92)";
const EDGE_LABEL_BORDER = "#e2e5ea"; // --border
/** The edge label's perspective pill: `--accent` on `--accent-soft`. */
const EDGE_BADGE_COLOUR = "#1976d2";
const EDGE_BADGE_BG = "#e8f1fb";
/** `.edge-label__perspective`: margin-left 6px, padding 0 5px. */
const EDGE_BADGE_GAP = 6;
const EDGE_BADGE_PAD = 5;
/** `.edge-label--future`: a dimmed edge's label, faded less than its line. */
const DIMMED_LABEL_OPACITY = 0.15;

interface Point {
  x: number;
  y: number;
}

interface Placed {
  id: string;
  /** The boundary it is in. */
  parent?: string;
  x: number;
  y: number;
  width: number;
  height: number;
  isBoundary: boolean;
  isPerson: boolean;
  /** From the node's top to its first line of text; absent on a box with
      a size of its own, which centres its text as Structurizr does. */
  textTop?: number;
  data: GraphPayloadNode["data"];
}

// ---------------------------------------------------------------------------
// Text
// ---------------------------------------------------------------------------

/**
 * The title row from its top-left corner: the logo, then the text centred
 * on it, as `.diagram-title` lays them out with flexbox in the Studio.
 */
function paintTitle(
  title: string,
  logo: WorkspaceLogo | undefined,
  x: number,
  y: number,
): string {
  if (!logo) {
    return textLine(title, x, y + TITLE_SIZE, TITLE_SIZE, TITLE_COLOUR, 1, 600, "start");
  }
  const width = logoWidth(logo);
  const row = Math.max(TITLE_SIZE, LOGO_HEIGHT);
  // The text's baseline sits about a third of its size below the middle.
  const baseline = y + row / 2 + TITLE_SIZE * 0.35;
  return (
    `<image x="${round(x)}" y="${round(y + (row - LOGO_HEIGHT) / 2)}" ` +
    `width="${round(width)}" height="${LOGO_HEIGHT}" ` +
    `preserveAspectRatio="xMidYMid meet" href="${escapeXml(logo.src)}"/>` +
    textLine(title, x + width + LOGO_GAP, baseline, TITLE_SIZE, TITLE_COLOUR, 1, 600, "start")
  );
}

/**
 * Mark a drawn thing for a script to find (PP-313): `c4 publish` makes a
 * diagram interactive by looking boxes and lines up by these attributes.
 * Attributes only; nothing drawn changes, and a viewer with no script
 * ignores them.
 */
function hooked(
  className: string,
  attributes: Record<string, string | number | undefined>,
  markup: string,
): string {
  const named = Object.entries(attributes)
    .filter(([, value]) => value !== undefined && value !== "")
    .map(([name, value]) => ` data-c4-${name}="${escapeXml(String(value))}"`)
    .join("");
  return `<g class="${className}"${named}>${markup}</g>`;
}

/** Wrap `markup` in a link when the node has one (PP-304). */
function linked(href: string | undefined, label: string, markup: string): string {
  if (!href) return markup;
  return (
    `<a href="${escapeXml(href)}" class="c4-link">` +
    `<title>${escapeXml(label)}</title>${markup}</a>`
  );
}

function textLine(
  content: string,
  x: number,
  y: number,
  size: number,
  colour: string,
  opacity = 1,
  weight = 400,
  anchor = "middle",
): string {
  const fill = opacity === 1 ? colour : `${colour}" opacity="${opacity}`;
  return (
    `<text x="${round(x)}" y="${round(y)}" font-family="${FONT}" ` +
    `font-size="${size}" font-weight="${weight}" text-anchor="${anchor}" ` +
    `fill="${fill}">${escapeXml(content)}</text>`
  );
}

// ---------------------------------------------------------------------------
// Geometry
// ---------------------------------------------------------------------------

/** Absolute positions: React Flow nests children inside their parent. */
function place(nodes: Node[]): Map<string, Placed> {
  const byId = new Map(nodes.map((n) => [n.id, n]));
  const placed = new Map<string, Placed>();

  const absolute = (node: Node): Point => {
    let x = node.position.x;
    let y = node.position.y;
    let parent = node.parentNode ? byId.get(node.parentNode) : undefined;
    while (parent) {
      x += parent.position.x;
      y += parent.position.y;
      parent = parent.parentNode ? byId.get(parent.parentNode) : undefined;
    }
    return { x, y };
  };

  for (const node of nodes) {
    const { x, y } = absolute(node);
    const data = (node.data ?? {}) as GraphPayloadNode["data"];
    const isBoundary = node.type === "boundary";
    const isPerson = !isBoundary && isPersonNode(data);
    const width = Number(node.style?.width ?? (isBoundary ? NODE_WIDTH : nodeWidth(data)));
    // A box with no size of its own is drawn as the Studio draws it: as
    // tall as its text, at the top of the slot dagre reserved (PP-257).
    const drawn = isBoundary || node.style?.height ? undefined : nodeDrawnBox(data, width);
    placed.set(node.id, {
      id: node.id,
      parent: node.parentNode,
      x,
      y,
      width,
      height: Number(node.style?.height ?? drawn?.height ?? 0),
      isBoundary,
      isPerson,
      ...(drawn ? { textTop: drawn.bodyTop + drawn.textTop } : {}),
      data,
    });
  }
  return placed;
}

// ---------------------------------------------------------------------------
// Painting
// ---------------------------------------------------------------------------

function fillOf(data: GraphPayloadNode["data"]): string {
  return data.background || data.color || FALLBACK_FILL;
}

/**
 * Where a line's baseline sits below the middle of its line box, per pixel
 * of font size: the font's ascent less half its height, as CSS centres the
 * glyphs in the box. SF Pro's ascent is 0.952em and descent 0.241em.
 */
const LINE_BOX_BASELINE = 0.952 - (0.952 + 0.241) / 2;

function paintNode(node: Placed): string {
  const fill = fillOf(node.data);
  const below = textBelow(node.data);
  const sized = shapeSize(node.data) !== undefined;
  const colour = below ? inkOnCanvas(node.data.textColor) : node.data.textColor || TEXT_COLOUR;
  // A colour chosen for the smaller text is drawn as chosen; the name's,
  // used for it otherwise, a little fainter than the name.
  const secondary = node.data.notation?.secondaryColor;
  const chosen = below && secondary ? inkOnCanvas(secondary) : secondary;
  const second = chosen ?? colour;
  const faint = (opacity: number) => (chosen ? 1 : opacity);
  const parts: string[] = [];

  // The box, and a person's head above it (`.person__head`: 38px, pulled
  // 16px into the box).
  const body: Placed = { ...node, ...shapeBox(node.data, node) };
  parts.push(toMarkup(nodeShapePrims(node.data, body, fill)));

  const innerWidth = textWidth(node.data, node.width);
  // An icon at the left of the text moves the text's middle with it.
  const beside = iconRoom(node.data);
  const centreX = node.x + (node.width + beside) / 2;
  const type = nodeTypography(node.data);
  // The box was measured to fit these lines, so each field gets its full
  // allowance. The description used to be handed whatever vertical room a
  // long name had left over, which is how a three-line name silently cost
  // it two of its own.
  const {
    label: labelLines,
    meta: metaLines,
    description: descriptionLines,
  } = nodeTextLines(node.data, innerWidth);

  const tags = node.data.marks?.tags;
  const tagsTall = tagsHeight(tags, innerWidth);
  const paintTags = (top: number) =>
    parts.push(toMarkup(tagPrims(tags, centreX, top, innerWidth)));

  // A line of the name; the last has the ring beside it, both centred.
  const paintName = (line: string, baseline: number) => {
    const ringed = node.data.marks?.proposed && line === labelLines[labelLines.length - 1];
    if (!ringed) {
      parts.push(textLine(line, centreX, baseline, type.label, colour, 1, 600));
      return;
    }
    // Anchored at its end, so the gap is the same whatever font draws it.
    const end = centreX + (measureText(line, type.label, true) - RING_GAP - RING_SIZE) / 2;
    parts.push(textLine(line, end, baseline, type.label, colour, 1, 600, "end"));
    parts.push(toMarkup([ringPrim(end + RING_GAP, baseline - type.label * 0.35, colour)]));
  };

  const padTop = node.isPerson ? PERSON_PAD_TOP : NODE_PAD_TOP;
  // The baselines below were tuned from the padding's edge, inside the
  // 1px border the Studio's text also sits within.
  let cursor = node.textTop !== undefined ? node.y + node.textTop - 1 : body.y + padTop;
  if (below) cursor = body.y + body.height + UNDER_GAP - 1;
  else if (sized) cursor = body.y + (body.height - textHeight(node.data, innerWidth)) / 2 - 1;
  else if (beside && node.textTop === undefined) {
    // Sized by hand, with the text still level with its icon.
    const { border, padTop: over, padBottom } = nodeInsets(node.data);
    const room = body.height - 2 * border - over - padBottom;
    cursor = body.y + border + over + Math.max(0, (room - textHeight(node.data, innerWidth)) / 2) - 1;
  }
  // A box Structurizr sized keeps its text centred in it, as Structurizr
  // draws it (PP-228); every other box grew to fit its text, top down.
  else if (node.data.fontSize) {
    const icon = node.data.icon?.startsWith("data:") && !beside ? ICON_ALLOWANCE : 0;
    const text =
      icon +
      labelLines.length * type.labelLeading +
      (metaLines.length ? type.metaGap + metaLines.length * type.metaLeading : 0) +
      (descriptionLines.length
        ? type.descriptionGap + descriptionLines.length * type.descriptionLeading
        : 0) +
      (tags ? TAG_GAP + tagsTall : 0) +
      (node.data.marks?.labelId ? ID_LEADING : 0);
    cursor = body.y + Math.max(padTop, (body.height - text) / 2);
  }

  // Only `data:` URIs are drawn: a remote href would make the exported
  // file depend on the network, which is the point of embedding them.
  const icon = node.data.icon;
  if (icon && icon.startsWith("data:")) {
    const tint = node.data.iconTint ? ` filter="url(#${tintFilterId(node.data.iconTint)})"` : "";
    const size = below ? underIcon(body) : ICON_SIZE;
    const position = below ? "Inside" : node.data.iconPosition;
    const { padTop: over, padBottom } = nodeInsets(node.data);
    const left = position === "Left" ? centreX - innerWidth / 2 - beside : centreX - size / 2;
    const top =
      position === "Inside"
        ? body.y + (body.height - size) / 2
        : position === "Left"
          ? body.y + (body.height + over - padBottom - size) / 2
          : position === "Bottom"
            ? cursor + textHeight(node.data, innerWidth) - ICON_MARGIN_TOP - size
            : cursor + ICON_MARGIN_TOP;
    parts.push(
      `<image x="${round(left)}" y="${round(top)}" ` +
        `width="${round(size)}" height="${round(size)}" preserveAspectRatio="xMidYMid meet" ` +
        `href="${escapeXml(icon)}"${tint}/>`,
    );
    if (!position || position === "Top") cursor += ICON_MARGIN_TOP + ICON_SIZE + ICON_MARGIN_BOTTOM;
  }
  const { labelId } = node.data.marks ?? {};
  if (labelId) {
    const id = fitMono(labelId, ID_SIZE, innerWidth - 2 * labelInset(node.data));
    parts.push(
      toMarkup([
        textPrim(id, centreX, cursor + ID_SIZE, ID_SIZE, second, {
          fontFamily: MONO,
          textAnchor: "middle",
          fillOpacity: chosen ? undefined : 0.85,
        }),
      ]),
    );
    cursor += ID_LEADING;
  }
  if (type !== DEFAULT_TYPOGRAPHY) {
    // A box Structurizr sized, or one whose style sets its text, lays its lines out as CSS does, in line
    // boxes, so `c4 render` matches the Studio (PP-228). The shortcut
    // below, tuned at 10 and 13px, drifts by most of a line at 24px once
    // the fields differ in size.
    const fields = [
      [labelLines, type.label, type.labelLeading, 0, 1, 600],
      [metaLines, type.meta, type.metaLeading, type.metaGap, faint(0.85), 400],
      [descriptionLines, type.description, type.descriptionLeading, type.descriptionGap, faint(0.8), 400],
    ] as const;
    for (const [lines, size, leading, gap, opacity, weight] of fields) {
      if (lines === descriptionLines && tags) {
        paintTags(cursor + TAG_GAP);
        cursor += TAG_GAP + tagsTall;
      }
      if (!lines.length) continue;
      cursor += gap;
      for (const line of lines) {
        const baseline = cursor + leading / 2 + LINE_BOX_BASELINE * size;
        if (lines === labelLines) paintName(line, baseline);
        else parts.push(textLine(line, centreX, baseline, size, second, opacity, weight));
        cursor += leading;
      }
    }
  } else {
    cursor += type.label;

    for (const line of labelLines) {
      paintName(line, cursor);
      cursor += type.labelLeading;
    }

    if (metaLines.length) {
      cursor += type.metaGap;
      for (const line of metaLines) {
        parts.push(textLine(line, centreX, cursor, type.meta, second, faint(0.85)));
        cursor += type.metaLeading;
      }
    }

    if (tags) {
      // `cursor` is where the next line's baseline would be.
      const leading = metaLines.length ? type.metaLeading : type.labelLeading;
      paintTags(cursor - leading + 2 + TAG_GAP);
      cursor += TAG_GAP + tagsTall;
    }

    if (descriptionLines.length) {
      cursor += type.descriptionGap - type.descriptionLeading + type.description;
      for (const line of descriptionLines) {
        parts.push(textLine(line, centreX, cursor, type.description, second, faint(0.8)));
        cursor += type.descriptionLeading;
      }
    }
  }

  // The perspective value, on the top border — the same place the viewer
  // puts it, and outside the measured box, so a badge never costs the
  // node's own text a line.
  const badge = node.data.perspectiveBadge;
  if (badge) {
    const badgeWidth = measureText(badge, BADGE_SIZE) + 10;
    const badgeX = node.x + perspectiveInset(node.data, body);
    const badgeY = node.y - BADGE_HEIGHT / 2;
    parts.push(
      `<rect x="${round(badgeX)}" y="${round(badgeY)}" width="${round(badgeWidth)}" ` +
        `height="${BADGE_HEIGHT}" rx="7" ry="7" fill="${EDGE_LABEL_BG}" ` +
        `stroke="${EDGE_LABEL_BORDER}"/>` +
        textLine(
          badge,
          badgeX + badgeWidth / 2,
          badgeY + BADGE_HEIGHT - 4,
          BADGE_SIZE,
          EDGE_LABEL_COLOUR,
          1,
          600,
        ),
    );
  }

  parts.push(
    toMarkup(markPrims(node.data, body, badge ? measureText(badge, BADGE_SIZE) + 10 + perspectiveInset(node.data, body) : 0)),
  );

  // Structurizr's opacity is a percentage over the whole element, so it
  // wraps the finished node — the label must fade with its box, not stay
  // crisp on top of a washed-out shape.
  const opacity = node.data.opacity;
  const markup =
    opacity !== undefined && opacity < 100
      ? `<g opacity="${round(Math.max(0, opacity) / 100)}">${parts.join("")}</g>`
      : parts.join("");
  return hooked("c4-node", { id: node.id }, linked(node.data.href, node.data.label ?? "", markup));
}

function faded({ data }: Placed, markup: string): string {
  const { opacity } = data;
  return opacity !== undefined && opacity < 100
    ? `<g opacity="${round(Math.max(0, opacity) / 100)}">${markup}</g>`
    : markup;
}

/** A boundary, without its title when that is `raised` over the lines. */
function paintBoundary(node: Placed, raised: boolean): string {
  const markup =
    toMarkup(boundaryPrims(node.data, node)) +
    // Only the label links, never the whole area: a click on empty space
    // inside a boundary is too easy to make by accident.
    (raised
      ? ""
      : linked(node.data.href, node.data.label ?? "", toMarkup(boundaryLabelPrims(node.data, node)))) +
    toMarkup(boundaryMarkPrims(node.data, node));
  return hooked("c4-boundary", { id: node.id }, faded(node, markup));
}

/** The title of a boundary a line runs through, for over the lines. */
function paintRaisedTitle(node: Placed, placed: Map<string, Placed>): string {
  const chain: Placed["data"][] = [];
  for (let at: Placed | undefined = node; at; at = at.parent ? placed.get(at.parent) : undefined) {
    chain.unshift(at.data);
  }
  const plate = toMarkup(titlePlatePrims(node.data, node, titleBackground(chain)));
  const words = toMarkup(boundaryLabelPrims(node.data, node));
  return hooked(
    "c4-boundary-title",
    { id: node.id },
    faded(node, plate + linked(node.data.href, node.data.label ?? "", words)),
  );
}

/** One tint filter per icon colour (PP-234). */
function tintFilterId(colour: string): string {
  return `tint-${colour.replace(/[^A-Za-z0-9]/g, "")}`;
}

/**
 * Flood the icon's own alpha with the tint: the Studio's CSS mask in SVG
 * 1.1 terms, which every SVG viewer draws, where `mask-type="alpha"` is
 * SVG 2 and not.
 */
function tintFilterDefs(nodes: GraphPayloadNode[]): string {
  const colours = new Set<string>();
  for (const node of nodes) {
    if (node.data.iconTint && node.data.icon?.startsWith("data:")) colours.add(node.data.iconTint);
  }
  return [...colours]
    .map(
      (colour) =>
        `<filter id="${tintFilterId(colour)}" color-interpolation-filters="sRGB">` +
        `<feFlood flood-color="${escapeXml(colour)}"/>` +
        `<feComposite in2="SourceAlpha" operator="in"/></filter>`,
    )
    .join("");
}

/** The hatch pattern, once, when anything uses it. */
const hatchDefs = ({ nodes, legend }: GraphPayload): string =>
  [...nodes.map((n) => n.data), ...(legend ?? [])].some(isHatched)
    ? toMarkup([hatchPattern()])
    : "";

/** One arrowhead marker per line colour, so heads match their lines. */
function arrowMarkerId(colour: string): string {
  return `arrow-${colour.replace(/[^A-Za-z0-9]/g, "")}`;
}

function arrowMarkerDefs(edges: GraphPayloadEdge[]): string {
  const colours = new Set<string>([EDGE_COLOUR]);
  const chosen = new Map<string, string>();
  for (const edge of edges) {
    const kind = asArrowhead(edge.notation?.arrowhead);
    if (kind) {
      const colour = edge.color || EDGE_COLOUR;
      const marker = arrowheadMarker(kind, colour, edge.thickness ?? EDGE_WIDTH);
      if (marker) chosen.set(String(marker.attrs.id), toMarkup([marker]));
    } else if (edge.color) colours.add(edge.color);
  }
  const own = [...colours]
    .map(
      (colour) =>
        `<marker id="${arrowMarkerId(colour)}" viewBox="0 0 10 10" refX="9" refY="5" ` +
        `markerWidth="${ARROW}" markerHeight="${ARROW}" markerUnits="userSpaceOnUse" ` +
        `orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="${colour}"/>` +
        `</marker>`,
    )
    .join("");
  return own + [...chosen.values()].join("");
}

function paintEdge(
  edge: GraphPayloadEdge,
  placed: Map<string, Placed>,
  lineStyle: LineStyle | undefined,
  curveOffset: number | undefined,
): PaintedEdge {
  const source = placed.get(edge.source);
  const target = placed.get(edge.target);
  if (!source || !target) return { line: "", label: "", path: "", extent: [] };

  // The canvas's own geometry (PP-222): the same line style, the same
  // offset between parallel lines, the same label point.
  const end = (node: Placed) => 
    node.isBoundary ? endRect(node, node.data.notation?.shape) : nodeEnd(node, node.data);
  const geometry = edgeGeometry({
    source: end(source),
    target: end(target),
    lineStyle,
    waypoints: edge.waypoints,
    curveOffset,
    routing: edge.routing,
    styleRouting: edge.styleRouting,
    sides: edge.sides,
  });
  const d = roundPath(geometry.path);

  const colour = edge.color || EDGE_COLOUR;
  const strokeWidth = edge.thickness ?? EDGE_WIDTH;
  // As element borders and `edgePaint.ts` have it, so dashes look alike.
  const dash = dashMarkup(dashPaint(asEdgeLineStyle(edge.lineStyle), strokeWidth));
  const opacity =
    edge.opacity !== undefined ? ` opacity="${edge.opacity / 100}"` : "";
  const kind = asArrowhead(edge.notation?.arrowhead);
  const marker = kind ? arrowheadId(kind, colour, strokeWidth) : arrowMarkerId(colour);
  const path = hooked(
    "c4-edge",
    { id: edge.id, source: edge.source, target: edge.target, order: edge.order },
    `<path d="${d}" fill="none" stroke="${colour}" ` +
      `stroke-width="${strokeWidth}"${dash}${opacity}` +
      (kind === "none" ? "/>" : ` marker-end="url(#${marker})"/>`) +
      toMarkup(lineMarkPrims(edge.marks, geometry.path, colour, labelBox(edge, geometry))),
  );

  // What the line covers, so the document is sized to hold it (PP-312): a
  // line routed around the boxes would otherwise be cut off at their edge.
  // Every point of the path, control points included, widened by the
  // arrowhead and the stroke.
  const reach = ARROW / 2 + strokeWidth;
  const extent: Rect[] = pathPoints(geometry.path).map(([x, y]) => ({
    x: x - reach,
    y: y - reach,
    width: 2 * reach,
    height: 2 * reach,
  }));

  if (!hasLabel(edge)) return { line: path, label: "", path: geometry.path, extent };

  // The offset is stored relative to the computed point, not absolutely,
  // so a label dragged clear of a crossing line stays clear of it after a
  // re-layout (PP-180).
  const cx = geometry.labelX + (edge.labelOffset?.[0] ?? 0);
  const cy = geometry.labelY + (edge.labelOffset?.[1] ?? 0);
  // Wrapped as the canvas wraps it, never cut (PP-222).
  const box = edgeLabelLayout(edge);
  const { lines, height } = box;
  const { size, leading } = box.type;
  // The perspective badge follows the last line, as the canvas's inline
  // pill does, widening the box when that row is the widest (PP-272).
  const badge = edge.perspectiveBadge;
  const badgeWidth = badge
    ? measureText(badge, size, true) + 2 * EDGE_BADGE_PAD
    : 0;
  const last = lines.length - 1;
  const ink = labelColour(edge, colour) ?? EDGE_LABEL_COLOUR;
  const rows = lines.map((line, i) => {
    const text = measureText(line, size);
    // The relationship's own badges follow its first line (PP-367).
    const after = i === 0 ? box.after : 0;
    const pill = badge && i === last ? EDGE_BADGE_GAP + badgeWidth : 0;
    return { line, text, after, pill, width: text + after + pill };
  });
  const width = Math.max(
    box.width,
    ...rows.map((row) => row.width + 2 * EDGE_LABEL_INSET_X),
  );
  const top = cy - height / 2;
  const middle = (i: number): number =>
    top + 2 + leading * i + leading / 2;
  const baseline = (i: number): number => middle(i) + 0.35 * size;
  const label =
    (box.bare && !badge
      ? ""
      : `<rect x="${round(cx - width / 2)}" y="${round(top)}" width="${round(width)}" ` +
    `height="${round(height)}" rx="4" ry="4" fill="${EDGE_LABEL_BG}" stroke="${EDGE_LABEL_BORDER}"/>`) +
    rows
      .map((row, i) => {
        if (!row.after && !row.pill) {
          return textLine(row.line, cx, baseline(i), size, ink);
        }
        const left = cx - row.width / 2;
        return row.line
          ? textLine(row.line, left, baseline(i), size, ink, 1, 400, "start")
          : "";
      })
      .join("") +
    toMarkup(box.afterPrims(cx - rows[0].width / 2 + rows[0].text, middle(0))) +
    (badge
      ? (() => {
          const row = rows[last];
          const x = cx - row.width / 2 + row.text + row.after + EDGE_BADGE_GAP;
          return (
            `<rect x="${round(x)}" y="${round(top + 2 + leading * last)}" width="${round(badgeWidth)}" ` +
            `height="${leading}" rx="6" ry="6" fill="${EDGE_BADGE_BG}"/>` +
            textLine(badge, x + badgeWidth / 2, baseline(last), size, EDGE_BADGE_COLOUR, 1, 600)
          );
        })()
      : "");
  // A style's opacity fades the line and leaves its label readable, as on
  // the canvas (PP-262). A dimmed edge's label fades with it: crisp over a
  // faded line, it would read as belonging to something the perspective
  // says it does not.
  extent.push({ x: cx - width / 2, y: top, width, height });
  return {
    line: path,
    path: geometry.path,
    label: hooked(
      "c4-edge-label",
      { id: edge.id },
      edge.dimmed ? `<g opacity="${DIMMED_LABEL_OPACITY}">${label}</g>` : label,
    ),
    extent,
  };
}

/** A rectangle in diagram coordinates. */
interface Rect {
  x: number;
  y: number;
  width: number;
  height: number;
}

/** One line, painted: the path, its label, and the area they cover. */
interface PaintedEdge {
  line: string;
  label: string;
  /** The line itself, as path data. */
  path: string;
  extent: Rect[];
}

/** Every coordinate pair in path data, in order. Each command this file's
    paths use (`M`, `L`, `C`, `Q`) takes only x, y pairs. */
export function pathPoints(d: string): [number, number][] {
  const numbers = (d.match(/-?\d+(?:\.\d+)?(?:e-?\d+)?/g) ?? []).map(Number);
  const points: [number, number][] = [];
  for (let i = 0; i + 1 < numbers.length; i += 2) {
    points.push([numbers[i], numbers[i + 1]]);
  }
  return points;
}

/** Path data with every number rounded, as the rest of this file writes. */
/** Path data with rounded numbers, in one spelling — `M 1 2 L 3 4` — so
    what a style draws reads the same whichever builder made it. */
function roundPath(d: string): string {
  return d
    .replace(/-?\d+(?:\.\d+)?(?:e-?\d+)?/g, (n) => String(round(Number(n))))
    .replace(/,/g, " ")
    .replace(/\s*([MLCQ])\s*/g, " $1 ")
    .trim();
}

/** Widest line a 14px swatch can show and still read as a line. */
const LEGEND_LINE_MAX_WIDTH = 3;

/**
 * A miniature relationship: the line as styled, with an arrowhead.
 *
 * Drawn as an explicit triangle rather than through `marker-end`, so the
 * row does not depend on a marker def existing for this colour.
 */
function legendLineSwatch(entry: LegendEntry, x: number, y: number): string {
  const colour = entry.colour || EDGE_COLOUR;
  const width = Math.min(entry.thickness ?? EDGE_WIDTH, LEGEND_LINE_MAX_WIDTH);
  // Swatch-scale dashes, not the edge's width-scaled ones: an 18px line
  // at the real ratios fits a single dash and reads as solid, which is
  // the one thing the row exists to distinguish. Same patterns the
  // element border swatch uses. The geometry is the Studio's 18x12 SVG.
  const dash = dashMarkup(swatchDash(asEdgeLineStyle(entry.lineStyle), width));
  const kind = asArrowhead(entry.notation?.arrowhead);
  if (kind) {
    return (
      `<path d="M${round(x)} ${round(y + 6)} H${round(x + (kind === "none" ? 18 : 14))}" fill="none" ` +
      `stroke="${colour}" stroke-width="${width}"${dash}/>` +
      toMarkup(legendHeadPrims(kind, colour, x, y))
    );
  }
  return (
    `<path d="M${round(x)} ${round(y + 6)} H${round(x + 11)}" fill="none" ` +
    `stroke="${colour}" stroke-width="${width}"${dash}/>` +
    `<path d="M${round(x + 10)} ${round(y + 2.5)} L${round(x + 17)} ${round(y + 6)} ` +
    `L${round(x + 10)} ${round(y + 9.5)} Z" fill="${colour}"/>`
  );
}

/** A miniature of the node shape, so the swatch reads as what it explains. */
function legendSwatch(entry: LegendEntry, x: number, y: number): string {
  if (isCue(entry)) return toMarkup(cueSwatchPrims(entry, x, y, LEGEND_SWATCH));
  if (entry.kind === "relationship" && entry.opacity !== undefined) {
    return `<g opacity="${entry.opacity / 100}">${legendLineSwatch(entry, x, y)}</g>`;
  }
  const swatch = plainSwatch(entry, x, y);
  // A boundary's and our own shapes' swatches hatch themselves.
  return isHatched(entry) && entry.shape !== "Boundary" && !outlineOf(entry.shape)
    ? swatch + plainSwatch({ ...entry, colour: HATCH_FILL }, x, y)
    : swatch;
}

function plainSwatch(entry: LegendEntry, x: number, y: number): string {
  if (entry.kind === "relationship") return legendLineSwatch(entry, x, y);
  const size = LEGEND_SWATCH;
  const half = size / 2;
  const fill = entry.colour || FALLBACK_FILL;
  // A patterned outline has to be visible at 14px to say anything, and the
  // default node stroke (12% black) is not. Darken it only when there is a
  // pattern to show, so solid swatches keep their light edge.
  const stroke =
    entry.border === "Dashed" || entry.border === "Dotted"
      ? ` stroke="${LEGEND_LABEL_COLOUR}" stroke-width="1.25"` +
        dashMarkup(swatchDash(entry.border, 1.25))
      : ` stroke="${NODE_STROKE}" stroke-width="1"`;
  switch (entry.shape) {
    case "Boundary":
      // The one entry that explains an outline as much as a fill.
      return toMarkup(boundarySwatchPrims(entry, x, y, size));
    case "Person":
    case "Robot":
      return (
        `<circle cx="${round(x + half)}" cy="${round(y + 4)}" r="3.5" fill="${fill}"${stroke}/>` +
        `<rect x="${round(x)}" y="${round(y + 6)}" width="${size}" height="${size - 6}" ` +
        `rx="3" fill="${fill}"${stroke}/>`
      );
    case "Cylinder":
    case "Bucket":
    case "Pipe":
      return (
        `<rect x="${round(x)}" y="${round(y + 3)}" width="${size}" height="${size - 6}" fill="${fill}"${stroke}/>` +
        `<ellipse cx="${round(x + half)}" cy="${round(y + 3)}" rx="${half}" ry="3" fill="${fill}"${stroke}/>`
      );
    case "Circle":
    case "Ellipse":
      return `<circle cx="${round(x + half)}" cy="${round(y + half)}" r="${half}" fill="${fill}"${stroke}/>`;
    case "Hexagon": {
      const points = [
        [x + 3, y], [x + size - 3, y], [x + size, y + half],
        [x + size - 3, y + size], [x + 3, y + size], [x, y + half],
      ].map(([px, py]) => `${round(px)},${round(py)}`).join(" ");
      return `<polygon points="${points}" fill="${fill}"${stroke}/>`;
    }
    case "Box":
      return `<rect x="${round(x)}" y="${round(y)}" width="${size}" height="${size}" fill="${fill}"${stroke}/>`;
    default:
      if (outlineOf(entry.shape)) return toMarkup(shapeSwatchPrims(entry, x, y, size));
      return (
        `<rect x="${round(x)}" y="${round(y)}" width="${size}" height="${size}" ` +
        `rx="3" fill="${fill}"${stroke}/>`
      );
  }
}

/** Where everything in the legend goes, as the Studio's CSS puts it. */
export interface LegendLayout {
  width: number;
  height: number;
  labels: string[][];
  columns: number[];
  rows: number[];
  noteLines: string[][];
  markerWidth: number;
}

/** A row's swatches: more than one when rules share its words (PP-406). */
const swatchesOf = (entry: LegendEntry): LegendEntry[] => [entry, ...(entry.also ?? [])];
/** `.legend__swatches`'s gap between them. */
const SWATCHES_GAP = 4;

const swatchSize = (entry: LegendEntry) =>
  entry.kind === "relationship" ? LEGEND_LINE_SWATCH : { width: LEGEND_SWATCH, height: LEGEND_SWATCH };

function swatchesSize(entry: LegendEntry): { width: number; height: number } {
  const sizes = swatchesOf(entry).map(swatchSize);
  return {
    width: sizes.reduce((sum, { width }) => sum + width, SWATCHES_GAP * (sizes.length - 1)),
    height: Math.max(...sizes.map(({ height }) => height)),
  };
}

/**
 * The legend's size and grid, worked out as the browser lays out
 * `.legend` (PP-264): `e2e/render-fidelity.spec.ts` holds it to the
 * canvas. Columns fill down six rows at a time, so a themed deployment
 * view with a dozen styles grows sideways rather than doubling the
 * image's height.
 */
export function legendLayout(entries: LegendEntry[], notes: MergedNote[]): LegendLayout {
  const labels = entries.map((entry) =>
    wrap(entry.label, LEGEND_LABEL_MAX_WIDTH, LEGEND_LABEL_SIZE, Number.POSITIVE_INFINITY),
  );
  // A label that wraps is as wide as it may be; one that fits, its own.
  const labelWidth = (lines: string[]) =>
    lines.length > 1
      ? LEGEND_LABEL_MAX_WIDTH
      : Math.min(LEGEND_LABEL_MAX_WIDTH, measureText(lines[0] ?? "", LEGEND_LABEL_SIZE));
  const columns: number[] = [];
  const rows: number[] = [];
  entries.forEach((entry, index) => {
    const column = Math.floor(index / LEGEND_MAX_ROWS);
    const row = index % LEGEND_MAX_ROWS;
    const cell = swatchesSize(entry);
    columns[column] = Math.max(
      columns[column] ?? 0,
      cell.width + LEGEND_SWATCH_GAP + labelWidth(labels[index]),
    );
    rows[row] = Math.max(rows[row] ?? 0, cell.height, labels[index].length * LEGEND_LEADING);
  });
  const sum = (values: number[], gap: number) =>
    values.length ? values.reduce((a, b) => a + b, 0) + gap * (values.length - 1) : 0;
  const gridWidth = sum(columns, LEGEND_COLUMN_GAP);
  // `grid-template-rows: repeat(6, auto)` makes six rows however few are
  // used, and an empty one still has its gap.
  while (entries.length && rows.length < LEGEND_MAX_ROWS) rows.push(0);
  const gridHeight = sum(rows, LEGEND_ROW_GAP);

  const markerWidth = Math.max(
    0,
    ...notes.map((note) => markerWidthOf(note, LEGEND_LABEL_SIZE)),
  );
  const noteLines = notes.map((note) =>
    note.relationships.flatMap((relationship) =>
      wrap(noteLine(relationship), NOTE_LINE_WIDTH, LEGEND_LABEL_SIZE, Number.POSITIVE_INFINITY),
    ),
  );
  const notesWidth = notes.length
    ? markerWidth +
      NOTE_MARKER_GAP +
      Math.max(...noteLines.flat().map((line) => measureText(line, LEGEND_LABEL_SIZE)))
    : 0;
  const notesHeight = notes.length
    ? sum(
        noteLines.map((lines) => lines.length * LEGEND_LEADING),
        NOTE_GAP,
      ) + (entries.length ? 2 * NOTE_RULE_GAP + 1 : 0)
    : 0;

  return {
    width: Math.max(gridWidth, notesWidth) + 2 * (LEGEND_PAD_X + LEGEND_BORDER),
    height: gridHeight + notesHeight + 2 * (LEGEND_PAD_Y + LEGEND_BORDER),
    labels,
    columns,
    rows,
    noteLines,
    markerWidth,
  };
}

function paintLegend(
  entries: LegendEntry[],
  notes: MergedNote[],
  x: number,
  y: number,
): { markup: string; width: number; height: number } {
  const layout = legendLayout(entries, notes);
  const { width, height, labels, columns, rows, noteLines, markerWidth } = layout;
  const left = x + LEGEND_BORDER + LEGEND_PAD_X;
  const top = y + LEGEND_BORDER + LEGEND_PAD_Y;
  // The border is inside the box, as CSS draws it.
  const parts = [
    `<rect x="${round(x + 0.5)}" y="${round(y + 0.5)}" width="${round(width - 1)}" ` +
      `height="${round(height - 1)}" rx="6" fill="#ffffff" stroke="${EDGE_LABEL_BORDER}"/>`,
  ];
  const offset = (values: number[], index: number, gap: number) =>
    values.slice(0, index).reduce((a, b) => a + b + gap, 0);
  // A label's baseline in a line box `LEGEND_LEADING` tall, as CSS
  // centres the glyphs in it.
  const baseline = LEGEND_LEADING / 2 + LINE_BOX_BASELINE * LEGEND_LABEL_SIZE;
  entries.forEach((entry, index) => {
    const column = Math.floor(index / LEGEND_MAX_ROWS);
    const row = index % LEGEND_MAX_ROWS;
    const cellX = left + offset(columns, column, LEGEND_COLUMN_GAP);
    const cellY = top + offset(rows, row, LEGEND_ROW_GAP);
    // `.legend__row` centres the swatch and the label in the row.
    const swatch = swatchesSize(entry);
    let swatchX = cellX;
    for (const shown of swatchesOf(entry)) {
      const { width: wide, height: tall } = swatchSize(shown);
      parts.push(legendSwatch(shown, swatchX, cellY + (rows[row] - tall) / 2));
      swatchX += wide + SWATCHES_GAP;
    }
    const textTop = cellY + (rows[row] - labels[index].length * LEGEND_LEADING) / 2;
    labels[index].forEach((line, lineIndex) => {
      parts.push(
        textLine(
          line,
          cellX + swatch.width + LEGEND_SWATCH_GAP,
          textTop + lineIndex * LEGEND_LEADING + baseline,
          LEGEND_LABEL_SIZE,
          LEGEND_LABEL_COLOUR,
          1,
          400,
          "start",
        ),
      );
    });
  });

  let noteY = top + (rows.length ? offset(rows, rows.length, LEGEND_ROW_GAP) - LEGEND_ROW_GAP : 0);
  if (notes.length && entries.length) {
    noteY += NOTE_RULE_GAP;
    parts.push(
      `<line x1="${round(left)}" y1="${round(noteY + 0.5)}" ` +
        `x2="${round(x + width - LEGEND_BORDER - LEGEND_PAD_X)}" y2="${round(noteY + 0.5)}" ` +
        `stroke="${EDGE_LABEL_BORDER}"/>`,
    );
    noteY += 1 + NOTE_RULE_GAP;
  }
  notes.forEach((note, index) => {
    const textX = left + markerWidth + NOTE_MARKER_GAP;
    parts.push(
      note.reference
        ? toMarkup(keyDisc(note, left, noteY))
        : textLine(
            noteMarker(note.marker),
            left,
            noteY + baseline,
            LEGEND_LABEL_SIZE,
            LEGEND_LABEL_COLOUR,
            1,
            600,
            "start",
          ),
    );
    noteLines[index].forEach((line, lineIndex) => {
      parts.push(
        textLine(
          line,
          textX,
          noteY + lineIndex * LEGEND_LEADING + baseline,
          LEGEND_LABEL_SIZE,
          LEGEND_LABEL_COLOUR,
          1,
          400,
          "start",
        ),
      );
    });
    noteY += noteLines[index].length * LEGEND_LEADING + NOTE_GAP;
  });
  return { markup: parts.join(""), width, height };
}

// ---------------------------------------------------------------------------
// Entry point
// ---------------------------------------------------------------------------

/** Build the React Flow nodes/edges the layout expects, as the SPA does. */
function toFlow(payload: GraphPayload): { nodes: Node[]; edges: Edge[] } {
  const nodes: Node[] = payload.nodes.map((n) => ({
    id: n.id,
    type: n.data.kind === "boundary" ? "boundary" : "element",
    position: n.position ?? { x: 0, y: 0 },
    data: n.data,
    ...(n.parentId ? { parentNode: n.parentId } : {}),
    ...(n.size ? { style: { width: n.size.width, height: n.size.height } } : {}),
  }));
  const edges: Edge[] = payload.edges.map((e) => ({
    id: e.id,
    source: e.source,
    target: e.target,
    // The ELK engine reserves room for labels between ranks.
    data: {
      label: e.label,
      marks: e.marks,
      notation: e.notation,
      styleFontSize: e.styleFontSize,
      styleWidth: e.styleWidth,
    },
  }));
  return { nodes, edges };
}

/**
 * Render a view's graph payload as a standalone SVG document.
 *
 * Positions come from the stored layout when the payload carries one and
 * from a fresh auto-layout otherwise — the same rule the SPA applies, via
 * the same code.
 */
export async function renderSvg(
  payload: GraphPayload,
  options: RenderOptions = {},
): Promise<string> {
  const drawn = await drawView(payload, options);
  if (!drawn) return `<svg xmlns="http://www.w3.org/2000/svg" width="0" height="0"/>`;
  return svgDocument(drawn.width, drawn.height, options.title ?? "", [drawn.payload], drawn.markup, options);
}

/** One view of a set, with its own heading. */
export interface Panel {
  title: string;
  payload: GraphPayload;
}

const PANEL_RULE = "#dfe3ea";

/**
 * Several views side by side in one document, a heading over each
 * (PP-385): the same drawing as `renderSvg`, so a panel is the view as it
 * is drawn alone. Definitions are shared, each written once.
 */
export async function renderPanels(
  panels: readonly Panel[],
  options: RenderOptions = {},
): Promise<string> {
  const drawn: DrawnView[] = [];
  for (const { title, payload } of panels) {
    const view = await drawView(payload, { ...options, title });
    if (view) drawn.push(view);
  }
  let width = 0;
  const height = Math.max(0, ...drawn.map((view) => view.height));
  const parts = drawn.map((view, index) => {
    const x = width;
    width += view.width;
    return (
      (index
        ? `<line x1="${x + 0.5}" y1="0" x2="${x + 0.5}" y2="${height}" stroke="${PANEL_RULE}"/>`
        : "") + `<g class="c4-panel" transform="translate(${x},0)">${view.markup}</g>`
    );
  });
  const title = options.title ?? panels.map((panel) => panel.title).join(" | ");
  return svgDocument(width, height, title, drawn.map((view) => view.payload), parts.join(""), options);
}

/** A view painted from 0,0, and what its definitions are made from. */
interface DrawnView {
  width: number;
  height: number;
  payload: GraphPayload;
  markup: string;
}

function svgDocument(
  width: number,
  height: number,
  title: string,
  payloads: GraphPayload[],
  markup: string,
  options: RenderOptions,
): string {
  const background =
    options.background === null
      ? ""
      : `<rect width="100%" height="100%" fill="${options.background ?? "#ffffff"}"/>`;
  const nodes = payloads.flatMap((payload) => payload.nodes);
  const edges = payloads.flatMap((payload) => payload.edges);
  const legend = payloads.flatMap((payload) => (payload.legend ?? []).flatMap(swatchesOf));
  return (
    `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" ` +
    `viewBox="0 0 ${width} ${height}" font-family="${FONT}">` +
    (title ? `<title>${escapeXml(title)}</title>` : "") +
    `<defs>${arrowMarkerDefs(edges)}${tintFilterDefs(nodes)}${hatchDefs({ nodes, edges, legend })}</defs>` +
    background +
    markup +
    `</svg>\n`
  );
}

/** Lay out and paint one view, or null when it draws nothing. */
async function drawView(
  payload: GraphPayload,
  options: RenderOptions,
): Promise<DrawnView | null> {
  const padding = options.padding ?? 24;
  if (options.perspective) {
    payload = applyPerspective(payload, options.perspective);
  } else {
    payload = applyHighlight(payload);
  }
  const { nodes, edges } = toFlow(payload);

  let positioned: Node[];
  if (needsAutoLayout(payload.nodes)) {
    const laid = await layoutGraphWithRoutes(nodes, edges, payload.rankDirection ?? "TB", {
      rankSeparation: payload.rankSeparation,
      nodeSeparation: payload.nodeSeparation,
      engine: asLayoutEngine(payload.layoutEngine),
      loadElk: options.loadElk,
    });
    positioned = laid.nodes;
    // ELK's lines and label places, as the Studio draws them (PP-278).
    const routed = payload.edges.map((e) => withLayoutRoute(e, laid.routes.get(e.id)));
    payload = { ...payload, edges: routed };
  } else {
    positioned = await normalizeStoredPositions(nodes, edges);
  }

  const placed = place(positioned);
  const boxes = [...placed.values()];
  if (boxes.length === 0) return null;

  const title = options.title ?? "";
  const drawTitle = title !== "" && options.showTitle !== false;
  const entries = payload.legend ?? [];
  const notes = payload.notes ?? [];
  const drawLegend =
    (entries.length > 0 || notes.length > 0) && options.showLegend !== false;

  // Chrome the user dragged in the Studio is in diagram coordinates and
  // may sit anywhere — including over the diagram, which is a choice
  // someone made. An undragged title keeps this renderer's band above
  // the diagram; an undragged legend goes where the Studio puts it,
  // `chromePlacement`'s point below the layout (PP-264).
  const draggedTitle = drawTitle ? payload.chrome?.title : undefined;
  const placement = chromePlacement(positioned).legend;
  const legendAt: [number, number] | undefined = drawLegend
    ? (payload.chrome?.legend ?? [placement.x, placement.y])
    : undefined;
  const legendSize = drawLegend ? legendLayout(entries, notes) : null;
  // The logo rides with the title: before it in the band, or wherever the
  // title was dragged. Only a `data:` URI is drawn, as for node icons.
  const logo =
    drawTitle && payload.workspaceIcon?.src.startsWith("data:")
      ? payload.workspaceIcon
      : undefined;
  const logoSpace = logo ? logoWidth(logo) + LOGO_GAP : 0;
  const titleRow = logo ? Math.max(TITLE_SIZE, LOGO_HEIGHT) : TITLE_SIZE;
  const titleWidth = logoSpace + measureText(title, TITLE_SIZE, true);

  let minX = Math.min(...boxes.map((b) => b.x));
  let minY = Math.min(...boxes.map((b) => b.y));
  let maxX = Math.max(...boxes.map((b) => b.x + b.width));
  let maxY = Math.max(...boxes.map((b) => b.y + b.height));
  const include = (x: number, y: number, w: number, h: number) => {
    minX = Math.min(minX, x);
    minY = Math.min(minY, y);
    maxX = Math.max(maxX, x + w);
    maxY = Math.max(maxY, y + h);
  };
  if (draggedTitle) {
    include(draggedTitle[0], draggedTitle[1], titleWidth, titleRow);
  }
  if (legendAt && legendSize) {
    include(legendAt[0], legendAt[1], legendSize.width, legendSize.height);
  }
  // Lines and their labels: painted before the bounds are known, which
  // they need nothing from, so the bounds can hold them.
  const lineStyle = asLineStyle(payload.lineStyle);
  const offsets = curveOffsets(payload.edges);
  const painted = payload.edges.map((edge) =>
    paintEdge(edge, placed, lineStyle, offsets.get(edge.id)),
  );
  for (const area of painted.flatMap((edge) => edge.extent)) {
    include(area.x, area.y, area.width, area.height);
  }
  const diagramWidth = maxX - minX;
  const diagramHeight = maxY - minY;

  const titleHeight = drawTitle && !draggedTitle ? titleRow + TITLE_GAP : 0;

  // Whole pixels, rounded up: boxes are drawn to the fraction the CSS
  // gives them (PP-257), and a fractional document size is one some
  // viewers and converters refuse.
  const width = Math.ceil(diagramWidth + 2 * padding);
  const height = Math.ceil(titleHeight + diagramHeight + 2 * padding);
  const shift = `translate(${round(padding - minX)},${round(padding + titleHeight - minY)})`;

  // The canvas's stacking order: boundaries behind their children, then
  // lines, the leaf nodes, and the lines' labels above everything, as
  // React Flow's label layer puts them (PP-263).
  const boundaries = boxes.filter((b) => b.isBoundary);
  const leaves = boxes.filter((b) => !b.isBoundary);
  const crossed = boundaries.filter((b) => painted.some((edge) => crossesTitle(edge.path, b.data, b)));
  const body = [
    ...boundaries.map((b) => paintBoundary(b, crossed.includes(b))),
    ...painted.map((edge) => edge.line),
    ...crossed.map((b) => paintRaisedTitle(b, placed)),
    ...leaves.map(paintNode),
    ...painted.map((edge) => edge.label),
    // Chrome in the diagram's own coordinates rides inside its transform,
    // which is what makes a dragged position mean the same thing here as
    // on the canvas it was dragged on.
    draggedTitle ? paintTitle(title, logo, draggedTitle[0], draggedTitle[1]) : "",
    legendAt ? paintLegend(entries, notes, legendAt[0], legendAt[1]).markup : "",
  ].join("");

  // Only the band; a dragged title is painted with the body, in the
  // diagram's own coordinates.
  const heading =
    drawTitle && !draggedTitle ? paintTitle(title, logo, padding, padding) : "";

  return {
    width,
    height,
    payload,
    markup: heading + `<g transform="${shift}">${body}</g>`,
  };
}
