// Auto-layout for graphs whose nodes arrive without stored positions.
//
// Boundary (group) nodes make this a compound layout, which plain dagre does
// not support. It is computed recursively, bottom-up: each group lays out its
// children (sizing itself to their bounding box plus padding and label
// space), then participates in its own parent's layout as a single large
// node. Edges crossing group borders are lifted to the ancestor that lives
// at the level being laid out. Groups nest to any depth (deployment views,
// expanded containers).

import dagre from "dagre";
import type { Edge, Node } from "reactflow";

import { edgeGeometry, type EdgeRouting } from "./edgePath";
import { nodeEnd } from "./outlines";
import { elkPlacement, type ElkLoader, type ElkPlacement } from "./layoutElk";
import { edgeLabelLayout, hasLabel, type EdgeLabelData } from "./edgeLabel";
import { boundaryMinWidth, boundaryPads } from "./boundary";
import {
  ICON_ALLOWANCE,
  NODE_MIN_HEIGHT,
  NODE_WIDTH,
  nodeBox,
  nodeDrawnBox,
  nodeWidth,
  type NodeTextData,
} from "./nodeMetrics";

// Node sizing lives in nodeMetrics, so dagre reserves exactly what the
// renderers draw; re-exported here because that is where callers have
// always imported it from.
const NODE_HEIGHT = NODE_MIN_HEIGHT;
export { ICON_ALLOWANCE };

// Space between a boundary edge and its children; the bottom pad leaves
// room for the boundary label.
const BOUNDARY_PAD_X = 28;

// Used when a caller passes no spacing. A view that declares `autoLayout`
// carries its own; these keep everything else looking as it always has.
const DEFAULT_RANK_SEPARATION = 90;
const DEFAULT_NODE_SEPARATION = 60;

// Clearance for the diagram's own title and legend, which sit outside the
// laid-out bounds so they cannot collide with an element.
const TITLE_OFFSET = 64;
const LEGEND_OFFSET = 48;

interface Size {
  width: number;
  height: number;
}

interface Point {
  x: number;
  y: number;
}

/**
 * The space a node needs, measured from its own text rather than assumed.
 *
 * A flat height here was the reason a long name pushed its rendered box
 * into the rank below: the web app grows `.node` around its content, and
 * dagre was never told.
 */
function nodeSize(node: Node): Size {
  return nodeBox((node.data ?? {}) as NodeTextData);
}

/** The box as it is drawn. */
function drawnSize(node: Node): Size {
  const data = (node.data ?? {}) as NodeTextData;
  const width = nodeWidth(data);
  return { width, height: nodeDrawnBox(data, width).height };
}

/**
 * Run dagre over one level of the graph and return top-left positions.
 *
 * dagre positions nodes by their centre; React Flow positions by the
 * top-left corner, so we offset by half of each node's size.
 */
export type RankDirection = "TB" | "BT" | "LR" | "RL";

export interface Spacing {
  /** Distance between ranks, i.e. along the layout direction. */
  rankSeparation?: number;
  /** Distance between nodes within a rank. */
  nodeSeparation?: number;
}

/**
 * The auto-layout engines, chosen per view by the `c4studio.layout.engine`
 * property (PP-277). The server names one for every view, ELK unless the
 * model chooses dagre (PP-305); a payload that names none gets dagre here,
 * which is also what a host without an ELK loader falls back to.
 */
export type LayoutEngine = "dagre" | "elk";

export const LAYOUT_ENGINES: readonly LayoutEngine[] = ["dagre", "elk"];

/** A layout engine name from untrusted input, or undefined if it is none. */
export function asLayoutEngine(value: unknown): LayoutEngine | undefined {
  return LAYOUT_ENGINES.find((engine) => engine === value);
}

export interface LayoutOptions extends Spacing {
  /** Which engine to run; dagre when absent. */
  engine?: LayoutEngine;
  /**
   * How this host loads elkjs. Without one, a request for ELK falls back
   * to dagre — elkjs is loaded on demand, never bundled (see layoutElk.ts).
   */
  loadElk?: ElkLoader;
}

