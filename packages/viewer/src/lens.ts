/**
 * The capability lens: a diagram coloured by the business capabilities its
 * boxes realise (plan decision 9).
 *
 * "Colour" puts a halo behind every box in the colour of the level-1
 * capability it serves, striped when it serves several; "highlight" lights
 * the boxes that realise one capability, or one under it, and fades the
 * rest. A box realises what its element claims and what anything inside it
 * claims, so a system drawn as one box carries its containers' claims.
 * Only leaf boxes take part: a boundary's halo would cover its children.
 */

import { CAPABILITY_COLOURS, type Capability, type Claim, type SiteIndex } from "./model";
import { h, s } from "./dom";

export type LensMode = { mode: "off" } | { mode: "colour" } | { mode: "highlight"; key: string };

/** Whether the drawing already fades a box, by its style's opacity, as a
    capability page fades what a capability's realisers work with: dimming
    it again would all but hide it. */
function faded(node: SVGGElement): boolean {
  return node.querySelector(":scope > g[opacity], :scope > a > g[opacity]") !== null;
}

export class Lens {
  private layer: SVGGElement | undefined;
  private defs: SVGDefsElement | undefined;
  private readonly claims = new Map<string, Claim[]>();
  mode: LensMode = { mode: "off" };

  constructor(
    private readonly site: SiteIndex,
    private readonly svg: SVGSVGElement,
    private readonly nodes: Map<string, SVGGElement>,
    private readonly legend: HTMLElement,
  ) {
    for (const [id, node] of nodes) {
      if (!node.classList.contains("c4-node")) continue;
      const found = site.realises(id).filter((c) => c.capability.map === site.data.capabilityMaps?.[0]);
      if (found.length) this.claims.set(id, found);
    }
  }

  /** Whether any box in this diagram realises a capability. */
  applies(): boolean {
    return this.claims.size > 0;
  }

  /** Every capability a box here realises, with its ancestors, in map
      order, each with how many boxes realise it or one under it. */
  present(): { capability: Capability; count: number }[] {
    const site = this.site;
    const counts = new Map<string, number>();
    for (const claims of this.claims.values()) {
      const keys = new Set<string>();
      for (const { capability } of claims) {
        let key: string | undefined = capability.key;
        while (key) {
          keys.add(key);
          key = site.capability(key)?.parent;
        }
      }
      for (const key of keys) counts.set(key, (counts.get(key) ?? 0) + 1);
    }
    const map = site.data.capabilityMaps?.[0];
    return (map?.capabilities ?? [])
      .filter((c) => counts.has(c.key))
      .map((c) => ({ capability: site.capability(c.key)!, count: counts.get(c.key)! }));
  }

  set(mode: LensMode): void {
    this.mode = mode;
    this.paint();
  }

  /** Whether `id`'s box is lit under the current mode. */
  private matches(id: string): boolean {
    const mode = this.mode;
    if (mode.mode !== "highlight") return this.claims.has(id);
    return (this.claims.get(id) ?? []).some((c) => this.site.within(c.capability.key, mode.key));
  }

  private paint(): void {
    const site = this.site;
    const on = this.mode.mode !== "off";
    this.svg.classList.toggle("c4v-lens", on);
    this.ensureLayer().replaceChildren();
    for (const [id, node] of this.nodes) {
      const dim = on && node.classList.contains("c4-node") && !this.matches(id) && !faded(node);
      node.classList.toggle("c4v-dim", dim);
    }
    this.legend.replaceChildren();
    this.legend.hidden = !on;
    if (!on) return;

    const mode = this.mode;
    for (const [id, claims] of this.claims) {
      if (!this.matches(id)) continue;
      const node = this.nodes.get(id)!;
      let slots: number[];
      if (mode.mode === "highlight") {
        const root = site.rootOf(mode.key);
        slots = root ? [site.colour(root.key)] : [1];
      } else {
        const roots = [...new Set(claims.map((c) => site.rootOf(c.capability.key)?.key).filter((k): k is string => !!k))];
        slots = roots.map((k) => site.colour(k));
      }
      this.halo(node, slots);
    }

    if (mode.mode === "highlight") {
      const lit = [...this.claims.keys()].filter((id) => this.matches(id)).length;
      this.legend.append(
        h("span", { class: "c4v-legend-title" }, site.pathOf(mode.key).join(" › ")),
        h("span", { class: "c4v-muted" }, ` · ${lit} of ${this.nodes.size} ${lit === 1 ? "box" : "boxes"}`),
      );
      return;
    }
    const roots = new Set<string>();
    for (const claims of this.claims.values()) {
      for (const { capability } of claims) {
        const root = site.rootOf(capability.key);
        if (root) roots.add(root.key);
      }
    }
    for (const root of site.rootCapabilities()) {
      if (!roots.has(root.key)) continue;
      this.legend.append(
        h(
          "span",
          { class: "c4v-legend-item" },
          h("span", { class: "c4v-swatch", style: `background: var(--c4-cap-${site.colour(root.key)})`, "aria-hidden": "true" }),
          root.name,
        ),
      );
    }
  }

  /** A rounded halo behind `node`, one colour or stripes of several. */
  private halo(node: SVGGElement, slots: number[]): void {
    const box = node.getBBox();
    const pad = 6;
    const fill = slots.length === 1 ? `var(--c4-cap-${slots[0]})` : `url(#${this.gradient(slots)})`;
    const rect = s("rect", {
      x: box.x - pad,
      y: box.y - pad,
      width: box.width + 2 * pad,
      height: box.height + 2 * pad,
      rx: 12,
      ry: 12,
      class: "c4v-halo",
    });
    rect.style.fill = fill;
    if (slots.length === 1) rect.style.stroke = fill;
    this.ensureLayer().appendChild(rect);
  }

  /** Hard-stopped stripes, one per colour, defined once per combination. */
  private gradient(slots: number[]): string {
    const id = `c4v-stripes-${slots.join("-")}`;
    const defs = this.ensureDefs();
    if (defs.querySelector(`#${id}`)) return id;
    const gradient = s("linearGradient", { id, x1: 0, y1: 0, x2: 1, y2: 1 });
    slots.forEach((slot, i) => {
      for (const at of [i / slots.length, (i + 1) / slots.length]) {
        const stop = s("stop", { offset: at });
        stop.style.stopColor = `var(--c4-cap-${((slot - 1) % CAPABILITY_COLOURS) + 1})`;
        gradient.appendChild(stop);
      }
    });
    defs.appendChild(gradient);
    return id;
  }

  /** The halos sit first inside the diagram's own group, behind everything. */
  private ensureLayer(): SVGGElement {
    if (this.layer) return this.layer;
    const group = this.svg.querySelector(":scope > g[transform]") ?? this.svg;
    this.layer = s("g", { class: "c4v-halos", "aria-hidden": "true" });
    group.insertBefore(this.layer, group.firstChild);
    return this.layer;
  }

  private ensureDefs(): SVGDefsElement {
    if (this.defs) return this.defs;
    this.defs = this.svg.querySelector(":scope > defs") ?? this.svg.insertBefore(s("defs"), this.svg.firstChild);
    return this.defs;
  }
}
