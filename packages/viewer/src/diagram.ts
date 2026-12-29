/**
 * One diagram on a page, made interactive: zoom and pan, hover, a click
 * that opens the drawer, the capability lens, playback for a dynamic
 * view and moving lines for a data flow.
 *
 * It finds what to work on by the attributes the renderer puts on every
 * box and line (`data-c4-id` and friends, `svg.ts`), so it adds to the
 * SVG the page already shows and never redraws it. Without script the
 * page is the same diagram, every box still a link.
 */

import { Camera, MAX_FIT } from "./camera";
import { ICONS, button, h, icon, isMac, reducedMotion, s } from "./dom";
import type { Drawer, DrawerHost } from "./drawer";
import { Lens } from "./lens";
import type { SiteIndex } from "./model";
import { Player, labelText } from "./player";

interface EdgeHook {
  id: string;
  source: string;
  target: string;
  order?: string;
  line: SVGGElement;
  label?: SVGGElement;
}

type Focus = { kind: "node"; id: string } | { kind: "edge"; id: string };

/** A frame is at most this share of the window's height. */
const MAX_HEIGHT = 0.75;
const MIN_HEIGHT = 220;
/** How far a press may move and still count as a click. */
const CLICK_SLOP = 4;
/** What the toolbar and the player cover when the diagram is fitted. */
const TOOLBAR_SPACE = 52;
const PLAYER_SPACE = 64;
/** Page kinds whose lines carry data, and so move. */
const FLOW_KINDS = new Set(["data-flow", "data-lineage"]);

/** Anything that is a box or part of one: a boundary's title is on its own
    when a line runs through it. */
const BOX = "g.c4-node, g.c4-boundary, g.c4-boundary-title";

/** The badges a row of pills stands for: its tooltip has every one in full. */
function badgesIn(row: Element): string[] {
  return (row.querySelector("title")?.textContent ?? "").split(", ").filter(Boolean);
}

export class DiagramViewer implements DrawerHost {
  readonly stage: HTMLElement;
  readonly svg: SVGSVGElement;
  readonly camera: Camera;
  readonly nodes = new Map<string, SVGGElement>();
  private readonly edges: EdgeHook[] = [];
  private readonly edgesById = new Map<string, EdgeHook>();
  private readonly toolbar: HTMLElement;
  private readonly readout: HTMLButtonElement;
  private readonly hint: HTMLElement;
  private readonly legend: HTMLElement;
  private lens: Lens | undefined;
  private panel: HTMLElement | undefined;
  private hovered: Focus | undefined;
  private selected: Focus | undefined;
  private fitted = true;
  private hintTimer = 0;
  private dragged = false;

  constructor(
    private readonly container: HTMLElement,
    svg: SVGSVGElement,
    private readonly site: SiteIndex,
    private readonly drawer: Drawer,
  ) {
    this.svg = svg;
    this.camera = new Camera(svg);
    svg.removeAttribute("width");
    svg.removeAttribute("height");
    svg.setAttribute("preserveAspectRatio", "xMidYMid meet");
    // The drawing's white page covers only the drawing; the frame's own
    // background shows wherever the view moves.
    svg.querySelector(':scope > rect[width="100%"][height="100%"]')?.remove();

    const title = svg.querySelector(":scope > title")?.textContent ?? site.page?.title ?? "Diagram";
    this.readout = h("button", { type: "button", class: "c4v-button c4v-readout", title: "Zoom to 100%" }, "100%");
    this.readout.addEventListener("click", () => this.zoomTo(1));
    this.toolbar = h(
      "div",
      { class: "c4v-toolbar", role: "toolbar", "aria-label": "Diagram" },
      button("Zoom in", ICONS.plus, () => this.zoomBy(1.4)),
      button("Zoom out", ICONS.minus, () => this.zoomBy(1 / 1.4)),
      this.readout,
      button("Fit to frame", ICONS.fit, () => this.fit()),
    );
    this.hint = h("div", { class: "c4v-hint", "aria-hidden": "true" }, `${isMac() ? "⌘" : "Ctrl"} + scroll to zoom`);
    this.legend = h("div", { class: "c4v-legend", hidden: true });
    this.stage = h("div", {
      class: "c4v-stage",
      tabindex: "0",
      role: "group",
      "aria-label": `${title}. Plus and minus zoom, arrows pan, 0 fits.`,
    });
    container.classList.add("c4v-diagram");
    container.insertBefore(this.stage, svg);
    this.stage.append(svg, this.toolbar, this.legend, this.hint);

    this.camera.insets = { top: TOOLBAR_SPACE, right: 12, bottom: 12, left: 12 };
    this.collect();
    this.addTools();
    this.listen();
    this.size();
    this.camera.onChange(() => this.updateReadout());
    this.camera.fit(false);

    new ResizeObserver(() => {
      this.size();
      if (this.fitted) this.camera.fit(false);
      else this.camera.refit();
    }).observe(container);
  }

