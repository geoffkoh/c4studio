/**
 * Building the viewer's own markup. Text from the model only ever goes in
 * as `textContent`, never as HTML, so nothing a model says can become
 * markup or script.
 */

type Child = Node | string | null | undefined | false;

export interface Attributes {
  [name: string]: string | number | boolean | undefined | null;
}

/** An HTML element with attributes and children. */
export function h<K extends keyof HTMLElementTagNameMap>(
  tag: K,
  attributes: Attributes = {},
  ...children: (Child | Child[])[]
): HTMLElementTagNameMap[K] {
  const element = document.createElement(tag);
  for (const [name, value] of Object.entries(attributes)) {
    if (value === undefined || value === null || value === false) continue;
    element.setAttribute(name, value === true ? "" : String(value));
  }
  append(element, children);
  return element;
}

export function append(parent: Node, children: (Child | Child[])[]): void {
  for (const child of children.flat()) {
    if (child === null || child === undefined || child === false) continue;
    parent.appendChild(typeof child === "string" ? document.createTextNode(child) : child);
  }
}

export const SVG_NS = "http://www.w3.org/2000/svg";

/** An SVG element with attributes. */
export function s<K extends keyof SVGElementTagNameMap>(
  tag: K,
  attributes: Attributes = {},
): SVGElementTagNameMap[K] {
  const element = document.createElementNS(SVG_NS, tag);
  for (const [name, value] of Object.entries(attributes)) {
    if (value === undefined || value === null || value === false) continue;
    element.setAttribute(name, String(value));
  }
  return element;
}

/** A small line icon, drawn from path data on a 24-unit grid. */
export function icon(paths: string[]): SVGSVGElement {
  const svg = s("svg", {
    viewBox: "0 0 24 24",
    width: 18,
    height: 18,
    fill: "none",
    stroke: "currentColor",
    "stroke-width": 2,
    "stroke-linecap": "round",
    "stroke-linejoin": "round",
    "aria-hidden": "true",
    focusable: "false",
  });
  for (const d of paths) svg.appendChild(s("path", { d }));
  return svg;
}

/** The viewer's icons (drawn for it; MIT like the rest of c4studio). */
export const ICONS = {
  plus: ["M12 5v14", "M5 12h14"],
  minus: ["M5 12h14"],
  fit: ["M4 9V5h4", "M20 9V5h-4", "M4 15v4h4", "M20 15v4h-4"],
  expand: ["M9 4H4v5", "M15 4h5v5", "M9 20H4v-5", "M15 20h5v-5"],
  collapse: ["M4 9h5V4", "M20 9h-5V4", "M4 15h5v5", "M20 15h-5v5"],
  layers: ["M12 4 3 9l9 5 9-5-9-5Z", "M3 14l9 5 9-5"],
  flow: ["M4 7h11", "M12 4l3 3-3 3", "M20 17H9", "M12 14l-3 3 3 3"],
  close: ["M6 6l12 12", "M18 6 6 18"],
  play: ["M8 5v14l11-7Z"],
  pause: ["M8 5v14", "M16 5v14"],
  first: ["M6 5v14", "M18 6l-8 6 8 6Z"],
  previous: ["M15 6l-6 6 6 6"],
  next: ["M9 6l6 6-6 6"],
  search: ["M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14Z", "M20 20l-4-4"],
  open: ["M14 4h6v6", "M20 4l-9 9", "M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"],
} as const;

/** A toolbar button: an icon, a label for screen readers and a tooltip. */
export function button(
  label: string,
  paths: readonly string[],
  onClick: (event: MouseEvent) => void,
  className = "c4v-button",
): HTMLButtonElement {
  const element = h("button", { type: "button", class: className, title: label, "aria-label": label });
  element.appendChild(icon([...paths]));
  element.addEventListener("click", onClick);
  return element;
}

/** Whether the reader asked for less motion. */
export function reducedMotion(): boolean {
  return window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false;
}

/** Whether this is a Mac, for naming the zoom modifier. */
export function isMac(): boolean {
  return /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent);
}
