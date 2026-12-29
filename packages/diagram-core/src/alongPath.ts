// Points along a drawn line, so that what sits on it (a dot, a number) is on
// the curve or the step that was drawn and not on a chord across it.

import type { Pt } from "./orthogonal";

const STEPS = 24;

/** The line as short straight runs. Reads what `edgeGeometry` writes:
    absolute M, L, Q and C. */
export function flatten(path: string): Pt[] {
  const points: Pt[] = [];
  for (const [, command, rest] of path.matchAll(/([MLQC])([^MLQC]*)/g)) {
    const n = (rest.match(/-?\d*\.?\d+(?:e-?\d+)?/gi) ?? []).map(Number);
    const at = (i: number): Pt => ({ x: n[i], y: n[i + 1] });
    if (command === "M" || command === "L") {
      for (let i = 0; i + 1 < n.length; i += 2) points.push(at(i));
      continue;
    }
    const from = points[points.length - 1];
    // A quadratic is a cubic whose controls are two thirds of the way out.
    const third = (end: Pt, c: Pt): Pt => ({
      x: end.x + ((c.x - end.x) * 2) / 3,
      y: end.y + ((c.y - end.y) * 2) / 3,
    });
    const to = command === "Q" ? at(2) : at(4);
    const [a, b] = command === "Q" ? [third(from, at(0)), third(to, at(0))] : [at(0), at(2)];
    for (let i = 1; i <= STEPS; i += 1) {
      const t = i / STEPS;
      const u = 1 - t;
      const mix = (axis: "x" | "y") =>
        u * u * u * from[axis] +
        3 * u * u * t * a[axis] +
        3 * u * t * t * b[axis] +
        t * t * t * to[axis];
      points.push({ x: mix("x"), y: mix("y") });
    }
  }
  return points;
}

const span = (a: Pt, b: Pt): number => Math.hypot(b.x - a.x, b.y - a.y);

export const lengthOf = (points: readonly Pt[]): number =>
  points.slice(1).reduce((sum, p, i) => sum + span(points[i], p), 0);

/** The point `distance` along the line, no further than its end. */
export function pointAt(points: readonly Pt[], distance: number): Pt {
  let left = distance;
  for (let i = 1; i < points.length; i += 1) {
    const [a, b] = [points[i - 1], points[i]];
    const length = span(a, b);
    if (length > 0 && left <= length) {
      const t = left / length;
      return { x: a.x + (b.x - a.x) * t, y: a.y + (b.y - a.y) * t };
    }
    left -= length;
  }
  return points[points.length - 1];
}