function dagreLevel(
  items: { id: string; size: Size }[],
  edges: { source: string; target: string }[],
  direction: RankDirection,
  spacing?: Spacing,
): Map<string, Point> {
  const g = new dagre.graphlib.Graph();
  g.setDefaultEdgeLabel(() => ({}));
  g.setGraph({
    rankdir: direction,
    nodesep: spacing?.nodeSeparation ?? DEFAULT_NODE_SEPARATION,
    ranksep: spacing?.rankSeparation ?? DEFAULT_RANK_SEPARATION,
  });

  for (const item of items) {
    g.setNode(item.id, { ...item.size });
  }
  for (const edge of edges) {
    g.setEdge(edge.source, edge.target);
  }

  dagre.layout(g);

  const positions = new Map<string, Point>();
  for (const item of items) {
    const pos = g.node(item.id);
    positions.set(item.id, {
      x: pos.x - item.size.width / 2,
      y: pos.y - item.size.height / 2,
    });
  }
  return positions;
}

// A grid is as wide for its height as a screen; up to three boxes are a line.
const GRID_ASPECT = 1.6;
const LONGEST_LINE = 3;

/**
 * Place boxes nothing joins in rows, in the order given (PP-409). An engine
 * that ranks by relationships has one rank to put them in: a single line.
 */
function gridLevel(items: { id: string; size: Size }[], gap: number, left: boolean): Map<string, Point> {
  const tracksOf = (columns: number) => {
    const widths: number[] = [];
    const heights: number[] = [];
    items.forEach(({ size }, index) => {
      const [column, row] = [index % columns, Math.floor(index / columns)];
      widths[column] = Math.max(widths[column] ?? 0, size.width);
      heights[row] = Math.max(heights[row] ?? 0, size.height);
    });
    return { widths, heights };
  };
  const total = (tracks: number[]) => tracks.reduce((a, b) => a + b, gap * (tracks.length - 1));
  const misfit = (columns: number): number => {
    const { widths, heights } = tracksOf(columns);
    const ratio = total(widths) / total(heights) / GRID_ASPECT;
    return Math.max(ratio, 1 / ratio);
  };
  let columns = 1;
  for (let more = 2; more <= items.length; more += 1) {
    if (misfit(more) < misfit(columns)) columns = more;
  }
  const { widths, heights } = tracksOf(columns);
  const start = (tracks: number[], index: number) =>
    tracks.slice(0, index).reduce((a, b) => a + b + gap, 0);
  return new Map(
    items.map(({ id, size }, index) => {
      const column = index % columns;
      // Boundaries of many widths line up on their left; boxes on their middle.
      const inset = left ? 0 : (widths[column] - size.width) / 2;
      return [
        id,
        { x: start(widths, column) + inset, y: start(heights, Math.floor(index / columns)) },
      ];
    }),
  );
}

/** Whether a relationship joins two of the boxes, so there is an order to show. */
function anyJoined(nodes: Node[], edges: Edge[]): boolean {
  const ids = new Set(nodes.map((node) => node.id));
  return edges.some((e) => e.source !== e.target && ids.has(e.source) && ids.has(e.target));
}

/** Parent/child indices over the node list. */
function buildHierarchy(nodes: Node[]) {
  const parentOf = new Map<string, string>();
  const childrenOf = new Map<string | undefined, Node[]>();
  for (const node of nodes) {
    if (node.parentNode) parentOf.set(node.id, node.parentNode);
    const key = node.parentNode ?? undefined;
    const siblings = childrenOf.get(key) ?? [];
    siblings.push(node);
    childrenOf.set(key, siblings);
  }
  return { parentOf, childrenOf };
}

/**
 * The ancestor of `id` that is a direct child of `parentId`, or undefined
 * when `id` does not live under `parentId` at all.
 */
function ancestorAtLevel(
  id: string,
  parentId: string | undefined,
  parentOf: Map<string, string>,
): string | undefined {
  let current: string | undefined = id;
  while (current !== undefined) {
    const parent = parentOf.get(current);
    if (parent === parentId || (parent === undefined && parentId === undefined)) {
      return current;
    }
    current = parent;
  }
  return undefined;
}

/**
 * Assign positions to all nodes, sizing boundary group nodes (at any
 * nesting depth) to fit their children. Child positions are relative to
 * their parent, as React Flow expects for nested nodes.
 *
 * **Async by contract.** dagre computes inline; ELK (`options.engine`,
 * PP-277) is asynchronous, which is why every caller already awaited.
 * ELK lays out the whole hierarchy in one pass; dagre goes level by
 * level, below. A graph with no relationships needs neither: it is a grid.
 *
 * Still on `dagre@0.8.5` deliberately. The maintained `@dagrejs/dagre`
 * fork is not coordinate-compatible: it breaks cycles differently, which
 * re-ranks nodes on cyclic graphs (PP-92 measured a Person moving from the
 * top to the bottom of a context diagram). Changing engine is a layout
 * decision to take on its own merits, not a side effect of a dependency
 * upgrade.
 */
