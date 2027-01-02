/** Theme files and the words styles may use: `style_json.py`, `themes.py`, `models/enums.py`. */
import { MissingFile, Unsupported, type Files, type Style, type Styles } from "./model";

const words = (...names: string[]) => new Map(names.map((n) => [n.toLowerCase(), n]));
export const SHAPES = words("Box", "RoundedBox", "Circle", "Ellipse", "Hexagon", "Diamond", "Cylinder", "Bucket", "Pipe",
  "Person", "Robot", "Folder", "WebBrowser", "Window", "Terminal", "Shell", "MobileDevicePortrait",
  "MobileDeviceLandscape", "Component");
export const BORDERS = words("Solid", "Dashed", "Dotted");
export const LINE_STYLES = BORDERS;
export const ICON_POSITIONS = words("Top", "Bottom", "Left");
export const ROUTINGS = words("Direct", "Curved", "Orthogonal");

const member = (names: Map<string, string>, value: unknown) => [...names.values()].find((n) => n === value);

/** An icon that can be drawn from a page: a web address or a picture already in the text. */
export function usableIcon(icon: string): string {
  if (!icon || /^https?:\/\//.test(icon)) return icon;
  if (icon.startsWith("data:") && !icon.startsWith("data:image/svg")) return icon;
  throw new Unsupported(`the icon '${icon.slice(0, 40)}' is a file, which a page cannot read`);
}

function style(data: Record<string, any>, base: string): Style {
  const given = (key: string) => data[key] ?? undefined;
  return {
    tag: data.tag ?? "", background: data.background ?? "", color: data.color ?? "", stroke: data.stroke ?? "",
    strokeWidth: given("strokeWidth"), shape: member(SHAPES, data.shape), border: member(BORDERS, data.border),
    icon: usableIcon(data.icon && base ? new URL(data.icon, base).href : (data.icon ?? "")), opacity: given("opacity"), fontSize: given("fontSize"), width: given("width"), height: given("height"),
    iconPosition: member(ICON_POSITIONS, data.iconPosition),
    metadata: given("metadata"), description: given("description"), dark: data.colorScheme === "Dark",
    thickness: given("thickness"), dashed: given("dashed"), style: member(LINE_STYLES, data.style),
    routing: member(ROUTINGS, data.routing),
    properties: data.properties && typeof data.properties === "object" ? { ...data.properties } : {},
  };
}

/** Adds a theme's styles. One that cannot be had or read is left out with a warning, as in Python: the rest still draws. */
export function readTheme(name: string, files: Files, into: Styles, warn: (message: string) => void): void {
  const text = files[name];
  if (text === null) return warn(`the theme '${name}' is left out: ${/^https?:/.test(name) ? "web addresses are not fetched" : "the file was not found here"}`);
  if (text === undefined) throw new MissingFile(name, "theme");
  const base = /^https?:/.test(name) ? name : "";
  let data: any;
  try { data = JSON.parse(text); } catch { /* said below */ }
  if (!data || typeof data !== "object" || Array.isArray(data)) return warn(`the theme '${name}' is left out: it is not a JSON object`);
  const rules = (list: unknown) => (Array.isArray(list) ? list.filter((r) => r && typeof r === "object").map((r) => style(r, base)) : []);
  into.elements.push(...rules(data.elements));
  into.relationships.push(...rules(data.relationships));
}
