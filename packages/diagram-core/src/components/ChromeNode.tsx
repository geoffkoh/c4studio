import { memo } from "react";
import type { NodeProps } from "reactflow";

import type { ElementNotation, RelationshipNotation } from "../notation";
import {
  EDGE_COLOUR,
  EDGE_WIDTH,
  asEdgeLineStyle,
} from "../edgeDefaults";
import { swatchDash } from "../drawing";
import { asArrowhead, legendHeadPrims } from "../arrowheads";
import { boundarySwatchPrims } from "../boundary";
import { LOGO_GAP, LOGO_HEIGHT, logoWidth, type WorkspaceLogo } from "../logo";
import { cueSwatchPrims, isCue } from "../legendCue";
import { keyDisc, markerWidthOf, noteLine, noteMarker, type MergedNote } from "../notes";
import { HATCH_CSS, isHatched } from "../hatch";
import { outlineOf } from "../outlines";
import { shapeSwatchPrims } from "../shapes";
import { Drawing } from "./Drawing";

/**
 * The diagram's own title and legend, rendered *inside* the React Flow
 * viewport rather than as Panels.
 *
 * That placement is the whole point. `exportDiagram` rasterises
 * `.react-flow__viewport` and crops to the node bounds, so anything drawn
 * as a Panel — the breadcrumb, the mouse-mode switch — is deliberately
 * excluded from PNG/SVG export. A legend exists for people who did not
 * build the diagram, which is mostly people looking at an export, so it
 * has to be a node.
 *
 * These nodes carry no model element. `GraphPane` keeps them out of
 * auto-layout and out of saved layouts; see CHROME_PREFIX.
 */

/** Marks a node as chrome rather than a model element. */
export const CHROME_PREFIX = "__chrome__";

export const isChromeNode = (id: string): boolean => id.startsWith(CHROME_PREFIX);

export interface LegendEntryData {
  /** What the row explains; relationship rows draw a line, not a box. */
  kind?: "element" | "relationship";
  label: string;
  colour?: string;
  /** Element rows only. */
  shape?: string;
  /** A styled boundary's outline (PP-364). */
  stroke?: string;
  strokeWidth?: number;
  border?: string;
  notation?: ElementNotation & RelationshipNotation;
  /** The row explains one style rule, which sets only these (PP-383). */
  cue?: boolean;
  textColour?: string;
  opacity?: number;
  /** Relationship rows only; absent fields fall back to the line defaults. */
  lineStyle?: string;
  thickness?: number;
  /** More swatches, for other rules with this label (PP-406). */
  also?: LegendEntryData[];
}

export interface ChromeNodeData {
  kind: "title" | "legend";
  title?: string;
  /** The workspace logo, drawn before the title (PP-237). */
  logo?: WorkspaceLogo;
  /** Where the logo can be changed (the Studio): a click on it opens the
      picker instead of starting a drag (PP-238). */
  onLogo?: () => void;
  entries?: LegendEntryData[];
  /** The key to merged lines, under the swatches (PP-229). */
  notes?: MergedNote[];
}

/** Widest line a 14px swatch can show and still read as a line. */
const LEGEND_LINE_MAX_WIDTH = 3;

/**
 * A miniature relationship: the line as styled, with an arrowhead.
 *
 * Only what a style set arrives on the entry, so the defaults come from
 * `edgeDefaults` — the same values the edges themselves are drawn with,
 * which is what makes the row explain the diagram rather than approximate
 * it.
 */
function LineSwatch({ entry }: { entry: LegendEntryData }) {
  const colour = entry.colour || EDGE_COLOUR;
  const width = Math.min(entry.thickness ?? EDGE_WIDTH, LEGEND_LINE_MAX_WIDTH);
  const kind = asArrowhead(entry.notation?.arrowhead);
  return (
    <svg
      className="legend__swatch legend__swatch--line"
      viewBox="0 0 18 12"
      width="18"
      height="12"
      aria-hidden="true"
      opacity={entry.opacity === undefined ? undefined : entry.opacity / 100}
    >
      <path
        d={kind === undefined ? "M0 6 H11" : kind === "none" ? "M0 6 H18" : "M0 6 H14"}
        fill="none"
        stroke={colour}
        strokeWidth={width}
        {...swatchDash(asEdgeLineStyle(entry.lineStyle), width)}
      />
      {kind ? (
        <Drawing prims={legendHeadPrims(kind, colour, 0, 0)} />
      ) : (
        <path d="M10 2.5 L17 6 L10 9.5 Z" fill={colour} />
      )}
    </svg>
  );
}

/** Dark enough for a pattern to be seen round a small box. */
const PATTERN_INK = "#44546f";