export async function layoutGraph(
  nodes: Node[],
  edges: Edge[],
  direction: RankDirection = "TB",
  options?: LayoutOptions,
): Promise<Node[]> {
  return (await layoutGraphWithRoutes(nodes, edges, direction, options)).nodes;
}

/**
 * A line as the layout drew it (PP-278), in the form the sidecar keeps a
 * route: the corners an orthogonal route passes through, and the label's
 * offset from where `edgeGeometry` would centre it on that route.
 */
export interface EdgeRoute {
  waypoints: [number, number][];
  labelOffset?: [number, number];
}

export interface LayoutResult {
  nodes: Node[];
  /** Lines the engine routed itself, by edge id. dagre routes none. */
  routes: Map<string, EdgeRoute>;
}

/**
 * `layoutGraph`, keeping the lines as well as the boxes. ELK routes each
 * line round the boxes and places its label clear of them; dagre's
 * level-by-level layout has no such routes to give, so its lines stay
 * the automatic ones.
 */
export async function layoutGraphWithRoutes(
  nodes: Node[],
  edges: Edge[],
  direction: RankDirection = "TB",
  options?: LayoutOptions,
): Promise<LayoutResult> {
  if (!anyJoined(nodes, edges)) {
    return { nodes: layoutByLevel(nodes, [], direction, options, true), routes: new Map() };
  }
  if (options?.engine === "elk") {
    const placed = await layoutWithElk(nodes, edges, direction, options);
    if (placed) return placed;
  }
  return {
    nodes: layoutByLevel(nodes, edges, direction, options),
    routes: new Map(),
  };
}

/** The edge fields a layout's route settles. */
export interface RoutedEdgeFields {
  waypoints?: [number, number][];
  routing?: EdgeRouting;
  labelOffset?: [number, number];
}

/**
 * An edge after a fresh layout. A route you made by hand wins — one
 * re-routed by dragging, or with bend points of its own; otherwise it
 * takes the layout's route and label place, and a route left over from an
 * earlier ELK layout goes, since the boxes it went round have moved.
 */
export function withLayoutRoute<T extends RoutedEdgeFields>(
  edge: T,
  route: EdgeRoute | undefined,
): T {
  const handMade =
    edge.routing === "orthogonal" ||
    (edge.routing === undefined && (edge.waypoints?.length ?? 0) > 0);
  if (handMade) return edge;
  if (route) {
    return {
      ...edge,
      waypoints: route.waypoints,
      routing: "elk",
      labelOffset: route.labelOffset,
    };
  }
  return edge.routing === "elk" ? withoutLayoutRoute(edge) : edge;
}

/** The edge with an ELK route, and the label place that came with it, gone. */
export function withoutLayoutRoute<T extends RoutedEdgeFields>(edge: T): T {
  if (edge.routing !== "elk") return edge;
  return { ...edge, waypoints: undefined, routing: undefined, labelOffset: undefined };
}

/**
 * ELK's lines as sidecar routes. The corners are ELK's bend points; its
 * start and end are left to `orthogonalRoute`, which joins a route to its
 * boxes on every render, so the route still meets a box that is resized
 * by a pixel. A straight line gets one corner, its midpoint, which keeps
 * it where ELK put it rather than on the boxes' centre line.
 */