  // --- setting up ------------------------------------------------------------

  /** Find every box and line by the renderer's hooks. */
  private collect(): void {
    for (const node of this.svg.querySelectorAll<SVGGElement>("g.c4-node[data-c4-id], g.c4-boundary[data-c4-id]")) {
      const id = node.dataset.c4Id!;
      this.nodes.set(id, node);
      if (node.classList.contains("c4-node") && !node.querySelector("a")) {
        // Not a link (a site with no element pages): still reachable by
        // keyboard.
        node.setAttribute("tabindex", "0");
        node.setAttribute("role", "button");
        node.setAttribute("aria-label", this.site.name(this.site.target(id)));
      }
    }
    for (const row of this.svg.querySelectorAll("g.c4-badges")) {
      if (badgesIn(row).some((badge) => this.site.record(badge))) row.classList.add("c4v-badges");
    }
    const labels = new Map<string, SVGGElement>();
    for (const label of this.svg.querySelectorAll<SVGGElement>("g.c4-edge-label[data-c4-id]")) {
      labels.set(label.dataset.c4Id!, label);
    }
    for (const line of this.svg.querySelectorAll<SVGGElement>("g.c4-edge[data-c4-id]")) {
      const edge: EdgeHook = {
        id: line.dataset.c4Id!,
        source: line.dataset.c4Source ?? "",
        target: line.dataset.c4Target ?? "",
        order: line.dataset.c4Order,
        line,
        label: labels.get(line.dataset.c4Id!),
      };
      this.edges.push(edge);
      this.edgesById.set(edge.id, edge);
      // A wide, invisible copy of the line to hover and click: the drawn
      // one is a pixel or two wide.
      const path = line.querySelector("path");
      if (path) {
        const hit = s("path", { d: path.getAttribute("d") ?? "", class: "c4v-hit" });
        line.appendChild(hit);
      }
    }
  }

  /** The badges a click on one asks about: the one clicked when it is
      drawn in full, else all of its row (`OPN-002 +2`). None when the site
      has no record for any of them, and the click is on the box or line. */
  private badgesAt(target: Element): string[] {
    const row = target.closest("g.c4-badges");
    if (!row) return [];
    const all = badgesIn(row);
    if (!all.some((badge) => this.site.record(badge))) return [];
    const pill = target.closest("rect, text");
    const text = pill?.tagName === "rect" ? pill.nextElementSibling : pill;
    const one = all.find((badge) => badge === text?.textContent);
    return one ? [one] : all;
  }

  private addTools(): void {
    const site = this.site;
    if (site.hasCapabilities()) {
      const lens = new Lens(site, this.svg, this.nodes, this.legend);
      if (lens.applies()) {
        this.lens = lens;
        const toggle = button("Capabilities", ICONS.layers, (event) => {
          event.stopPropagation();
          this.togglePanel(toggle);
        });
        toggle.setAttribute("aria-haspopup", "true");
        toggle.setAttribute("aria-expanded", "false");
        toggle.classList.add("c4v-lens-toggle");
        this.toolbar.appendChild(toggle);
      }
    }
    if (FLOW_KINDS.has(site.page?.kind ?? "")) {
      const flow = button("Animate the data flow", ICONS.flow, () => {
        const on = !this.stage.classList.contains("c4v-flow");
        this.stage.classList.toggle("c4v-flow", on);
        flow.setAttribute("aria-pressed", String(on));
      });
      const on = !reducedMotion();
      this.stage.classList.toggle("c4v-flow", on);
      flow.setAttribute("aria-pressed", String(on));
      this.toolbar.appendChild(flow);
    }
    const player = new Player(this.edges, this.nodes, this.stage);
    if (player.applies()) {
      this.stage.appendChild(player.element);
      this.camera.insets.bottom = PLAYER_SPACE;
    }
    const maximise = button("Full screen", ICONS.expand, () => this.maximise(!this.stage.classList.contains("c4v-max")));
    maximise.classList.add("c4v-maximise");
    this.toolbar.appendChild(maximise);
  }

