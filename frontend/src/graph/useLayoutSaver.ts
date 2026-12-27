import { useCallback, useState, type MutableRefObject } from "react";
import type { Edge, Node } from "reactflow";

import {
  CHROME_PREFIX,
  isChromeNode,
  withoutLayoutRoute,
  type EdgeRouting,
  type FloatingEdgeData,
  type Pins,
} from "@c4studio/diagram-core";
import type { GraphPaneProps } from "../components/GraphPane";
import type { ViewInfo } from "../types";
import { absolutePositions, boxFrame } from "./flow";
import type { SetEdges } from "./types";

/** Saving the layout on screen, and saying whether that worked. */
export function useLayoutSaver({
  view,
  saveLayout,
  setEdges,
  landTween,
  edgesRef,
  routeFrameRef,
  movedChromeRef,
}: {
  view: ViewInfo | null;
  saveLayout: GraphPaneProps["saveLayout"];
  setEdges: SetEdges;
  landTween: () => Node[];
  edgesRef: MutableRefObject<Edge[]>;
  routeFrameRef: MutableRefObject<{ key: string; boxes: Map<string, string> }>;
  movedChromeRef: MutableRefObject<{ key: string; ids: Set<string> }>;
}) {
  const [layoutState, setLayoutState] = useState<"idle" | "saved" | "failed">(
    "idle",
  );

  /** Current bend points for every edge that has any, keyed by edge id. */
  const collectWaypoints = useCallback(
    (source: Edge[]): Record<string, [number, number][]> => {
      const out: Record<string, [number, number][]> = {};
      for (const edge of source) {
        const points = (edge.data as FloatingEdgeData | undefined)?.waypoints;
        if (points && points.length > 0) out[edge.id] = points;
      }
      return out;
    },
    [],
  );

  /** Edges re-routed by dragging a segment (PP-196), or keeping ELK's
      route (PP-278), for the sidecar. */
  const collectRouting = useCallback(
    (source: Edge[]): Record<string, EdgeRouting> => {
      const out: Record<string, EdgeRouting> = {};
      for (const edge of source) {
        const routing = (edge.data as FloatingEdgeData | undefined)?.routing;
        if (routing) out[edge.id] = routing;
      }
      return out;
    },
    [],
  );

  /** Pinned sides of re-routed edges, for the sidecar (PP-201). */
  const collectSides = useCallback((source: Edge[]): Record<string, Pins> => {
    const out: Record<string, Pins> = {};
    for (const edge of source) {
      const sides = (edge.data as FloatingEdgeData | undefined)?.sides;
      if (sides && (sides.source || sides.target)) out[edge.id] = sides;
    }
    return out;
  }, []);

  /** Dragged label offsets, keyed by edge id, for the layout sidecar. */
  const collectLabelOffsets = useCallback(
    (edges: Edge[]): Record<string, [number, number]> => {
      const offsets: Record<string, [number, number]> = {};
      for (const edge of edges) {
        const offset = (edge.data as FloatingEdgeData | undefined)?.labelOffset;
        if (offset && (offset[0] || offset[1])) {
          offsets[edge.id] = [Math.round(offset[0]), Math.round(offset[1])];
        }
      }
      return offsets;
    },
    [],
  );

  const saveCurrentLayout = useCallback(
    (edgeOverride?: Edge[], nodeOverride?: Node[]): Promise<boolean> => {
    if (!view) return Promise.resolve(false);
    const current = nodeOverride ?? landTween();
    // An ELK route is drawn round the boxes where ELK put them; once
    // either end has moved or been resized it goes, label place and all,
    // and the line follows the line style again (PP-278).
    let lines = edgeOverride ?? edgesRef.current;
    const frame = boxFrame(current);
    const before = routeFrameRef.current;
    if (before.key === view.key) {
      const moved = (id: string) => before.boxes.get(id) !== frame.get(id);
      const kept = lines.map((edge) =>
        (edge.data as FloatingEdgeData | undefined)?.routing === "elk" &&
        (moved(edge.source) || moved(edge.target))
          ? { ...edge, data: withoutLayoutRoute(edge.data as FloatingEdgeData) }
          : edge,
      );
      if (kept.some((edge, i) => edge !== lines[i])) {
        lines = kept;
        edgesRef.current = kept;
        setEdges(kept);
      }
    }
    routeFrameRef.current = { key: view.key, boxes: frame };
    const sizes: Record<string, [number, number]> = {};
    for (const node of current) {
      if (node.type === "boundary") {
        const width = node.width ?? Number(node.style?.width);
        const height = node.height ?? Number(node.style?.height);
        if (width > 0 && height > 0) {
          sizes[node.id] = [Math.round(width), Math.round(height)];
        }
      } else if (node.type === "element") {
        // Only a box with a size of its own — resized (PP-224) or placed by
        // a JSON layout. The rest are sized by their text, and must stay
        // that way so they grow when the text does.
        const width = Number(node.style?.width);
        const height = Number(node.style?.height);
        if (width > 0 && height > 0) {
          sizes[node.id] = [Math.round(width), Math.round(height)];
        }
      }
    }
    const chrome: Record<string, [number, number]> = {};
    const moved =
      movedChromeRef.current.key === view.key
        ? movedChromeRef.current.ids
        : new Set<string>();
    for (const node of current) {
      if (!isChromeNode(node.id) || !moved.has(node.id)) continue;
      chrome[node.id.slice(CHROME_PREFIX.length)] = [
        Math.round(node.position.x),
        Math.round(node.position.y),
      ];
    }
    return saveLayout(
      view.key,
      absolutePositions(current),
      sizes,
      collectWaypoints(lines),
      collectLabelOffsets(lines),
      chrome,
      collectRouting(lines),
      collectSides(lines),
    )
      .then(() => {
        setLayoutState("saved");
        window.setTimeout(() => setLayoutState("idle"), 1500);
        return true;
      })
      .catch(() => {
        setLayoutState("failed");
        return false;
      });
    },
    [
      view,
      collectWaypoints,
      collectLabelOffsets,
      collectRouting,
      collectSides,
      saveLayout,
      setEdges,
      landTween,
    ],
  );

  return { layoutState, setLayoutState, saveCurrentLayout };
}
