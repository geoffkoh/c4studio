// What a style's `c4studio.*` drawing properties set, as the server sends it
// (`graph/notation.py` holds the keys and reads their values).

/** One colour for every badge, or colours by the letters it starts with, the
    plain one under "" (PP-400). */
export type BadgeColours = string | Record<string, string>;

/** How a style draws badges. */
export interface BadgeLook {
  /** `c4studio.badges.color` (PP-367). */
  badgesColor?: BadgeColours;
  /** `c4studio.badges.style` (PP-416): "solid", "outline" or "dashed", by
      prefix as the colours are. */
  badgesStyle?: string | Record<string, string>;
}

/** What `c4studio.*` keys in an element's styles ask for
    (`graph/notation.py`); absent when no rule sets one. */
export interface ElementNotation extends BadgeLook {
  /** `c4studio.shape`; the node's own `shape` holds it too. */
  shape?: string;
  /** Set by `c4studio.strokeWidth`, which may be a fraction; `strokeWidth`
      holds the same number. */
  strokeWidth?: number;
  /** How strong the fill is, from 0 (none) to 1 (`c4studio.fill.opacity`). */
  fillOpacity?: number;
  /** `c4studio.color.secondary`: the text that is not the name. */
  secondaryColor?: string;
  /** `c4studio.label.position`: "below" puts the text under the shape,
      "inside" keeps it in (PP-401). */
  labelPosition?: string;
  /** "hatch" | "none", over the fill. */
  fillPattern?: string;
  /** In a key's row, the sign its rule gives (PP-403); on a box or a line
      the server puts it with the marks. */
  glyph?: GlyphMarks;
  /** Where a boundary's label sits; the bottom left when absent. */
  boundaryLabel?: string;
  /** False to leave `[Group]` and the like off the label (PP-408). */
  boundaryType?: boolean;
  /** "zone" for a place: a wash, a thin line and a tab with the name. */
  boundaryStyle?: string;
  /** `c4studio.boundary.tab`: a zone's tab; the line's colour when absent. */
  tabColor?: string;
}

/** `c4studio.glyph`: at most one sign of each kind (PP-368). */
export interface GlyphMarks {
  /** "?" | "hourglass" | "cross": a disc, top right. */
  state?: string;
  /** "+" | "~" | "-": a square, top left. */
  change?: string;
}

/** What an element's own `c4studio.*` properties put on its box. */
export interface ElementMarks {
  badges?: string[];
  /** `c4studio.type`: in place of `[Container: Java]` (PP-405). */
  type?: string;
  /** `c4studio.proposed`: a ring after the name. */
  proposed?: boolean;
  /** `c4studio.label.id`: the identifier to print above the name. */
  labelId?: string;
  /** `c4studio.tags.show`: one or two, under the type line. */
  tags?: string[];
  glyph?: GlyphMarks;
}

/** What a relationship's own `c4studio.*` properties put on its line. */
export interface RelationshipMarks {
  badges?: string[];
  /** `c4studio.ref`: the number on the line, listed in the key. */
  ref?: number;
  /** The same signs an element can have (PP-380). */
  glyph?: GlyphMarks;
  /** `c4studio.initiator`: the end with a dot, "source" or "target". */
  initiator?: string;
}

/** The drawing settings a relationship style can carry. */
export interface RelationshipNotation extends BadgeLook {
  thickness?: number;
  /** As an element's. */
  glyph?: GlyphMarks;
  /** `c4studio.label.color`: a colour, or "line" for the line's (PP-381). */
  labelColor?: string;
  /** "filled" | "open" | "hollow" | "none" (PP-366). */
  arrowhead?: string;
}
