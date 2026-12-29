// The ELK layout engine (PP-277): elkjs's layered algorithm over the whole
// graph at once, as the alternative to the recursive dagre layout in
// layout.ts.
//
// elkjs is never bundled. It ships once, as `elk.bundled.js` beside the
// headless renderer in the Python package, and each host loads it its own
// way — `c4 render` from disk, the Studio from a URL the server answers —
// by passing an `ElkLoader`. A host that passes none simply gets dagre.

import type { Edge, Node } from "reactflow";

import { edgeLabelLayout, hasLabel, type EdgeLabelData } from "./edgeLabel";
import { boundaryMinWidth, boundaryPads } from "./boundary";
import {
  nodeWidth,
  nodeDrawnBox,
  shapeBox,
  textBelow,
  type NodeTextData,
} from "./nodeMetrics";

/** The part of an ELK JSON graph node this engine writes and reads. */
export interface ElkGraphNode {
  id: string;
  x?: number;
  y?: number;
  width?: number;
  height?: number;
  layoutOptions?: Record<string, string>;
  labels?: { text: string; width: number; height: number }[];
  children?: ElkGraphNode[];
  edges?: ElkGraphEdge[];
}

interface ElkPoint {
  x: number;
  y: number;
}

/** The part of an ELK JSON edge this engine writes, and what ELK adds. */
export interface ElkGraphEdge {
  id: string;
  sources: string[];
  targets: string[];
  labels?: { text: string; width: number; height: number; x?: number; y?: number }[];
  /** The route ELK drew, in diagram coordinates (`elk.json.edgeCoords`). */
  sections?: { startPoint: ElkPoint; endPoint: ElkPoint; bendPoints?: ElkPoint[] }[];
}

/** What `new ELK()` gives: an engine with an asynchronous `layout`. */
export interface ElkEngine {
  layout(graph: ElkGraphNode): Promise<ElkGraphNode>;
}

/**
 * Supplies an ELK instance, loading elkjs on first use. Hosts provide
 * one; the layout code never imports elkjs itself.
 */
export type ElkLoader = () => Promise<ElkEngine>;

type Direction = "TB" | "BT" | "LR" | "RL";

const ELK_DIRECTIONS: Record<Direction, string> = {
  TB: "DOWN",
  BT: "UP",
  LR: "RIGHT",
  RL: "LEFT",
};

/** A line as ELK drew it (PP-278). */
export interface ElkRoute {
  /** Start, bends and end, in diagram coordinates. */
  points: ElkPoint[];
  /** Where ELK put the label: its top-left, in diagram coordinates. */
  label?: ElkPoint;
}

export interface ElkPlacement {
  /** Top-left of each node, relative to its parent as React Flow expects. */
  positions: Map<string, { x: number; y: number }>;
  /** The size ELK gave every boundary that has children. */
  groupSizes: Map<string, { width: number; height: number }>;
  /** Every node's box in diagram coordinates, as ELK sized it. */
  boxes: Map<string, { x: number; y: number; width: number; height: number }>;
  /**
   * The route of every line ELK drew between its own two ends. A line it
   * drew to a boundary instead, because the end sits inside a separately
   * laid out box, has none: that route stops short of the element.
   */
  routes: Map<string, ElkRoute>;
}

/**
 * Lay the graph out with ELK.
 *
 * One pass over the whole hierarchy (`INCLUDE_CHILDREN`), so a line
 * between two deeply nested elements is placed knowing where both ends
 * are — the recursive dagre layout only ever sees one level at a time.
 * Edge labels are given their drawn size, so ranks are spread far enough
 * apart for the labels to sit between them.
 *
 * A boundary with a `c4studio.autolayout` hint (node data
 * `rankDirection`) is the exception: it, and everything inside it, is laid
 * out level by level in its own direction, as the dagre engine lays out
 * every boundary.
 */
