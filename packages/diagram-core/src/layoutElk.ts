// The ELK layout engine (PP-277): elkjs's layered algorithm over the whole
// graph at once, as the alternative to the recursive dagre layout in
// layout.ts.
//
// elkjs is never bundled. It ships once, as `elk.bundled.js` beside the
// headless renderer in the Python package, and each host loads it its own
// way — `c4 render` from disk, the Studio from a URL the server answers —
// by passing an `ElkLoader`. A host that passes none simply gets dagre.

import type { Edge, Node } from "reactflow";

import { edgeLabelBox, nodeBox, type NodeTextData } from "./nodeMetrics";

/** The part of an ELK JSON graph node this engine writes and reads. */
export interface ElkGraphNode {
  id: string;
  x?: number;
  y?: number;
  width?: number;
  height?: number;
  layoutOptions?: Record<string, string>;
  children?: ElkGraphNode[];
  edges?: ElkGraphEdge[];
}

/** The part of an ELK JSON edge this engine writes. */
export interface ElkGraphEdge {
  id: string;
  sources: string[];
  targets: string[];
  labels?: { text: string; width: number; height: number }[];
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

/** Space a boundary keeps around its children, as dagre's layout leaves. */
export interface BoundaryPadding {
  top: number;
  bottom: number;
  side: number;
}

export interface ElkPlacement {
  /** Top-left of each node, relative to its parent as React Flow expects. */
  positions: Map<string, { x: number; y: number }>;
  /** The size ELK gave every boundary that has children. */
  groupSizes: Map<string, { width: number; height: number }>;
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
  padding: BoundaryPadding,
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

  const elkNodes = new Map<string, ElkGraphNode>();
  function build(node: Node, around: Direction): ElkGraphNode {
    const children = childrenOf.get(node.id);
    if (!children || children.length === 0) {
      const leaf = { id: node.id, ...nodeBox((node.data ?? {}) as NodeTextData) };
      elkNodes.set(node.id, leaf);
      return leaf;
    }
    const own = separate.has(node.id) ? (hintOf(node.id) ?? around) : around;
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
          `[top=${padding.top},left=${padding.side},` +
          `bottom=${padding.bottom},right=${padding.side}]`,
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
    },
    children: (childrenOf.get(undefined) ?? []).map((n) => build(n, direction)),
    edges: [],
  };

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

    const text = (edge.data as { label?: string } | undefined)?.label;
    const box = text ? edgeLabelBox(text) : undefined;
    const container = run === undefined ? graph : elkNodes.get(run)!;
    (container.edges ??= []).push({
      id: edge.id,
      sources: [source],
      targets: [target],
      ...(text && box ? { labels: [{ text, width: box.width, height: box.height }] } : {}),
    });
  }

  const laid = await elk.layout(graph);

  const positions = new Map<string, { x: number; y: number }>();
  const groupSizes = new Map<string, { width: number; height: number }>();
  const walk = (parent: ElkGraphNode): void => {
    for (const child of parent.children ?? []) {
      positions.set(child.id, { x: child.x ?? 0, y: child.y ?? 0 });
      if (child.children && child.children.length > 0) {
        groupSizes.set(child.id, { width: child.width ?? 0, height: child.height ?? 0 });
        walk(child);
      }
    }
  };
  walk(laid);
  return { positions, groupSizes };
}