function elkRoutes(
  placement: ElkPlacement,
  nodes: Node[],
  edges: Edge[],
): Map<string, EdgeRoute> {
  const dataOf = new Map(nodes.map((n) => [n.id, (n.data ?? {}) as NodeTextData]));
  const routes = new Map<string, EdgeRoute>();
  for (const edge of edges) {
    const drawn = placement.routes.get(edge.id);
    const [source, target] = [edge.source, edge.target].map((id) => {
      const box = placement.boxes.get(id);
      return box && nodeEnd(box, dataOf.get(id) ?? {});
    });
    if (!drawn || !source || !target || drawn.points.length < 2) continue;
    const points = drawn.points;
    const inner = points.slice(1, -1);
    const corners =
      inner.length > 0
        ? inner
        : [
            {
              x: (points[0].x + points[1].x) / 2,
              y: (points[0].y + points[1].y) / 2,
            },
          ];
    const waypoints = corners.map(
      (p) => [Math.round(p.x), Math.round(p.y)] as [number, number],
    );
    let labelOffset: [number, number] | undefined;
    const label = (edge.data ?? {}) as EdgeLabelData;
    if (drawn.label && hasLabel(label)) {
      const box = edgeLabelLayout(label);
      const at = edgeGeometry({ source, target, waypoints, routing: "elk" });
      const dx = Math.round(drawn.label.x + box.width / 2 - at.labelX);
      const dy = Math.round(drawn.label.y + box.height / 2 - at.labelY);
      if (dx || dy) labelOffset = [dx, dy];
    }
    routes.set(edge.id, { waypoints, ...(labelOffset ? { labelOffset } : {}) });
  }
  return routes;
}

/**
 * The ELK engine, or null when elkjs cannot be had here — the caller
 * then lays the graph out with dagre rather than not at all.
 */
async function layoutWithElk(
  nodes: Node[],
  edges: Edge[],
  direction: RankDirection,
  options: LayoutOptions,
): Promise<LayoutResult | null> {
  if (!options.loadElk) {
    console.warn("c4studio: ELK layout is not available here; using dagre");
    return null;
  }
  let placement;
  try {
    placement = await elkPlacement(
      nodes,
      edges,
      direction,
      {
        rankSeparation: options.rankSeparation ?? DEFAULT_RANK_SEPARATION,
        nodeSeparation: options.nodeSeparation ?? DEFAULT_NODE_SEPARATION,
      },
      BOUNDARY_PAD_X,
      await options.loadElk(),
    );
  } catch (error) {
    console.warn(
      `c4studio: ELK layout failed (${error instanceof Error ? error.message : String(error)}); using dagre`,
    );
    return null;
  }
  const placed = nodes.map((node) => {
    const size = placement.groupSizes.get(node.id);
    return {
      ...node,
      position: placement.positions.get(node.id) ?? { x: 0, y: 0 },
      ...(size ? { style: { ...node.style, ...size } } : {}),
    };
  });
  return { nodes: placed, routes: elkRoutes(placement, nodes, edges) };
}

