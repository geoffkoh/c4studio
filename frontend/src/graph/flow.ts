/**
 * From the API's graph payload to React Flow's nodes and edges, and back to
 * the absolute positions a layout is saved as. No React state in here.
 */
import type { Edge, Node } from "reactflow";

import {
  asLayoutEngine,
  CHROME_PREFIX,
  chromePlacement,
  curveOffsets,
  edgePaint,
  isChromeNode,
  layoutGraphWithRoutes,
  needsAutoLayout,
  normalizeStoredPositions,
  withLayoutRoute,
  type FloatingEdgeData,
  type LayoutEngine,
} from "@c4studio/diagram-core";
import { loadElk } from "../elk";
import { buildTrail, crumbLabel, drillTarget } from "../navigation";
import type { GraphData, ViewInfo, Workspace } from "../types";

// Synthetic group boundary ids from the backend's _insert_group_boundaries;
// the shared expand/collapse toggle tells groups apart by this prefix.
export const GROUP_NODE_PREFIX = "__group__";

/** The diagram title's chrome node. */
export const TITLE_NODE_ID = `${CHROME_PREFIX}title`;

/** Convert the API graph payload into React Flow nodes/edges. */
export async function toFlow(
  data: GraphData,
  view: ViewInfo,
  views: ViewInfo[],
  workspace: Workspace | null,
  onToggleExpand: (id: string, expand: boolean) => void,
  onGeometryChange: () => void,
  onShowDetails?: (id: string) => void,
  engine?: LayoutEngine,
): Promise<{ nodes: Node[]; edges: Edge[]; laidOut: boolean }> {
  const anyMissingPosition = needsAutoLayout(data.nodes);
  const trail = buildTrail(view, views, workspace);
  const parentView = trail.length > 1 ? trail[trail.length - 2] : undefined;
  const boundaryType =
    view.type === "component" ? "Container" : "Software System";

  const nodes: Node[] = data.nodes.map((n) => {
    const isBoundary = n.data.kind === "boundary";
    // Group boundaries can collapse to a single stand-in node; the flag
    // gives BoundaryNode its − control.
    const isGroupBoundary =
      isBoundary && (n.data as { boundaryLabel?: string }).boundaryLabel === "Group";
    // Only the view's own (root) boundary drills out to the parent view;
    // nested boundaries (expanded containers, deployment nodes) do not.
    const isRootBoundary = isBoundary && !n.parentId;
    const target =
      isRootBoundary && !n.data.expanded
        ? parentView
        : drillTarget(n, views, view);
    return {
      id: n.id,
      type: isBoundary ? "boundary" : "element",
      // The boundary's interior is pointer-transparent so edges behind it
      // stay hoverable; its label is the drag handle.
      ...(isBoundary ? { dragHandle: ".boundary__hit, .boundary__label" } : {}),
      position: n.position ?? { x: 0, y: 0 },
      ...(n.parentId
        ? { parentNode: n.parentId, extent: "parent" as const }
        : {}),
      ...(n.size ? { style: { ...n.size } } : {}),
      data: {
        ...n.data,
        ...(n.size && !isBoundary ? { boxSize: n.size } : {}),
        boundaryType,
        ...(isGroupBoundary ? { collapsible: true } : {}),
        drillKey: target?.key,
        drillLabel: target ? crumbLabel(target, workspace) : undefined,
        onToggleExpand,
        onGeometryChange,
        onShowDetails,
      },
    };
  });

  // Lines sharing a pair of elements bow apart, by the offsets `c4 render`
  // uses too (PP-222).
  const offsets = curveOffsets(data.edges);

  let edges: Edge[] = data.edges.map((e) => {
    const curveOffset = offsets.get(e.id);
    return {
      id: e.id,
      source: e.source,
      target: e.target,
      type: "floating",
      data: {
        label: e.label || undefined,
        order: e.order,
        curveOffset,
        waypoints: e.waypoints,
        routing: e.routing,
        styleRouting: e.styleRouting,
        styleFontSize: e.styleFontSize,
        styleWidth: e.styleWidth,
        sides: e.sides,
        labelOffset: e.labelOffset,
        perspectives: e.perspectives,
        notation: e.notation,
        marks: e.marks,
        muted: e.muted,
      },
      // Workspace relationship styles where they matched, the dashed
      // Structurizr-parity defaults everywhere else.
      ...edgePaint(e),
    };
  });

  // If any node lacks a stored position, run a fresh auto-layout; otherwise
  // adapt the stored absolute positions to the nested-node model.
  let positioned: Node[];
  if (anyMissingPosition) {
    const laid = await layoutGraphWithRoutes(nodes, edges, data.rankDirection, {
      rankSeparation: data.rankSeparation,
      nodeSeparation: data.nodeSeparation,
      // The toolbar's choice, else the view's own (PP-277).
      engine: engine ?? asLayoutEngine(data.layoutEngine),
      loadElk,
    });
    positioned = laid.nodes;
    // ELK's lines and label places come with its boxes (PP-278); a route
    // made by hand is kept, and one from an earlier ELK layout goes.
    edges = edges.map((edge) => ({
      ...edge,
      data: withLayoutRoute(
        edge.data as FloatingEdgeData,
        laid.routes.get(edge.id),
      ),
    }));
  } else {
    positioned = await normalizeStoredPositions(nodes, edges);
  }

  // The diagram's own title and legend. Added after layout and kept out of
  // the sidecar's `views` section (see absolutePositions): they describe
  // the diagram rather than belonging to it. They live inside the viewport,
  // not in a Panel, so PNG/SVG export captures them. Draggable out of the
  // way — a dragged position arrives via the payload's `chrome` map and
  // wins over the computed placement; double-click puts one back.
  const placement = chromePlacement(positioned);
  const stored = data.chrome ?? {};
  const chromePosition = (name: "title" | "legend") => {
    const point = stored[name];
    return point ? { x: point[0], y: point[1] } : placement[name];
  };
  const chrome: Node[] = [];
  const title = view.title || view.key;
  if (title) {
    chrome.push({
      id: TITLE_NODE_ID,
      type: "chrome",
      position: chromePosition("title"),
      data: { kind: "title", title, logo: data.workspaceIcon },
      draggable: true,
      selectable: false,
      deletable: false,
    });
  }
  // The key to merged lines rides in the legend panel (PP-229), so a view
  // with notes has a legend even when it has no styles to explain.
  if ((data.legend?.length ?? 0) > 0 || (data.notes?.length ?? 0) > 0) {
    chrome.push({
      id: `${CHROME_PREFIX}legend`,
      type: "chrome",
      position: chromePosition("legend"),
      data: { kind: "legend", entries: data.legend, notes: data.notes },
      draggable: true,
      selectable: false,
      deletable: false,
    });
  }
  return { nodes: [...positioned, ...chrome], edges, laidOut: anyMissingPosition };
}

