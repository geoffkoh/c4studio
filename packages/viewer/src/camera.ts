/**
 * Zoom and pan, by moving the SVG's `viewBox`: the diagram stays vector at
 * every zoom, and nothing inside it is touched.
 *
 * "Fit" shows the whole diagram, never larger than `MAX_FIT` times its
 * drawn size, so a two-box view is not blown up to fill a wide screen.
 * Zoom is measured against the drawn size: 100% is one SVG unit to one
 * CSS pixel.
 */

import { reducedMotion } from "./dom";

export interface Box {
  x: number;
  y: number;
  width: number;
  height: number;
}

/** The most a diagram is enlarged to fit its frame. */
export const MAX_FIT = 1.25;
/** Zoom limits, against the drawn size. */
export const MIN_ZOOM = 0.1;
export const MAX_ZOOM = 6;
const DURATION = 260;

const easeOut = (t: number): number => 1 - Math.pow(1 - t, 3);

/** Room kept clear at each side of the frame when fitting, in CSS
    pixels: what the toolbar and the player cover. */
export interface Insets {
  top: number;
  right: number;
  bottom: number;
  left: number;
}

export class Camera {
  /** The whole diagram, as drawn. */
  readonly content: Box;
  insets: Insets = { top: 0, right: 0, bottom: 0, left: 0 };
  private view: Box;
  private frame = 0;
  private readonly listeners: (() => void)[] = [];

  constructor(private readonly svg: SVGSVGElement) {
    const [x, y, width, height] = (svg.getAttribute("viewBox") ?? "")
      .split(/[\s,]+/)
      .map(Number);
    const w = Number(svg.getAttribute("width")) || width || 300;
    const hgt = Number(svg.getAttribute("height")) || height || 150;
    this.content = {
      x: Number.isFinite(x) ? x : 0,
      y: Number.isFinite(y) ? y : 0,
      width: width || w,
      height: height || hgt,
    };
    this.view = { ...this.content };
  }

  onChange(listener: () => void): void {
    this.listeners.push(listener);
  }

  /** The frame's size in CSS pixels. */
  private size(): { width: number; height: number } {
    const rect = this.svg.getBoundingClientRect();
    return { width: rect.width || 1, height: rect.height || 1 };
  }

  /** CSS pixels per SVG unit, as the view is now. */
  zoom(): number {
    const { width, height } = this.size();
    return Math.min(width / this.view.width, height / this.view.height);
  }

  /** The view that shows `box` whole in the frame, clear of the insets
      and centred in what they leave, at no more than `limit` zoom. */
  private framing(box: Box, limit: number, margin = 0): Box {
    const { width, height } = this.size();
    const { top, right, bottom, left } = this.insets;
    const free = { width: Math.max(width - left - right, 40), height: Math.max(height - top - bottom, 40) };
    const padded = {
      x: box.x - margin,
      y: box.y - margin,
      width: box.width + 2 * margin,
      height: box.height + 2 * margin,
    };
    const zoom = Math.min(free.width / padded.width, free.height / padded.height, limit);
    return {
      x: padded.x + padded.width / 2 - (left + free.width / 2) / zoom,
      y: padded.y + padded.height / 2 - (top + free.height / 2) / zoom,
      width: width / zoom,
      height: height / zoom,
    };
  }

  fit(animate = true): void {
    this.go(this.framing(this.content, MAX_FIT), animate);
  }

  /** Bring `box` (diagram coordinates) to the middle, near 100%. */
  focus(box: Box, animate = true): void {
    this.go(this.framing(box, Math.max(this.zoom(), 1), 48), animate);
  }

  /** Zoom by `factor` about a point in client coordinates, or the middle. */
  zoomBy(factor: number, clientX?: number, clientY?: number, animate = true): void {
    const current = this.zoom();
    const target = Math.min(MAX_ZOOM, Math.max(MIN_ZOOM, current * factor));
    const ratio = target / current;
    if (Math.abs(ratio - 1) < 1e-3) return;
    const rect = this.svg.getBoundingClientRect();
    const point = this.toDiagram(
      clientX ?? rect.left + rect.width / 2,
      clientY ?? rect.top + rect.height / 2,
    );
    const v = this.view;
    this.go(
      {
        x: point.x - (point.x - v.x) / ratio,
        y: point.y - (point.y - v.y) / ratio,
        width: v.width / ratio,
        height: v.height / ratio,
      },
      animate,
    );
  }

  /** Set the zoom to `zoom` about the middle. */
  zoomTo(zoom: number, animate = true): void {
    this.zoomBy(zoom / this.zoom(), undefined, undefined, animate);
  }

  /** Move the view by a distance in CSS pixels. */
  panBy(dx: number, dy: number): void {
    const zoom = this.zoom();
    const v = this.view;
    this.go({ ...v, x: v.x - dx / zoom, y: v.y - dy / zoom }, false);
  }

  /** A client point in diagram coordinates. */
  toDiagram(clientX: number, clientY: number): { x: number; y: number } {
    const matrix = this.svg.getScreenCTM();
    if (!matrix) return { x: this.view.x, y: this.view.y };
    const point = new DOMPoint(clientX, clientY).matrixTransform(matrix.inverse());
    return { x: point.x, y: point.y };
  }

  /** Keep the view's shape matched to the frame's after a resize. */
  refit(): void {
    const { width, height } = this.size();
    const v = this.view;
    const zoom = Math.min(width / v.width, height / v.height);
    const w = width / zoom;
    const hgt = height / zoom;
    this.apply({ x: v.x + v.width / 2 - w / 2, y: v.y + v.height / 2 - hgt / 2, width: w, height: hgt });
  }

  private go(target: Box, animate: boolean): void {
    cancelAnimationFrame(this.frame);
    if (!animate || reducedMotion()) {
      this.apply(target);
      return;
    }
    const start = { ...this.view };
    const began = performance.now();
    const step = (now: number) => {
      const t = Math.min(1, (now - began) / DURATION);
      const k = easeOut(t);
      this.apply({
        x: start.x + (target.x - start.x) * k,
        y: start.y + (target.y - start.y) * k,
        width: start.width + (target.width - start.width) * k,
        height: start.height + (target.height - start.height) * k,
      });
      if (t < 1) this.frame = requestAnimationFrame(step);
    };
    this.frame = requestAnimationFrame(step);
  }

  private apply(view: Box): void {
    this.view = view;
    const r = (n: number) => Math.round(n * 100) / 100;
    this.svg.setAttribute("viewBox", `${r(view.x)} ${r(view.y)} ${r(view.width)} ${r(view.height)}`);
    for (const listener of this.listeners) listener();
  }
}