export async function elkPlacement(
  nodes: Node[],
  edges: Edge[],
  direction: Direction,
  spacing: { rankSeparation: number; nodeSeparation: number },
  /** Room at a boundary's sides; above and below, see `boundaryPads`. */
  sidePadding: number,
  elk: ElkEngine,
): Promise<ElkPlacement> {
  const childrenOf = new Map<string | undefined, Node[]>();
  const parentOf = new Map<string, string>();
  for (const node of nodes) {
    const key = node.parentNode ?? undefined;
    if (node.parentNode) parentOf.set(node.id, node.parentNode);
    const siblings = childrenOf.get(key) ?? [];
    siblings.push(node);
    childrenOf.set(key, siblings);
  }

  // Half the rank separation between layers: a labelled edge puts its
  // label in a layer of its own, so two elements a rank apart are two
  // gaps apart. The full value made the network sample 70% taller than
  // dagre's layout of it, for no gain in legibility.
  const spacingOptions = {
    "elk.spacing.nodeNode": String(spacing.nodeSeparation),
    "elk.layered.spacing.nodeNodeBetweenLayers": String(
      Math.round(spacing.rankSeparation / 2),
    ),
    "elk.spacing.edgeNode": "24",
    "elk.spacing.edgeEdge": "16",
    "elk.spacing.edgeLabel": "4",
  };

  // What every layout run needs. The root is one run; so is each
  // boundary laid out on its own (below), and ELK does not carry these
  // into a separate run by itself.
  const runOptions = {
    ...spacingOptions,
    "elk.algorithm": "layered",
    "elk.edgeRouting": "ORTHOGONAL",
    "elk.edgeLabels.inline": "true",
    "elk.layered.nodePlacement.strategy": "NETWORK_SIMPLEX",
  };

  function hintOf(id: string): Direction | undefined {
    const data = byId.get(id)?.data as { rankDirection?: string } | undefined;
    const hint = data?.rankDirection;
    return hint === "TB" || hint === "BT" || hint === "LR" || hint === "RL"
      ? hint
      : undefined;
  }

  const byId = new Map(nodes.map((n) => [n.id, n]));
  const isGroup = (id: string): boolean => (childrenOf.get(id)?.length ?? 0) > 0;

  // ELK's single pass ignores a direction set on a nested box. So a
  // boundary with a `c4studio.autolayout` hint gets a run of its own, in
  // its own direction — and so does every boundary inside it, which is how
  // the dagre engine treats every boundary. A line crossing into such a
  // run attaches to the boundary itself, as dagre's lifted edges do.
  const separate = new Set<string>();
  const markSeparate = (id: string): void => {
    separate.add(id);
    for (const child of childrenOf.get(id) ?? []) {
      if (isGroup(child.id)) markSeparate(child.id);
    }
  };
  const findHinted = (parentId: string | undefined): void => {
    for (const child of childrenOf.get(parentId) ?? []) {
      if (!isGroup(child.id)) continue;
      if (hintOf(child.id) !== undefined) markSeparate(child.id);
      else findHinted(child.id);
    }
  };
  findHinted(undefined);

  /** Ancestors of `id`, nearest first, ending with `undefined` (the root). */
  const ancestors = (id: string): (string | undefined)[] => {
    const chain: (string | undefined)[] = [];
    for (let at = parentOf.get(id); at !== undefined; at = parentOf.get(at)) {
      chain.push(at);
    }
    chain.push(undefined);
    return chain;
  };

  // A box is given to ELK at the size it is drawn — its own, if it has
  // one, else as tall as its text (PP-257) — not the taller slot dagre
  // reserves. ELK routes a line to the box it was given, so a line into
  // the slot's middle would miss the middle of the box on screen (PP-278).
  const leafSize = (node: Node): { width: number; height: number } => {
    const width = Number(node.style?.width) || nodeWidth((node.data ?? {}) as NodeTextData);
    const height =
      Number(node.style?.height) ||
      nodeDrawnBox((node.data ?? {}) as NodeTextData, width).height;
    return { width, height };
  };

  const elkNodes = new Map<string, ElkGraphNode>();
  // Nodes whose text is under their shape: their whole size, and how far in
  // the shape ELK is given starts.
  const under = new Map<string, { x: number; width: number; height: number }>();
  function build(node: Node, around: Direction): ElkGraphNode {
    const children = childrenOf.get(node.id);
    if (!children || children.length === 0) {
      const leaf = { id: node.id, ...leafSize(node) };
      const data = (node.data ?? {}) as NodeTextData;
      if (textBelow(data)) {
        // Lines go to the shape; its text is a label ELK leaves room for.
        const shape = shapeBox(data, { x: 0, y: 0, ...leaf });
        const height = shape.y + shape.height;
        const own: ElkGraphNode = {
          id: node.id,
          width: shape.width,
          height,
          labels: [{ text: data.label ?? "", width: leaf.width, height: leaf.height - height }],
          layoutOptions: {
            "elk.nodeLabels.placement": "[H_CENTER, V_BOTTOM, OUTSIDE]",
            "elk.spacing.labelNode": "0",
          },
        };
        under.set(node.id, { ...leaf, x: shape.x });
        elkNodes.set(node.id, own);
        return own;
      }
      elkNodes.set(node.id, leaf);
      return leaf;
    }
    const own = separate.has(node.id) ? (hintOf(node.id) ?? around) : around;
    // At least as wide as its label, which never wraps (PP-273). Inside an
    // INCLUDE_CHILDREN run laid out vertically, ELK applies a compound
    // node's minimum size with its axes swapped (probed against elkjs
    // 0.12.2: `(500,0)` gave a box 500 tall), so the width goes second there.
    const labelWidth = boundaryMinWidth(node.data ?? {});
    const pads = boundaryPads(node.data ?? {});
    const swapped = !separate.has(node.id) && (own === "TB" || own === "BT");
    const group: ElkGraphNode = {
      id: node.id,
      layoutOptions: {
        ...(separate.has(node.id)
          ? {
              ...runOptions,
              "elk.hierarchyHandling": "SEPARATE_CHILDREN",
              "elk.direction": ELK_DIRECTIONS[own],
            }
          : spacingOptions),
        "elk.padding":
          `[top=${pads.top},left=${sidePadding},` +
          `bottom=${pads.bottom},right=${sidePadding}]`,
        "elk.nodeSize.constraints": "MINIMUM_SIZE",
        "elk.nodeSize.minimum": swapped ? `(0,${labelWidth})` : `(${labelWidth},0)`,
        "elk.contentAlignment": "H_CENTER V_TOP",
      },
      children: children.map((child) => build(child, own)),
    };
    elkNodes.set(node.id, group);
    return group;
  }

  const graph: ElkGraphNode = {
    id: "__root__",
    layoutOptions: {
      ...runOptions,
      "elk.direction": ELK_DIRECTIONS[direction],
      "elk.hierarchyHandling": "INCLUDE_CHILDREN",
      "elk.padding": "[top=0,left=0,bottom=0,right=0]",
      // Routes and labels in diagram coordinates, wherever ELK decides the
      // line lives; by default each is relative to its own container.
      "elk.json.edgeCoords": "ROOT",
    },
    children: (childrenOf.get(undefined) ?? []).map((n) => build(n, direction)),
    edges: [],
  };

  // Lines ELK draws to a boundary in place of an end: no route to keep.
  const lifted = new Set<string>();
  for (const edge of edges) {
    if (!byId.has(edge.source) || !byId.has(edge.target)) continue;
    const sourceUp = ancestors(edge.source);
    const targetUp = ancestors(edge.target);
    // ELK cannot draw a line from a box to something inside it, nor a loop.
    if (edge.source === edge.target) continue;
    if (sourceUp.includes(edge.target) || targetUp.includes(edge.source)) continue;

    // The run this line belongs to: its ends' nearest common ancestor if
    // that is laid out on its own, else the root's single pass.
    const common = sourceUp.find((id) => targetUp.includes(id));
    const run = common !== undefined && separate.has(common) ? common : undefined;
    // Within that run, a separately laid out box is opaque: lift each end
    // to the outermost such box between the run and the end.
    const lift = (end: string, up: (string | undefined)[]): string => {
      const below = up.slice(0, up.indexOf(run));
      const opaque = below.filter((id): id is string => id !== undefined && separate.has(id));
      return opaque.length > 0 ? opaque[opaque.length - 1] : end;
    };
    const source = lift(edge.source, sourceUp);
    const target = lift(edge.target, targetUp);
    if (source === target) continue;
    if (source !== edge.source || target !== edge.target) lifted.add(edge.id);

    const label = (edge.data ?? {}) as EdgeLabelData;
    const box = hasLabel(label) ? edgeLabelLayout(label) : undefined;
    const container = run === undefined ? graph : elkNodes.get(run)!;
    (container.edges ??= []).push({
      id: edge.id,
      sources: [source],
      targets: [target],
      ...(box
        ? { labels: [{ text: label.label ?? "", width: box.width, height: box.height }] }
        : {}),
    });
  }

  const laid = await elk.layout(graph);

  const positions = new Map<string, { x: number; y: number }>();
  const groupSizes = new Map<string, { width: number; height: number }>();
  const boxes = new Map<string, { x: number; y: number; width: number; height: number }>();
  const routes = new Map<string, ElkRoute>();
  const walk = (parent: ElkGraphNode, originX: number, originY: number): void => {
    for (const edge of parent.edges ?? []) {
      if (lifted.has(edge.id) || !edge.sections || edge.sections.length === 0) continue;
      const points = edge.sections.flatMap((section, i) => [
        ...(i === 0 ? [section.startPoint] : []),
        ...(section.bendPoints ?? []),
        section.endPoint,
      ]);
      const label = edge.labels?.[0];
      routes.set(edge.id, {
        points,
        ...(label && label.x !== undefined && label.y !== undefined
          ? { label: { x: label.x, y: label.y } }
          : {}),
      });
    }
    for (const child of parent.children ?? []) {
      const whole = under.get(child.id);
      const x = (child.x ?? 0) - (whole?.x ?? 0);
      const y = child.y ?? 0;
      positions.set(child.id, { x, y });
      boxes.set(child.id, {
        x: originX + x,
        y: originY + y,
        width: whole?.width ?? child.width ?? 0,
        height: whole?.height ?? child.height ?? 0,
      });
      if (child.children && child.children.length > 0) {
        groupSizes.set(child.id, { width: child.width ?? 0, height: child.height ?? 0 });
      }
      walk(child, originX + x, originY + y);
    }
  };
  walk(laid, 0, 0);
  return { positions, groupSizes, boxes, routes };
}