  /** The frame is as tall as the diagram at fit, within limits. */
  private size(): void {
    if (this.stage.classList.contains("c4v-max")) {
      this.stage.style.height = "";
      return;
    }
    const width = this.stage.clientWidth || this.container.clientWidth || 600;
    const content = this.camera.content;
    const { top, right, bottom, left } = this.camera.insets;
    const scale = Math.min((width - left - right) / content.width, MAX_FIT);
    const height = Math.min(content.height * scale + top + bottom, window.innerHeight * MAX_HEIGHT);
    this.stage.style.height = `${Math.round(Math.max(height, MIN_HEIGHT))}px`;
  }

  // --- input -----------------------------------------------------------------

  private listen(): void {
    const stage = this.stage;
    stage.addEventListener("click", (event) => this.onClick(event));
    stage.addEventListener("dblclick", (event) => this.onDoubleClick(event));
    stage.addEventListener("pointerover", (event) => this.onHover(event));
    stage.addEventListener("pointerleave", () => this.hover(undefined));
    stage.addEventListener("wheel", (event) => this.onWheel(event), { passive: false });
    stage.addEventListener("keydown", (event) => this.onKey(event));
    stage.addEventListener("focusin", (event) => {
      const node = (event.target as Element).closest?.(BOX);
      if (node instanceof SVGGElement) this.hover({ kind: "node", id: node.dataset.c4Id! });
    });
    this.listenForPan();
    this.listenForGestures();
    document.addEventListener("click", (event) => {
      if (this.panel && !this.panel.contains(event.target as Node)) this.closePanel();
    });
  }