/**
 * Where each box is and how big it was made, in diagram coordinates: what
 * an ELK route was drawn around (PP-278). Sizes are the ones set on the
 * node — a boundary's, or a resized element's — not the measured ones,
 * which arrive a frame later and would read as a change.
 */
export function boxFrame(nodes: Node[]): Map<string, string> {
  const absolute = absolutePositions(nodes);
  const frame = new Map<string, string>();
  for (const node of nodes) {
    const at = absolute[node.id];
    if (!at) continue;
    frame.set(
      node.id,
      `${at[0]},${at[1]},${node.style?.width ?? ""},${node.style?.height ?? ""}`,
    );
  }
  return frame;
}

/**
 * Absolute top-left positions for every node, resolving nested (parent-
 * relative) coordinates by walking the parent chain. This is the format
 * the layout sidecar stores, independent of the current nesting.
 */
export function absolutePositions(nodes: Node[]): Record<string, [number, number]> {
  const byId = new Map(nodes.map((n) => [n.id, n]));
  const positions: Record<string, [number, number]> = {};
  for (const node of nodes) {
    // The title and legend are not model elements; persisting them would
    // put junk ids in the user's layout sidecar.
    if (isChromeNode(node.id)) continue;
    let x = node.position.x;
    let y = node.position.y;
    let parent = node.parentNode ? byId.get(node.parentNode) : undefined;
    while (parent) {
      x += parent.position.x;
      y += parent.position.y;
      parent = parent.parentNode ? byId.get(parent.parentNode) : undefined;
    }
    positions[node.id] = [Math.round(x), Math.round(y)];
  }
  return positions;
}