/** dagre one level at a time or, with nothing joined, a `grid` at each. */
function layoutByLevel(
  nodes: Node[],
  edges: Edge[],
  direction: RankDirection,
  spacing?: Spacing,
  grid = false,
): Node[] {
  const { parentOf, childrenOf } = buildHierarchy(nodes);
  const positions = new Map<string, Point>();
  const groupSizes = new Map<string, Size>();
  const byId = new Map(nodes.map((node) => [node.id, node]));

  // A grid's gaps are all there is to see, so it goes by the drawn box, not
  // by the taller slot dagre has always been given.
  const boxOf = grid ? drawnSize : nodeSize;
  const sizeOf = (node: Node): Size => groupSizes.get(node.id) ?? boxOf(node);
  const labelWidthOf = (id: string | undefined): number => {
    const boundary = id === undefined ? undefined : byId.get(id);
    return boundary ? boundaryMinWidth(boundary.data ?? {}) : 0;
  };

  // A boundary can override the view's rank direction for its own children
  // via a `rankDirection` hint on its node data (authored in the DSL as the
  // `c4studio.autolayout` property). Each level runs its own dagre pass, so
  // the override is purely local: the boundary still sits in its parent's
  // flow, laid out by the parent's direction.
  function hintOf(parentId: string | undefined): RankDirection | undefined {
    if (parentId === undefined) return undefined;
    const hint = (
      byId.get(parentId)?.data as { rankDirection?: string } | undefined
    )?.rankDirection;
    return hint === "TB" || hint === "BT" || hint === "LR" || hint === "RL"
      ? hint
      : undefined;
  }

  function edgesAtLevel(
    parentId: string | undefined,
  ): { source: string; target: string }[] {
    const seen = new Set<string>();
    const lifted: { source: string; target: string }[] = [];
    for (const edge of edges) {
      const source = ancestorAtLevel(edge.source, parentId, parentOf);
      const target = ancestorAtLevel(edge.target, parentId, parentOf);
      if (!source || !target || source === target) continue;
      const key = `${source}->${target}`;
      if (seen.has(key)) continue;
      seen.add(key);
      lifted.push({ source, target });
    }
    return lifted;
  }

  /** Lay out the children of `parentId`; returns the resulting group size. */
  function layoutLevel(parentId: string | undefined): Size {
    const children = childrenOf.get(parentId) ?? [];
    // Bottom-up: size nested groups before laying out this level.
    for (const child of children) {
      if (childrenOf.has(child.id)) {
        groupSizes.set(child.id, layoutLevel(child.id));
      }
    }

    const items = children.map((c) => ({ id: c.id, size: sizeOf(c) }));
    const hint = hintOf(parentId);
    // A boundary told which way to go stays a line that way.
    const laidOut =
      grid && !hint && children.length > LONGEST_LINE
        ? gridLevel(
            items,
            spacing?.nodeSeparation ?? DEFAULT_NODE_SEPARATION,
            children.some((child) => childrenOf.has(child.id)),
          )
        : dagreLevel(items, edgesAtLevel(parentId), hint ?? direction, spacing);

    let maxX = 0;
    let maxY = 0;
    let minX = Number.POSITIVE_INFINITY;
    let minY = Number.POSITIVE_INFINITY;
    for (const child of children) {
      const pos = laidOut.get(child.id)!;
      const size = sizeOf(child);
      minX = Math.min(minX, pos.x);
      minY = Math.min(minY, pos.y);
      maxX = Math.max(maxX, pos.x + size.width);
      maxY = Math.max(maxY, pos.y + size.height);
    }
    if (children.length === 0) {
      minX = minY = maxX = maxY = 0;
    }

    // A boundary is at least as wide as its label (PP-273); the children
    // sit centred in the extra width.
    const content = maxX - minX + 2 * BOUNDARY_PAD_X;
    const width = Math.max(content, labelWidthOf(parentId));

    // Top level keeps dagre's coordinates; nested levels shift into the
    // parent's padded interior.
    const offsetX =
      parentId === undefined ? 0 : BOUNDARY_PAD_X - minX + (width - content) / 2;
    const pads = boundaryPads((parentId && byId.get(parentId)?.data) || {});
    const offsetY = parentId === undefined ? 0 : pads.top - minY;
    for (const child of children) {
      const pos = laidOut.get(child.id)!;
      positions.set(child.id, { x: pos.x + offsetX, y: pos.y + offsetY });
    }

    return {
      width,
      height: maxY - minY + pads.top + pads.bottom,
    };
  }

  layoutLevel(undefined);

  return nodes.map((node) => {
    const size = groupSizes.get(node.id);
    return {
      ...node,
      position: positions.get(node.id) ?? { x: 0, y: 0 },
      ...(size ? { style: { ...node.style, ...size } } : {}),
    };
  });
}

/**
 * Whether a graph has to be laid out afresh rather than from its stored
 * positions: some node has none, and it is not a boundary around other
 * nodes. A boundary is fitted around its children by
 * `normalizeStoredPositions`, so it needs no position of its own — which
 * is how a Structurizr JSON layout arrives, since Structurizr stores none
 * for boundaries (PP-220).
 */
export function needsAutoLayout(
  nodes: readonly { id: string; position?: unknown; parentId?: string }[],
): boolean {
  const parents = new Set(nodes.map((n) => n.parentId).filter(Boolean));
  return nodes.some((n) => !n.position && !parents.has(n.id));
}

/**
 * Adapt stored (absolute) positions to React Flow's nested-node model.
 *
 * Stored layouts are absolute — they predate boundaries — while a child of
 * a boundary is positioned relative to it. Boundaries without a stored
 * size are re-derived from their children's bounding box.
 *
 * Nesting is handled to any depth, innermost first, because every level
 * has to be measured before the level above it can be. It used to give up
 * and re-run auto-layout as soon as one boundary sat inside another, which
 * is *every grouped container view* — so arranging such a diagram, saving
 * it and reloading quietly threw the arrangement away (PP-181).
 *
 * Async despite doing no asynchronous work: it stands in for
 * `layoutGraph`, whose engine is swappable and may well be.
 */

/**
 * Where the title and legend go: above and below the laid-out diagram.
 *
 * Computed from the real nodes only, then the chrome is appended — it must
 * never take part in the layout it describes, nor be saved as if it were a
 * model element.
 */
