/** The `c4studio.*` drawing settings: `graph/notation.py`. */
import type { Props } from "./model";
import { SHAPES } from "./styles";

type Data = Record<string, any>;
interface Setting { key: string; field: string; read: (value: string) => any; replaces?: string }

const NUMBER = /^(?:\d+(?:\.\d+)?|\.\d+)$/;
export const HEX = /^#(?:[0-9A-Fa-f]{3}|[0-9A-Fa-f]{6})$/;
const width = (v: string) => (NUMBER.test(v) && Number(v) > 0 && Number(v) <= 20 ? Number(v) : null);
const fraction = (v: string) => (NUMBER.test(v) && Number(v) <= 1 ? Number(v) : null);
const oneOf = (...allowed: string[]) => (v: string) => (allowed.includes(v.toLowerCase()) ? v.toLowerCase() : null);
const colour = (v: string) => (HEX.test(v) ? v.toLowerCase() : null);
const toggle = (v: string) => ({ true: true, false: false })[v.toLowerCase()] ?? null;
const texts = (v: string) => {
  const found = [...new Set(v.split(",").map((t) => t.trim()).filter(Boolean))];
  return found.length ? found : null;
};
const ALL_SHAPES = new Map([...SHAPES, ...["Pill", "Chevron", "Document", "Parallelogram", "Card", "Node"].map((n) => [n.toLowerCase(), n] as const)]);
const GLYPHS: Record<string, string> = { "?": "state", hourglass: "state", cross: "state", "+": "change", "~": "change", "-": "change" };
const glyph = (v: string): Data | null => {
  if (v.toLowerCase() === "none") return {};
  const signs = texts(v.toLowerCase()) ?? [];
  if (!signs.length || signs.some((s) => !(s in GLYPHS))) return null;
  const found = Object.fromEntries(signs.map((s) => [GLYPHS[s], s]));
  return Object.keys(found).length === signs.length ? found : null;
};
const simplest = (values: Data) => (Object.keys(values).length === 1 && "" in values ? values[""] : values);
const byPrefix = (read: (v: string) => string | null) => (v: string) => {
  const found: Data = {};
  for (const part of v.split(",")) {
    const at = part.lastIndexOf(":");
    const prefix = at < 0 ? "" : part.slice(0, at).trim();
    const one = read(part.slice(at + 1).trim());
    if (one === null || (at >= 0 && !prefix)) return null;
    found[prefix] = one;
  }
  return simplest(found);
};
const type = (v: string) => v.replace(/^\[/, "").replace(/\]$/, "").trim() || null;

const BADGE_LOOK: Setting[] = [
  { key: "c4studio.badges.color", field: "badgesColor", read: byPrefix(colour) },
  { key: "c4studio.badges.style", field: "badgesStyle", read: byPrefix(oneOf("solid", "outline", "dashed")) },
];
const GLYPH: Setting = { key: "c4studio.glyph", field: "glyph", read: glyph };
const TYPE: Setting = { key: "c4studio.type", field: "type", read: type };
const BADGES: Setting = { key: "c4studio.badges", field: "badges", read: texts };