  private onClick(event: MouseEvent): void {
    if (this.dragged) {
      event.preventDefault();
      this.dragged = false;
      return;
    }
    const target = event.target as Element;
    if (target.closest(".c4v-toolbar, .c4v-panel, .c4v-legend")) return;
    // A modified click opens the box's link as a link would.
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || event.button !== 0) return;
    const focus = this.focusAt(target);
    if (!focus) {
      this.select(undefined);
      this.drawer.close();
      return;
    }
    event.preventDefault();
    this.select(focus);
    const badges = this.badgesAt(target);
    if (badges.length) this.drawer.showRecords(badges, this);
    else this.show(focus);
  }

  private onDoubleClick(event: MouseEvent): void {
    const target = event.target as Element;
    if (target.closest(".c4v-toolbar, .c4v-panel")) return;
    const focus = this.focusAt(target);
    if (focus?.kind === "node") {
      this.focusOn(focus.id);
      return;
    }
    if (!focus) this.zoomBy(2, event.clientX, event.clientY);
  }

  /** The box or line under `target`. A boundary counts only by its label:
      a click on the empty space inside one is a click on nothing. */
  private focusAt(target: Element): Focus | undefined {
    const node = target.closest(BOX);
    if (node instanceof SVGGElement) {
      if (node.classList.contains("c4-boundary") && !target.closest("text, a, g.c4v-badges")) return undefined;
      return { kind: "node", id: node.dataset.c4Id! };
    }
    const edge = target.closest("g.c4-edge, g.c4-edge-label");
    if (edge instanceof SVGGElement) return { kind: "edge", id: edge.dataset.c4Id! };
    return undefined;
  }

  private onHover(event: PointerEvent): void {
    if (event.pointerType === "touch") return;
    this.hover(this.focusAt(event.target as Element));
  }

  private onWheel(event: WheelEvent): void {
    if (event.ctrlKey || event.metaKey) {
      // Also a trackpad pinch, which browsers report as a ctrl + wheel.
      event.preventDefault();
      const delta = event.deltaMode === 1 ? event.deltaY * 16 : event.deltaY;
      this.fitted = false;
      this.camera.zoomBy(Math.exp(-delta * 0.0025), event.clientX, event.clientY, false);
      return;
    }
    // A plain wheel scrolls the page, as everywhere else; say how to zoom.
    this.stage.classList.add("c4v-hinting");
    window.clearTimeout(this.hintTimer);
    this.hintTimer = window.setTimeout(() => this.stage.classList.remove("c4v-hinting"), 1200);
  }

  private onKey(event: KeyboardEvent): void {
    if (event.target !== this.stage && !(event.target as Element).closest?.(BOX)) return;
    const pan = 60;
    switch (event.key) {
      case "+":
      case "=":
        this.zoomBy(1.4);
        break;
      case "-":
      case "_":
        this.zoomBy(1 / 1.4);
        break;
      case "0":
        this.fit();
        break;
      case "ArrowLeft":
        this.pan(pan, 0);
        break;
      case "ArrowRight":
        this.pan(-pan, 0);
        break;
      case "ArrowUp":
        this.pan(0, pan);
        break;
      case "ArrowDown":
        this.pan(0, -pan);
        break;
      case "Escape":
        if (this.stage.classList.contains("c4v-max")) this.maximise(false);
        else if (this.drawer.isOpen()) this.drawer.close();
        else this.select(undefined);
        break;
      case "Enter":
      case " ": {
        const node = (event.target as Element).closest?.("g.c4-node[role=button]");
        if (!(node instanceof SVGGElement)) return;
        const focus: Focus = { kind: "node", id: node.dataset.c4Id! };
        this.select(focus);
        this.show(focus);
        break;
      }
      default:
        return;
    }
    event.preventDefault();
  }

  /** Drag to pan, with a mouse, a pen or one finger once zoomed in. */
  private listenForPan(): void {
    const stage = this.stage;
    const touches = new Map<number, { x: number; y: number }>();
    let start: { x: number; y: number; id: number } | undefined;
    let last = { x: 0, y: 0 };
    let pinch = 0;
    stage.addEventListener("pointerdown", (event) => {
      if ((event.target as Element).closest(".c4v-toolbar, .c4v-panel, .c4v-player")) return;
      if (event.pointerType === "mouse" && event.button !== 0) return;
      if (event.pointerType === "touch") {
        touches.set(event.pointerId, { x: event.clientX, y: event.clientY });
        if (touches.size === 2) {
          const [a, b] = [...touches.values()];
          pinch = Math.hypot(a.x - b.x, a.y - b.y);
          start = undefined;
          return;
        }
      }
      start = { x: event.clientX, y: event.clientY, id: event.pointerId };
      last = { x: event.clientX, y: event.clientY };
      this.dragged = false;
    });
    stage.addEventListener("pointermove", (event) => {
      if (event.pointerType === "touch" && touches.has(event.pointerId)) {
        touches.set(event.pointerId, { x: event.clientX, y: event.clientY });
        if (touches.size === 2 && pinch) {
          const [a, b] = [...touches.values()];
          const distance = Math.hypot(a.x - b.x, a.y - b.y);
          this.fitted = false;
          this.camera.zoomBy(distance / pinch, (a.x + b.x) / 2, (a.y + b.y) / 2, false);
          pinch = distance;
          return;
        }
      }
      if (!start || start.id !== event.pointerId) return;
      if (!this.dragged && Math.hypot(event.clientX - start.x, event.clientY - start.y) < CLICK_SLOP) return;
      if (!this.dragged) {
        this.dragged = true;
        stage.setPointerCapture(event.pointerId);
        stage.classList.add("c4v-panning");
      }
      this.pan(event.clientX - last.x, event.clientY - last.y);
      last = { x: event.clientX, y: event.clientY };
    });
    const end = (event: PointerEvent) => {
      touches.delete(event.pointerId);
      if (touches.size < 2) pinch = 0;
      if (start?.id === event.pointerId) start = undefined;
      stage.classList.remove("c4v-panning");
      // A click follows a mouse release; a drag must not count as one.
      if (this.dragged) window.setTimeout(() => (this.dragged = false), 0);
    };
    stage.addEventListener("pointerup", end);
    stage.addEventListener("pointercancel", end);
  }

  /** Safari's trackpad pinch arrives as gesture events, not a wheel. */
  private listenForGestures(): void {
    let scale = 1;
    type Gesture = Event & { scale: number; clientX: number; clientY: number };
    this.stage.addEventListener("gesturestart", (event) => {
      event.preventDefault();
      scale = (event as Gesture).scale;
    });
    this.stage.addEventListener("gesturechange", (event) => {
      event.preventDefault();
      const gesture = event as Gesture;
      this.fitted = false;
      this.camera.zoomBy(gesture.scale / scale, gesture.clientX, gesture.clientY, false);
      scale = gesture.scale;
    });
  }

  // --- camera ----------------------------------------------------------------

  zoomBy(factor: number, clientX?: number, clientY?: number): void {
    this.fitted = false;
    this.camera.zoomBy(factor, clientX, clientY);
  }

  zoomTo(zoom: number): void {
    this.fitted = false;
    this.camera.zoomTo(zoom);
  }

  fit(): void {
    this.fitted = true;
    this.camera.fit();
  }

  private pan(dx: number, dy: number): void {
    this.fitted = false;
    this.camera.panBy(dx, dy);
  }

  /** Bring a box to the middle of the frame. */
  focusOn(id: string): void {
    const node = this.nodes.get(id);
    if (!node) return;
    const box = node.getBBox();
    const matrix = node.getScreenCTM();
    const root = this.svg.getScreenCTM();
    if (!matrix || !root) return;
    // The box in the coordinates the viewBox is in, by way of the screen.
    const toRoot = root.inverse().multiply(matrix);
    const a = new DOMPoint(box.x, box.y).matrixTransform(toRoot);
    const b = new DOMPoint(box.x + box.width, box.y + box.height).matrixTransform(toRoot);
    this.fitted = false;
    this.camera.focus({ x: a.x, y: a.y, width: b.x - a.x, height: b.y - a.y });
  }

  private updateReadout(): void {
    this.readout.textContent = `${Math.round(this.camera.zoom() * 100)}%`;
    this.stage.classList.toggle("c4v-zoomed", !this.fitted);
  }

  private maximise(on: boolean): void {
    this.stage.classList.toggle("c4v-max", on);
    document.documentElement.classList.toggle("c4v-maximised", on);
    const toggle = this.toolbar.querySelector<HTMLButtonElement>(".c4v-maximise");
    if (toggle) {
      toggle.replaceChildren(icon([...(on ? ICONS.collapse : ICONS.expand)]));
      toggle.title = on ? "Exit full screen" : "Full screen";
      toggle.setAttribute("aria-label", toggle.title);
    }
    this.size();
    requestAnimationFrame(() => this.fit());
    this.stage.focus({ preventScroll: true });
  }

  // --- highlighting ----------------------------------------------------------

  private hover(focus: Focus | undefined): void {
    if (focus?.kind === this.hovered?.kind && focus?.id === this.hovered?.id) return;
    this.hovered = focus;
    this.paint();
  }

  private select(focus: Focus | undefined): void {
    this.selected = focus;
    this.paint();
  }

  /** Light the hovered or selected thing and what it touches; fade the
      rest. Hovering a box makes its lines move. */
  private paint(): void {
    const focus = this.hovered ?? this.selected;
    this.stage.classList.toggle("c4v-focus", !!focus);
    const litNodes = new Set<string>();
    const litEdges = new Set<string>();
    if (focus?.kind === "node") {
      litNodes.add(focus.id);
      for (const edge of this.edges) {
        if (edge.source === focus.id || edge.target === focus.id) {
          litEdges.add(edge.id);
          litNodes.add(edge.source);
          litNodes.add(edge.target);
        }
      }
    } else if (focus?.kind === "edge") {
      const edge = this.edgesById.get(focus.id);
      if (edge) {
        litEdges.add(edge.id);
        litNodes.add(edge.source);
        litNodes.add(edge.target);
      }
    }
    for (const [id, node] of this.nodes) {
      node.classList.toggle("c4v-lit", litNodes.has(id));
      node.classList.toggle("c4v-active", focus?.kind === "node" && focus.id === id);
      node.classList.toggle("c4v-selected", this.selected?.kind === "node" && this.selected.id === id);
    }
    for (const edge of this.edges) {
      const lit = litEdges.has(edge.id);
      const active = focus?.kind === "edge" && focus.id === edge.id;
      for (const el of [edge.line, edge.label]) {
        if (!el) continue;
        el.classList.toggle("c4v-lit", lit);
        el.classList.toggle("c4v-active", active);
      }
      edge.line.classList.toggle("c4v-march", lit && !reducedMotion());
    }
  }

  // --- the drawer ------------------------------------------------------------

  private show(focus: Focus): void {
    if (focus.kind === "node") {
      this.drawer.showElement(focus.id, this);
      return;
    }
    const edge = this.edgesById.get(focus.id);
    if (!edge) return;
    this.drawer.showLine(
      { id: edge.id, source: edge.source, target: edge.target, label: edge.label ? labelText(edge.label) : "" },
      this,
    );
  }

  /** Whether this diagram draws `id`, itself or as an instance. */
  has(id: string): boolean {
    return this.boxOf(id, false) !== undefined;
  }

  /** The box that draws `id`: its own, an instance of it, or, when
      `inside` allows, the nearest box it is inside. */
  private boxOf(id: string, inside: boolean): string | undefined {
    const site = this.site;
    let current: string | undefined = id;
    while (current) {
      if (this.nodes.has(current)) return current;
      for (const box of this.nodes.keys()) {
        if (site.target(box) === current) return box;
      }
      if (!inside) return undefined;
      current = site.element(current)?.parent;
    }
    return undefined;
  }

  /** Select the box that draws `id`, or the one it is inside, bring it
      into view and show `id` in the drawer. */
  reveal(id: string): boolean {
    const box = this.boxOf(id, true);
    if (box === undefined) return false;
    this.select({ kind: "node", id: box });
    this.focusOn(box);
    this.drawer.showElement(id, this);
    return true;
  }

  closed(): void {
    this.select(undefined);
  }

  // --- the lens panel --------------------------------------------------------

  private togglePanel(toggle: HTMLButtonElement): void {
    if (this.panel) {
      this.closePanel();
      return;
    }
    const lens = this.lens;
    if (!lens) return;
    const choose = (mode: Parameters<Lens["set"]>[0]) => {
      lens.set(mode);
      toggle.classList.toggle("c4v-on", mode.mode !== "off");
      this.closePanel();
    };
    const current = lens.mode;
    const option = (label: string, pressed: boolean, onClick: () => void, extra?: Node[]) => {
      const b = h("button", { type: "button", class: "c4v-option", "aria-pressed": String(pressed) }, extra ?? [], label);
      b.addEventListener("click", (event) => {
        event.stopPropagation();
        onClick();
      });
      return b;
    };
    const items = lens.present().map(({ capability, count }) => {
      const root = this.site.rootOf(capability.key);
      const swatch = h("span", {
        class: "c4v-swatch",
        style: root ? `background: var(--c4-cap-${this.site.colour(root.key)})` : undefined,
        "aria-hidden": "true",
      });
      const b = option(
        capability.name,
        current.mode === "highlight" && current.key === capability.key,
        () => choose({ mode: "highlight", key: capability.key }),
        [swatch],
      );
      b.style.paddingLeft = `${8 + (capability.level - 1) * 14}px`;
      b.appendChild(h("span", { class: "c4v-count" }, String(count)));
      return b;
    });
    this.panel = h(
      "div",
      { class: "c4v-panel", role: "dialog", "aria-label": "Capabilities" },
      h("div", { class: "c4v-panel-title" }, "Capabilities"),
      option("Off", current.mode === "off", () => choose({ mode: "off" })),
      option("Colour by capability", current.mode === "colour", () => choose({ mode: "colour" })),
      h("div", { class: "c4v-panel-title" }, "Highlight one"),
      h("div", { class: "c4v-panel-list" }, items),
    );
    this.panel.addEventListener("keydown", (event) => {
      if (event.key === "Escape") {
        event.stopPropagation();
        this.closePanel();
        toggle.focus();
      }
    });
    toggle.setAttribute("aria-expanded", "true");
    this.stage.appendChild(this.panel);
    this.panel.querySelector<HTMLButtonElement>("button")?.focus();
  }

  private closePanel(): void {
    this.panel?.remove();
    this.panel = undefined;
    this.toolbar.querySelector(".c4v-lens-toggle")?.setAttribute("aria-expanded", "false");
  }

  /** Turn the lens on from outside (search, a capability page). */
  setLens(mode: Parameters<Lens["set"]>[0]): void {
    this.lens?.set(mode);
    this.toolbar.querySelector(".c4v-lens-toggle")?.classList.toggle("c4v-on", mode.mode !== "off");
  }
}