/** A miniature of the node shape, so the swatch reads as what it explains. */
function Swatch({ entry }: { entry: LegendEntryData }) {
  const { colour, shape } = entry;
  if (entry.kind === "relationship") {
    return <LineSwatch entry={entry} />;
  }
  if (isCue(entry)) {
    return (
      <svg className="legend__swatch legend__swatch--drawn" width="14" height="14" aria-hidden="true">
        <Drawing prims={cueSwatchPrims(entry, 0, 0, 14)} />
      </svg>
    );
  }
  if (shape === "Boundary") {
    if (!entry.stroke) return <span className="legend__swatch legend__swatch--boundary" />;
    return (
      <svg className="legend__swatch legend__swatch--drawn" width="14" height="14" aria-hidden="true">
        <Drawing prims={boundarySwatchPrims(entry, 0, 0, 14)} />
      </svg>
    );
  }
  // A pattern is drawn, as `c4 render` draws it.
  const patterned = entry.border === "Dashed" || entry.border === "Dotted";
  if (patterned && !outlineOf(shape)) {
    return (
      <svg className="legend__swatch legend__swatch--drawn" width="14" height="14" aria-hidden="true">
        <Drawing prims={cueSwatchPrims({ ...entry, stroke: PATTERN_INK, strokeWidth: 1.25 }, 0, 0, 14)} />
      </svg>
    );
  }
  if (outlineOf(shape)) {
    return (
      <svg className="legend__swatch legend__swatch--drawn" width="14" height="14" aria-hidden="true">
        <Drawing prims={shapeSwatchPrims(entry, 0, 0, 14)} />
      </svg>
    );
  }
  const modifier =
    shape === "Person" || shape === "Robot"
      ? " legend__swatch--person"
      : shape === "Cylinder" || shape === "Bucket" || shape === "Pipe"
        ? " legend__swatch--cylinder"
        : shape === "Circle" || shape === "Ellipse"
          ? " legend__swatch--circle"
          : shape === "Hexagon"
            ? " legend__swatch--hexagon"
            : shape === "Box"
              ? " legend__swatch--box"
              : "";
  return (
    <span
      className={`legend__swatch${modifier}`}
      style={{
        backgroundColor: colour,
        backgroundImage: isHatched(entry) ? HATCH_CSS : undefined,
      }}
    />
  );
}

// Chrome is draggable in the app (out of the way of a hand-arranged
// diagram) and inert on embedded/export surfaces; the hint is harmless
// where dragging is off.
const MOVE_HINT = "Drag to move; double-click to reset";

/** `.legend__notes`'s font size. */
const NOTE_SIZE = 11;

function ChromeNodeComponent({ data }: NodeProps<ChromeNodeData>) {
  if (data.kind === "title") {
    return (
      <div className="diagram-title" title={MOVE_HINT}>
        {data.logo ? (
          <img
            className={"diagram-title__logo" + (data.onLogo ? " diagram-title__logo--pick nodrag" : "")}
            src={data.logo.src}
            alt=""
            title={data.onLogo ? "Change the workspace logo" : undefined}
            onClick={
              data.onLogo
                ? (event) => {
                    event.stopPropagation();
                    data.onLogo?.();
                  }
                : undefined
            }
            style={{ width: logoWidth(data.logo), height: LOGO_HEIGHT, marginRight: LOGO_GAP }}
          />
        ) : null}
        {data.title}
      </div>
    );
  }
  const entries = data.entries ?? [];
  const notes = data.notes ?? [];
  // One column, as wide as the widest, once discs and `[n]` are mixed.
  const markers = notes.some((note) => note.reference)
    ? Math.max(...notes.map((note) => markerWidthOf(note, NOTE_SIZE)))
    : undefined;
  return (
    <div className="legend" title={MOVE_HINT}>
      {entries.length > 0 ? (
        <div className="legend__rows">
          {entries.map((entry, index) => (
            // Rows can share a label and colour and differ only by shape,
            // border or kind, so the position is part of the identity.
            <div className="legend__row" key={`${entry.label}-${index}`}>
              {entry.also ? (
                <span className="legend__swatches">
                  {[entry, ...entry.also].map((shown, at) => (
                    <Swatch entry={shown} key={at} />
                  ))}
                </span>
              ) : (
                <Swatch entry={entry} />
              )}
              <span className="legend__label">{entry.label}</span>
            </div>
          ))}
        </div>
      ) : null}
      {notes.length > 0 ? (
        <div className="legend__notes">
          {notes.map((note) => (
            <div className="legend__note" key={note.marker}>
              <span className="legend__marker" style={{ width: markers }}>
                {note.reference ? (
                  <svg
                    className="legend__ref"
                    width={markerWidthOf(note, 0)}
                    height={markerWidthOf(note, 0)}
                  >
                    <Drawing prims={keyDisc(note, 0, 0)} />
                  </svg>
                ) : (
                  noteMarker(note.marker)
                )}
              </span>
              <div>
                {note.relationships.map((relationship, index) => (
                  <div className="legend__note-line" key={index}>
                    {noteLine(relationship)}
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      ) : null}
    </div>
  );
}

export const ChromeNode = memo(ChromeNodeComponent);