export const ELEMENT_STYLE: Setting[] = [
  { key: "c4studio.shape", field: "shape", read: (v) => ALL_SHAPES.get(v.toLowerCase()) ?? null, replaces: "shape" },
  { key: "c4studio.strokeWidth", field: "strokeWidth", read: width, replaces: "strokeWidth" },
  { key: "c4studio.fill.opacity", field: "fillOpacity", read: fraction },
  { key: "c4studio.fill.pattern", field: "fillPattern", read: oneOf("hatch", "none") },
  { key: "c4studio.label.position", field: "labelPosition", read: oneOf("below", "inside") },
  { key: "c4studio.color.secondary", field: "secondaryColor", read: colour },
  { key: "c4studio.boundary.label", field: "boundaryLabel", read: oneOf("top-left", "bottom-left") },
  ...BADGE_LOOK, GLYPH, TYPE,
  { key: "c4studio.boundary.type", field: "boundaryType", read: toggle },
  { key: "c4studio.boundary.style", field: "boundaryStyle", read: oneOf("zone", "outline") },
  { key: "c4studio.boundary.tab", field: "tabColor", read: colour },
];
export const RELATIONSHIP_STYLE: Setting[] = [
  { key: "c4studio.thickness", field: "thickness", read: width, replaces: "thickness" },
  { key: "c4studio.arrowhead", field: "arrowhead", read: oneOf("filled", "open", "hollow", "none") },
  { key: "c4studio.label.color", field: "labelColor", read: (v) => (v.toLowerCase() === "line" ? "line" : colour(v)) },
  ...BADGE_LOOK, GLYPH,
];
export const LABEL_ID = "c4studio.label.id";
export const ELEMENT_MARKS: Setting[] = [
  BADGES, GLYPH, TYPE,
  { key: LABEL_ID, field: "labelId", read: (v) => (v.toLowerCase() === "false" ? "" : v || null) },
  { key: "c4studio.proposed", field: "proposed", read: toggle },
  { key: "c4studio.tags.show", field: "tags", read: texts },
];
export const RELATIONSHIP_MARKS: Setting[] = [
  BADGES, GLYPH,
  { key: "c4studio.ref", field: "ref", read: (v) => (/^[0-9]+$/.test(v) && Number(v) > 0 && Number(v) <= 99 ? Number(v) : null) },
  { key: "c4studio.initiator", field: "initiator", read: oneOf("source", "target") },
];
export const PROTECTED: Setting[] = [{ key: "c4studio.tags.protected", field: "protectedTags", read: texts }];
export const VIEW_SETTINGS: Setting[] = [
  { key: "c4studio.legend.mode", field: "legendMode", read: oneOf("styles", "cues") },
  { key: "c4studio.glyphs.hide", field: "hiddenGlyphs", read: (v) => {
    if (v.toLowerCase() === "none") return [];
    const signs = texts(v.toLowerCase());
    return signs && signs.every((s) => s in GLYPHS) ? signs : null;
  } },
  { key: "c4studio.highlight", field: "highlight", read: (v) => (v.toLowerCase() === "none" ? [] : texts(v)) },
];

export function readSettings(settings: Setting[], properties: Props): Data {
  const found: Data = {};
  for (const s of settings) {
    const written = properties[s.key];
    const value = written === undefined ? null : s.read(String(written).trim());
    if (value !== null) found[s.field] = value;
  }
  return found;
}
export const badgeStyles = (properties: Props) => readSettings(BADGE_LOOK, properties);

export function badgeLook(under: Data, over: Data): Data {
  const found = { ...over };
  const each = (v: any) => (typeof v === "object" ? v : { "": v });
  for (const { field } of BADGE_LOOK)
    if (field in under) found[field] = field in over ? simplest({ ...each(under[field]), ...each(over[field]) }) : under[field];
  return found;
}
export const overSign = (under: Data | undefined, own: Data): Data =>
  Object.keys(own).length ? { ...(under ?? {}), ...own } : {};

export function applyStyle(data: Data, settings: Setting[], properties: Props, standard: Data): void {
  const drawn: Data = { ...(data.notation ?? {}) };
  for (const s of settings) if (s.replaces && standard[s.replaces] != null) delete drawn[s.field];
  const values = badgeLook(drawn, readSettings(settings, properties));
  if ("glyph" in values) values.glyph = overSign(drawn.glyph, values.glyph);
  Object.assign(drawn, values);
  for (const s of settings) if (s.replaces && s.field in values) data[s.replaces] = values[s.field];
  if (Object.keys(drawn).length) data.notation = drawn;
  else delete data.notation;
}

export function tagsShown(asked: string[], carried: string[], guarded: string[]): string[] {
  const first = guarded.filter((t) => carried.includes(t) || asked.includes(t));
  const rest = asked.filter((t) => !guarded.includes(t));
  return [...first, ...(rest.length <= 2 ? rest : [])];
}