export function chromePlacement(nodes: Node[]): {
  title: { x: number; y: number };
  legend: { x: number; y: number };
} {
  let minX = Number.POSITIVE_INFINITY;
  let minY = Number.POSITIVE_INFINITY;
  let maxY = Number.NEGATIVE_INFINITY;
  for (const node of nodes) {
    const height = Number(node.style?.height ?? nodeSize(node).height);
    minX = Math.min(minX, node.position.x);
    minY = Math.min(minY, node.position.y);
    maxY = Math.max(maxY, node.position.y + height);
  }
  if (!Number.isFinite(minX)) {
    return { title: { x: 0, y: 0 }, legend: { x: 0, y: 0 } };
  }
  return {
    title: { x: minX, y: minY - TITLE_OFFSET },
    legend: { x: minX, y: maxY + LEGEND_OFFSET },
  };
}

export async function normalizeStoredPositions(
  nodes: Node[],
  edges: Edge[],
): Promise<Node[]> {
  const { parentOf, childrenOf } = buildHierarchy(nodes);
  if (childrenOf.size <= 1) return nodes; // nothing nested to adapt
  void edges; // kept for the signature it shares with layoutGraph

  const nodesById = new Map(nodes.map((n) => [n.id, n]));
  /** Depth of each node, so boundaries can be measured innermost first. */
  const depthOf = (id: string): number => {
    let depth = 0;
    let parent = parentOf.get(id);
    while (parent !== undefined) {
      depth += 1;
      parent = parentOf.get(parent);
    }
    return depth;
  };

  // Absolute geometry per boundary. Deepest first: a boundary's box may
  // depend on the boxes of the boundaries inside it.
  const boxes = new Map<string, { position: Point; size: Size }>();
  const parents = [...childrenOf.keys()].filter(
    (id): id is string => id !== undefined,
  );
  parents.sort((a, b) => depthOf(b) - depthOf(a));

  // A node a JSON layout sized (PP-220) is that size, not its text's.
  const ownSize = (node: Node): Size => {
    const width = Number(node.style?.width);
    const height = Number(node.style?.height);
    return width > 0 && height > 0 ? { width, height } : nodeSize(node);
  };
  const absoluteSize = (node: Node): Size => boxes.get(node.id)?.size ?? ownSize(node);

  for (const parentId of parents) {
    const children = childrenOf.get(parentId) ?? [];
    const boundary = nodesById.get(parentId);
    const storedWidth = Number(boundary?.style?.width);
    const storedHeight = Number(boundary?.style?.height);
    if (boundary && storedWidth > 0 && storedHeight > 0) {
      // A user-resized boundary carries its own geometry; honour it.
      boxes.set(parentId, {
        position: boundary.position,
        size: { width: storedWidth, height: storedHeight },
      });
      continue;
    }
    let minX = Number.POSITIVE_INFINITY;
    let minY = Number.POSITIVE_INFINITY;
    let maxX = Number.NEGATIVE_INFINITY;
    let maxY = Number.NEGATIVE_INFINITY;
    for (const child of children) {
      const position = boxes.get(child.id)?.position ?? child.position;
      const size = absoluteSize(child);
      minX = Math.min(minX, position.x);
      minY = Math.min(minY, position.y);
      maxX = Math.max(maxX, position.x + size.width);
      maxY = Math.max(maxY, position.y + size.height);
    }
    if (!Number.isFinite(minX)) continue;
    // At least as wide as its label (PP-273), the children centred.
    const content = maxX - minX + 2 * BOUNDARY_PAD_X;
    const width = Math.max(content, boundary ? boundaryMinWidth(boundary.data ?? {}) : 0);
    const pads = boundaryPads(boundary?.data ?? {});
    boxes.set(parentId, {
      position: {
        x: minX - BOUNDARY_PAD_X - (width - content) / 2,
        y: minY - pads.top,
      },
      size: {
        width,
        height: maxY - minY + pads.top + pads.bottom,
      },
    });
  }
  if (boxes.size === 0) return nodes;

  return nodes.map((node) => {
    const box = boxes.get(node.id);
    const absolute = box?.position ?? node.position;
    const parentBox = node.parentNode ? boxes.get(node.parentNode) : undefined;
    const position = parentBox
      ? {
          x: absolute.x - parentBox.position.x,
          y: absolute.y - parentBox.position.y,
        }
      : absolute;
    return {
      ...node,
      position,
      ...(box ? { style: { ...node.style, ...box.size } } : {}),
    };
  });
}

export { NODE_WIDTH, NODE_HEIGHT };
