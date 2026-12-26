/**
 * What this browser remembers about the canvas: the line style, how the
 * mouse behaves, and whether the details card is open.
 */
import { asLineStyle, type LineStyle } from "@c4studio/diagram-core";

/** Relationship line routing, rendered by the floating edge. */
export type EdgeStyle = LineStyle;

export const EDGE_STYLE_STORAGE_KEY = "c4studio.edgeStyle";
export const HOVER_EMPHASIS_STORAGE_KEY = "c4studio.hoverEmphasis";
export const ANIMATE_EDGES_STORAGE_KEY = "c4studio.animateEdges";
export const SNAP_TO_GRID_STORAGE_KEY = "c4studio.snapToGrid";
export const INTERACTION_STORAGE_KEY = "c4studio.interaction";
export const DETAILS_STORAGE_KEY = "c4studio.details";

export const DETAILS_HINT_STORAGE_KEY = "c4studio.detailsHint";

// Drag snapping step. Matches the Background dot spacing so the dots read
// as the grid being snapped to rather than as unrelated decoration.
export const SNAP_GRID: [number, number] = [16, 16];

/**
 * What a left-drag on empty canvas does. Modal rather than a modifier so
 * neither gesture is hidden: in `pan` the diagram behaves as it always
 * has (drag pans, scroll zooms) and Shift+drag still selects; in `select`
 * a drag draws a selection box and panning moves to two-finger scroll and
 * the middle/right button.
 */
export type Interaction = "pan" | "select";

/** This browser's line style: what a view with none saved is drawn in. */
export function storedEdgeStyle(): EdgeStyle {
  return asLineStyle(window.localStorage.getItem(EDGE_STYLE_STORAGE_KEY)) ?? "bezier";
}

export function storedHoverEmphasis(): boolean {
  return window.localStorage.getItem(HOVER_EMPHASIS_STORAGE_KEY) !== "off";
}

/** Off unless explicitly enabled: motion is opt-in. */
export function storedAnimateEdges(): boolean {
  return window.localStorage.getItem(ANIMATE_EDGES_STORAGE_KEY) === "on";
}

/** Off unless explicitly enabled: free positioning stays the default. */
export function storedSnapToGrid(): boolean {
  return window.localStorage.getItem(SNAP_TO_GRID_STORAGE_KEY) === "on";
}

/** Closed unless explicitly opened: the canvas is for arranging first. */
export function storedDetailsOpen(): boolean {
  return window.localStorage.getItem(DETAILS_STORAGE_KEY) === "open";
}

/** Pan unless explicitly switched: a viewer pans on drag by convention. */
export function storedInteraction(): Interaction {
  return window.localStorage.getItem(INTERACTION_STORAGE_KEY) === "select"
    ? "select"
    : "pan";
}
