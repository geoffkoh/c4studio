import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type CSSProperties,
  type MouseEvent as ReactMouseEvent,
} from "react";
import ReactFlow, {
  Background,
  Controls,
  MiniMap,
  Panel,
  SelectionMode,
  useEdgesState,
  useNodesState,
  type Edge,
  type EdgeTypes,
  type Node,
  type NodeTypes,
  type ReactFlowInstance,
} from "reactflow";
import "reactflow/dist/style.css";

import {
  align,
  distribute,
  nudge,
  type AlignMode,
  type Box,
  type DistributeMode,
  type Moves,
  BoundaryNode,
  ChromeNode,
  CHROME_PREFIX,
  chromePlacement,
  isChromeNode,
  edgePaint,
  EDGE_HOVER_MARKER,
  ElementNode,
  ExportButtons,
  FloatingEdge,
  insertionIndex,
  insertStep,
  asLineStyle,
  curveOffsets,
  asLayoutEngine,
  layoutGraphWithRoutes,
  nearestRun,
  needsAutoLayout,
  orthogonalRoute,
  segmentRuns,
  perspectiveLegendEntries,
  withLiveValue,
  normalizeStoredPositions,
  withLayoutRoute,
  withoutLayoutRoute,
  type EdgeRouting,
  type ElementNodeData,
  type LayoutEngine,
  type LineStyle,
  type FloatingEdgeData,
  type Pins,
  type Pt,
  type ModelFinding,
  type Rect,
  type Side,
  type WorkspaceLogo,
} from "@c4studio/diagram-core";
import { loadElk } from "../elk";
import { marchingEdgeIds, marchingStyle } from "../marching";
import { buildTrail, crumbLabel, drillTarget } from "../navigation";
import { isTypingTarget } from "../shortcuts";
import { IMPACT, IMPACT_FADED, impactPerspectives, withImpact } from "../impact";
import type {
  DslDiagnostic,
  GPerspective,
  GraphData,
  ImpactResult,
  StyleEditRequest,
  StyleLocation,
  ViewInfo,
  Workspace,
} from "../types";
import {
  EdgeContextMenu,
  type EdgeMenuState,
  type MenuAction,
} from "./EdgeContextMenu";
import { KeyboardShortcuts } from "./KeyboardShortcuts";
import { DiagramDetails } from "./DiagramDetails";
import type { StylePreview } from "./StyleEditor";
import { LayoutsMenu, type LayoutsApi } from "./LayoutsMenu";
import { SelectionTools } from "./SelectionTools";
import { ToolbarMenu } from "./ToolbarMenu";

const NODE_TYPES: NodeTypes = {
  element: ElementNode,
  boundary: BoundaryNode,
  chrome: ChromeNode,
};
const EDGE_TYPES: EdgeTypes = { floating: FloatingEdge };

/** Relationship line routing, rendered by the floating edge. */
type EdgeStyle = LineStyle;

const EDGE_STYLES: { value: EdgeStyle; label: string }[] = [
  { value: "bezier", label: "Bezier" },
  { value: "straight", label: "Straight" },
  { value: "step", label: "Step" },
  { value: "smoothstep", label: "Smooth step" },
];

/** The Reset layout menu: re-run auto-layout with either engine (PP-277).
    The view's own engine is marked; the other is a one-off trial. */
const LAYOUT_ENGINE_CHOICES: { value: LayoutEngine; label: string; title: string }[] = [
  {
    value: "dagre",
    label: "With dagre",
    title: "Lay the view out with dagre, level by level",
  },
  {
    value: "elk",
    label: "With ELK",
    title:
      "Lay the view out with ELK: the whole hierarchy at once, with room for line labels",
  },
];

// Synthetic group boundary ids from the backend's _insert_group_boundaries;
// the shared expand/collapse toggle tells groups apart by this prefix.
const GROUP_NODE_PREFIX = "__group__";

const EDGE_STYLE_STORAGE_KEY = "c4studio.edgeStyle";
const HOVER_EMPHASIS_STORAGE_KEY = "c4studio.hoverEmphasis";
const ANIMATE_EDGES_STORAGE_KEY = "c4studio.animateEdges";
const SNAP_TO_GRID_STORAGE_KEY = "c4studio.snapToGrid";
const INTERACTION_STORAGE_KEY = "c4studio.interaction";
const DETAILS_STORAGE_KEY = "c4studio.details";
/** The diagram title's chrome node. */
const TITLE_NODE_ID = `${CHROME_PREFIX}title`;

/** The node fields a box's style preview paints (PP-231, PP-239). */
function previewFields(
  property: string,
  value: string,
  tint: boolean | undefined,
  was: { iconTint?: string; textColor?: string } | undefined,
): Record<string, unknown> {
  switch (property) {
    case "background":
      return { color: value, background: value };
    case "color":
      return { textColor: value };
    case "icon":
      // A one-colour icon is drawn in the text colour, as the server
      // paints it once written (PP-239).
      return { icon: value, iconTint: tint ? (was?.iconTint ?? was?.textColor ?? "#ffffff") : was?.iconTint };
    default:
      return { stroke: value };
  }
}
const DETAILS_HINT_STORAGE_KEY = "c4studio.detailsHint";

// Drag snapping step. Matches the Background dot spacing so the dots read
// as the grid being snapped to rather than as unrelated decoration.
const SNAP_GRID: [number, number] = [16, 16];

// Screen pixels a press must travel before it is a drag rather than a click.
const NODE_DRAG_THRESHOLD = 3;

// Upstream's `structurizr.perspective.interval` default: 60s.
const PERSPECTIVE_REFRESH_MS = 60_000;

/**
 * What a left-drag on empty canvas does. Modal rather than a modifier so
 * neither gesture is hidden: in `pan` the diagram behaves as it always
 * has (drag pans, scroll zooms) and Shift+drag still selects; in `select`
 * a drag draws a selection box and panning moves to two-finger scroll and
 * the middle/right button.
 */
type Interaction = "pan" | "select";

const INTERACTIONS: { value: Interaction; label: string }[] = [
  { value: "pan", label: "Pan" },
  { value: "select", label: "Select" },
];

// Mouse buttons that pan while in select mode. Middle only: the right
// button opens the relationship context menu.
const PAN_BUTTONS = [1];

/** The named perspective on a node's or edge's data, if it carries one. */
function findPerspective(
  data: { perspectives?: GPerspective[] } | undefined,
  name: string,
): GPerspective | undefined {
  return data?.perspectives?.find((p) => p.name === name);
}

/** This browser's line style: what a view with none saved is drawn in. */
function storedEdgeStyle(): EdgeStyle {
  return asLineStyle(window.localStorage.getItem(EDGE_STYLE_STORAGE_KEY)) ?? "bezier";
}

function storedHoverEmphasis(): boolean {
  return window.localStorage.getItem(HOVER_EMPHASIS_STORAGE_KEY) !== "off";
}

/** Off unless explicitly enabled: motion is opt-in. */
function storedAnimateEdges(): boolean {
  return window.localStorage.getItem(ANIMATE_EDGES_STORAGE_KEY) === "on";
}

/** Off unless explicitly enabled: free positioning stays the default. */
function storedSnapToGrid(): boolean {
  return window.localStorage.getItem(SNAP_TO_GRID_STORAGE_KEY) === "on";
}

/** Closed unless explicitly opened: the canvas is for arranging first. */
function storedDetailsOpen(): boolean {
  return window.localStorage.getItem(DETAILS_STORAGE_KEY) === "open";
}

/** Pan unless explicitly switched: a viewer pans on drag by convention. */
function storedInteraction(): Interaction {
  return window.localStorage.getItem(INTERACTION_STORAGE_KEY) === "select"
    ? "select"
    : "pan";
}

interface GraphPaneProps {
  view: ViewInfo | null;
  views: ViewInfo[];
  workspace: Workspace | null;
  onNavigate: (view: ViewInfo) => void;
  /**
   * How to reach the backend. Injected rather than imported so the pane
   * can be embedded where there is no c4studio API to call — a
   * Confluence macro reading Forge storage, or github.dev talking to the
   * Pyodide bridge.
   */
  loadGraph: (
    key: string,
    expand: string[] | null,
    collapse: string[] | null,
  ) => Promise<GraphData>;
  /** Read live values for a perspective, keyed by the URL each came
      from. Absent where the server does not offer them — the capability
      is the server's to grant, so the UI cannot poll what it will not
      answer (PP-179). */
  loadPerspectiveValues?: (name: string) => Promise<Record<string, string>>;
  /** Persist expand/collapse state so it survives reloads. */
  saveExpansion: (
    key: string,
    expanded: string[],
    collapsed: string[],
  ) => Promise<unknown>;
  /** Persist the view's line style to the layout sidecar, where `c4 render`
      reads it (PP-222). */
  saveLineStyle?: (key: string, style: LineStyle) => Promise<unknown>;
  saveLayout: (
    key: string,
    positions: Record<string, [number, number]>,
    sizes: Record<string, [number, number]>,
    waypoints: Record<string, [number, number][]>,
    labels: Record<string, [number, number]>,
    chrome: Record<string, [number, number]>,
    routing: Record<string, EdgeRouting>,
    sides: Record<string, Pins>,
  ) => Promise<unknown>;
  resetLayout: (key: string) => Promise<unknown>;
  /** Named layouts (PP-197); the Layouts menu is shown only when given. */
  layouts?: LayoutsApi;
  /** The details card (PP-205); offered only when given. Kept when the
      source editor is open beside the diagram (PP-214): it is the way
      into the source, and below 640px it stacks under the controls. */
  details?: {
    onShowDefinition: (elementId: string) => void;
    /** Open a CALM node's detailed architecture (PP-293). */
    onOpenDetail?: (reference: string) => void;
    /** What else a change to the element involves (PP-193); the card
        offers the overlay only when this is given. */
    loadImpact?: (elementId: string) => Promise<ImpactResult>;
    /** Open the source at a style rule (PP-230). */
    onShowStyle?: (kind: StyleLocation["kind"], tag: string) => void;
    /** Recolour from the card (PP-231); absent in Viewer mode. */
    onEditStyle?: (edit: StyleEditRequest) => Promise<string>;
    /** Whether "only this element" is offered (PP-324); false for CALM. */
    elementStyleEditable?: boolean;
  };
  /** Where each style rule is written, from the source listing (PP-230).
      Its own prop: `details` is kept stable, and this changes on a save. */
  styleLocations?: StyleLocation[];
  /** The model check's findings (PP-282): each element that fails one is
      marked on the diagram, its tooltip saying why. */
  findings?: DslDiagnostic[];
}

/** Convert the API graph payload into React Flow nodes/edges. */
async function toFlow(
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
        sides: e.sides,
        labelOffset: e.labelOffset,
        perspectives: e.perspectives,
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
function boxFrame(nodes: Node[]): Map<string, string> {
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

// Expand/collapse and re-layout transitions tween between the old and new
// layouts instead of jumping.
const TWEEN_MS = 320;

function easeInOutCubic(t: number): number {
  return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
}

interface Tween {
  from: { x: number; y: number };
  to: { x: number; y: number };
  fromWidth?: number;
  fromHeight?: number;
  toWidth?: number;
  toHeight?: number;
}

/**
 * Absolute top-left positions for every node, resolving nested (parent-
 * relative) coordinates by walking the parent chain. This is the format
 * the layout sidecar stores, independent of the current nesting.
 */
function absolutePositions(nodes: Node[]): Record<string, [number, number]> {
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

/**
 * Renders the selected view's graph with React Flow: nested C4 boundaries
 * (to any depth — deployment nodes, expanded containers), centre-anchored
 * floating edges, draggable nodes, zoom/pan, a breadcrumb for drill in/out
 * navigation, controls and a minimap. Falls back to friendly notices for
 * unsupported/empty views and load errors.
 */
export function GraphPane({
  view,
  views,
  workspace,
  onNavigate,
  loadGraph,
  loadPerspectiveValues,
  saveExpansion,
  saveLineStyle,
  saveLayout,
  resetLayout,
  layouts,
  details,
  styleLocations,
  findings,
}: GraphPaneProps) {
  const [nodes, setNodes, onNodesChange] = useNodesState([]);
  const [edges, setEdges, onEdgesChange] = useEdgesState([]);
  const [status, setStatus] = useState<"idle" | "loading" | "error" | "ready">(
    "idle",
  );
  const [error, setError] = useState<string | null>(null);
  const [edgeStyle, setEdgeStyle] = useState<EdgeStyle>(storedEdgeStyle);
  // The perspective being shown (PP-173). Kept across views, as upstream
  // keeps its filter; ignored on a model that has no perspective by that
  // name, so reloading after a rename does not leave everything faded.
  const [perspective, setPerspective] = useState<string | null>(null);
  const [perspectiveNames, setPerspectiveNames] = useState<string[]>([]);
  // What the server sent for the view on screen: the details card reads
  // properties and relationships from it by id.
  const [payload, setPayload] = useState<GraphData | null>(null);
  const [detailsOpen, setDetailsOpen] = useState<boolean>(storedDetailsOpen);
  const [detailsHint, setDetailsHint] = useState(false);
  // Live values for the shown perspective, keyed by the URL they came
  // from. Empty unless the server was started with
  // `--dynamic-perspectives` and something on screen declares one.
  const [liveValues, setLiveValues] = useState<Record<string, string>>({});
  const activePerspective =
    perspective !== null && perspectiveNames.includes(perspective)
      ? perspective
      : null;
  // The impact overlay (PP-193): one element's change, painted as a
  // perspective of its own. Shown instead of a model perspective, never
  // beside one — two overlays fading by different rules would leave
  // "faded" meaning nothing in particular.
  const [impact, setImpact] = useState<ImpactResult | null>(null);
  const impactMap = useMemo(
    () => (impact ? impactPerspectives(impact) : null),
    [impact],
  );
  const overlay = impactMap ? IMPACT : activePerspective;
  // Hover emphasis: highlight the hovered relationship, dim the rest.
  const [hoverEmphasis, setHoverEmphasis] = useState<boolean>(storedHoverEmphasis);
  const [hoveredEdgeId, setHoveredEdgeId] = useState<string | null>(null);
  // Marching ants (PP-195): the hovered node's relationships animate.
  const [animateEdges, setAnimateEdges] = useState<boolean>(storedAnimateEdges);
  const [hoveredNodeId, setHoveredNodeId] = useState<string | null>(null);
  const [snapToGrid, setSnapToGrid] = useState<boolean>(storedSnapToGrid);
  const [interaction, setInteraction] =
    useState<Interaction>(storedInteraction);
  const [edgeMenu, setEdgeMenu] = useState<EdgeMenuState | null>(null);
  const [layoutState, setLayoutState] = useState<"idle" | "saved" | "failed">(
    "idle",
  );
  // Bumped by "reset layout" to force a refetch of the current view.
  const [layoutEpoch, setLayoutEpoch] = useState(0);
  // An engine picked from the Reset layout menu, for the view it was
  // picked in (PP-277). The layout it gives is saved at once, ELK's lines
  // with it (PP-278), so the view stays that way after a reload.
  const [engineOverride, setEngineOverride] = useState<{
    key: string;
    engine: LayoutEngine;
  } | null>(null);
  // Expanded element ids and collapsed group ids, scoped to the view they
  // were toggled in. Before the first graph of a view arrives the state is
  // unknown (`null` from the memos below), which makes loadGraph omit the
  // parameters so the server applies what the layout sidecar has saved;
  // the response echo then seeds this state.
  const [expansion, setExpansion] = useState<{
    key: string;
    ids: string[];
    collapsed: string[];
  }>({ key: "", ids: [], collapsed: [] });
  const expandedIds = useMemo(
    () => (view && expansion.key === view.key ? expansion.ids : null),
    [view, expansion],
  );
  const collapsedIds = useMemo(
    () => (view && expansion.key === view.key ? expansion.collapsed : null),
    [view, expansion],
  );

  // Dynamic-view animation: null shows every step; otherwise steps beyond
  // the current one are dimmed and the current one is highlighted.
  const [animStep, setAnimStep] = useState<number | null>(null);
  const [playing, setPlaying] = useState(false);

  useEffect(() => {
    setAnimStep(null);
    setPlaying(false);
  }, [view?.key]);

  const isDynamic = view?.type === "dynamic";
  const maxStep = useMemo(
    () =>
      edges.reduce((max, edge) => {
        const order = (edge.data as { order?: number } | undefined)?.order;
        return order !== undefined && order > max ? order : max;
      }, 0),
    [edges],
  );

  useEffect(() => {
    if (!playing) return;
    const timer = window.setInterval(() => {
      setAnimStep((step) => {
        const next = (step ?? 0) + 1;
        if (next >= maxStep) setPlaying(false);
        return Math.min(next, maxStep);
      });
    }, 1400);
    return () => window.clearInterval(timer);
  }, [playing, maxStep]);

  const handleHoverToggle = useCallback(() => {
    setHoverEmphasis((enabled) => {
      const next = !enabled;
      window.localStorage.setItem(
        HOVER_EMPHASIS_STORAGE_KEY,
        next ? "on" : "off",
      );
      if (!next) setHoveredEdgeId(null);
      return next;
    });
  }, []);

  const handleAnimateToggle = useCallback(() => {
    setAnimateEdges((enabled) => {
      const next = !enabled;
      window.localStorage.setItem(
        ANIMATE_EDGES_STORAGE_KEY,
        next ? "on" : "off",
      );
      return next;
    });
  }, []);

  const handleSnapToggle = useCallback(() => {
    setSnapToGrid((enabled) => {
      const next = !enabled;
      window.localStorage.setItem(SNAP_TO_GRID_STORAGE_KEY, next ? "on" : "off");
      return next;
    });
  }, []);

  const handleDetailsToggle = useCallback(() => {
    setDetailsOpen((open) => {
      const next = !open;
      window.localStorage.setItem(DETAILS_STORAGE_KEY, next ? "open" : "closed");
      return next;
    });
    setDetailsHint(false);
  }, []);

  const loadImpact = details?.loadImpact;
  // A failure leaves whatever was shown; the card says it could not.
  const [impactFailed, setImpactFailed] = useState(false);
  const handleShowImpact = useCallback(
    (elementId: string) => {
      if (!loadImpact) return;
      setImpactFailed(false);
      loadImpact(elementId)
        .then((result) => {
          setPerspective(null);
          setImpact(result);
        })
        .catch(() => setImpactFailed(true));
    },
    [loadImpact],
  );
  const handleClearImpact = useCallback(() => setImpact(null), []);

  // The answer is the model's: a reload can change it, or remove the
  // element altogether, which ends the overlay rather than leaving it
  // describing something that is gone.
  const impactIdRef = useRef<string | null>(null);
  impactIdRef.current = impact?.element.id ?? null;
  useEffect(() => {
    const id = impactIdRef.current;
    if (!id || !loadImpact) return;
    let cancelled = false;
    loadImpact(id)
      .then((result) => {
        if (!cancelled) setImpact(result);
      })
      .catch(() => {
        if (!cancelled) setImpact(null);
      });
    return () => {
      cancelled = true;
    };
  }, [workspace, loadImpact]);

  /** Select one node on the canvas, as clicking it would. */
  const selectOnly = useCallback(
    (id: string) => {
      setNodes((current) => current.map((n) => ({ ...n, selected: n.id === id })));
      setEdges((current) => current.map((e) => ({ ...e, selected: false })));
    },
    [setNodes, setEdges],
  );

  /** A node's properties badge (PP-207): select it, and show the card. */
  const handleShowDetails = useCallback(
    (id: string) => {
      selectOnly(id);
      setDetailsOpen(true);
      window.localStorage.setItem(DETAILS_STORAGE_KEY, "open");
      setDetailsHint(false);
    },
    [selectOnly],
  );
  // Only where there is a card to show.
  const showDetails = details ? handleShowDetails : undefined;

  /** A colour being picked in the card, painted before it is written
      (PP-231). The reload that follows the edit replaces it with what the
      DSL now says; an edit left unsaved in the editor keeps it until then.
      A box's preview is held apart from the nodes, one per property, and
      laid over them as they are drawn: written into the nodes, the next
      frame of an expand tween or any rebuild of them wiped it. A line's
      preview is held the same way (PP-253): written into the edges, a
      reload that landed while the picker was open replaced it. */
  const [boxPreviews, setBoxPreviews] = useState<ReadonlyMap<string, StylePreview>>(new Map());
  const [linePreviews, setLinePreviews] = useState<ReadonlyMap<string, StylePreview>>(
    new Map(),
  );
  useEffect(() => {
    setBoxPreviews(new Map());
    setLinePreviews(new Map());
  }, [payload]);
  const handleStylePreview = useCallback((preview: StylePreview) => {
    // `null` ends a preview: each box or line gets back what the payload drew.
    const update = (was: ReadonlyMap<string, StylePreview>) => {
      const next = new Map(was);
      if (preview.value === null) next.delete(preview.property);
      else next.set(preview.property, preview);
      return next;
    };
    if (preview.kind === "element") setBoxPreviews(update);
    else setLinePreviews(update);
  }, []);
  /** A logo being picked (PP-238), painted on the title before it is
      written; `null` puts back what the payload drew. Held apart from the
      nodes and laid over the title as they are drawn, so a rebuild of the
      nodes while picking cannot wipe it (PP-252). */
  const [logoPreview, setLogoPreview] = useState<WorkspaceLogo | null>(null);
  const handleLogoPreview = useCallback((logo: WorkspaceLogo | null) => setLogoPreview(logo), []);
  // A logo written arrives as a new payload logo, which ends the preview;
  // a reload that leaves the logo as it was does not.
  const payloadLogo = payload?.workspaceIcon;
  useEffect(() => setLogoPreview(null), [payloadLogo, view?.key]);
  // A click on the title's logo opens the picker in the card; a card that
  // was closed opens for it and closes again after (PP-238).
  const [logoPickRequest, setLogoPickRequest] = useState(0);
  const logoOpenedCard = useRef(false);
  const handleTitleLogo = useCallback(() => {
    if (!detailsOpen) {
      logoOpenedCard.current = true;
      setDetailsOpen(true);
    }
    setDetailsHint(false);
    setLogoPickRequest((n) => n + 1);
  }, [detailsOpen]);
  const handleLogoPickClosed = useCallback(() => {
    if (logoOpenedCard.current) setDetailsOpen(false);
    logoOpenedCard.current = false;
  }, []);

  const onEditStyle = details?.onEditStyle;
  const elementScope = details?.elementStyleEditable ?? true;
  const styleEditing = useMemo(
    () =>
      onEditStyle
        ? { onEdit: onEditStyle, onPreview: handleStylePreview, elementScope }
        : undefined,
    [onEditStyle, handleStylePreview, elementScope],
  );

  const titleText = nodes.find((n) => n.id === TITLE_NODE_ID)?.data.title ?? "";
  const workspaceDetails = useMemo(
    () => ({
      title: titleText,
      onPreview: handleLogoPreview,
      pickRequest: logoPickRequest,
      onPickClosed: handleLogoPickClosed,
    }),
    [titleText, handleLogoPreview, logoPickRequest, handleLogoPickClosed],
  );

  const handleInteraction = useCallback((mode: Interaction) => {
    setInteraction(mode);
    window.localStorage.setItem(INTERACTION_STORAGE_KEY, mode);
  }, []);

  /** `v` flips between the two modes without leaving the diagram. */
  const handleInteractionToggle = useCallback(() => {
    setInteraction((mode) => {
      const next = mode === "pan" ? "select" : "pan";
      window.localStorage.setItem(INTERACTION_STORAGE_KEY, next);
      return next;
    });
  }, []);

  const handleToggleExpand = useCallback(
    (id: string, expand: boolean) => {
      if (!view) return;
      const sameView = expansion.key === view.key;
      const ids = sameView ? expansion.ids : [];
      const collapsed = sameView ? expansion.collapsed : [];
      // Group stand-ins share the toggle: "expand" un-collapses the group,
      // "collapse" adds it to the collapsed set.
      const isGroup = id.startsWith(GROUP_NODE_PREFIX);
      const nextIds = isGroup
        ? ids
        : expand
          ? [...ids, id]
          : ids.filter((x) => x !== id);
      const nextCollapsed = isGroup
        ? expand
          ? collapsed.filter((x) => x !== id)
          : [...collapsed, id]
        : collapsed;
      setExpansion({ key: view.key, ids: nextIds, collapsed: nextCollapsed });
      // Fire-and-forget: the refetch sends the lists explicitly, so the UI
      // never waits on persistence (and survives it failing).
      void Promise.resolve(
        saveExpansion(view.key, nextIds, nextCollapsed),
      ).catch(() => undefined);
    },
    [view, expansion, saveExpansion],
  );

  // Autosave the whole layout when a drag or resize finishes. Positions
  // are stored absolute so they survive changes in nesting; boundary
  // dimensions are stored alongside. The ref keeps the resize callback
  // (captured in node data) reading fresh state.
  const nodesRef = useRef<Node[]>(nodes);
  nodesRef.current = nodes;
  const edgesRef = useRef<Edge[]>(edges);
  edgesRef.current = edges;
  const edgeStyleRef = useRef<EdgeStyle>(edgeStyle);
  edgeStyleRef.current = edgeStyle;
  // The boxes the view's ELK routes were drawn round, by view (PP-278):
  // a save that finds an end moved drops that line's route.
  const routeFrameRef = useRef<{ key: string; boxes: Map<string, string> }>({
    key: "",
    boxes: new Map(),
  });
  const rfRef = useRef<ReactFlowInstance | null>(null);
  // The top-left column's height (PP-206): on a canvas too narrow for the
  // details card beside it, the card goes under it instead, and CSS needs
  // the number. A callback ref, because the column mounts with the canvas.
  const [controlsHeight, setControlsHeight] = useState(0);
  const controlsObserver = useRef<ResizeObserver | null>(null);
  const controlsRef = useCallback((element: HTMLDivElement | null) => {
    controlsObserver.current?.disconnect();
    controlsObserver.current = null;
    if (!element) return;
    const observer = new ResizeObserver(() => setControlsHeight(element.offsetHeight));
    observer.observe(element);
    controlsObserver.current = observer;
  }, []);
  const animationRef = useRef(0);
  // Which view the nodes currently on screen belong to; same-view updates
  // (expand/collapse, live reload) animate, view switches jump.
  const shownViewRef = useRef<string | null>(null);
  // Chrome (title/legend) the user has dragged in this view. Only these
  // persist to the sidecar — undragged chrome keeps following the computed
  // placement as the diagram changes shape. Seeded from the payload so a
  // node-drag save cannot drop positions restored from disk.
  const dragStartRef = useRef<{ id: string; x: number; y: number } | null>(null);
  const movedChromeRef = useRef<{ key: string; ids: Set<string> }>({
    key: "",
    ids: new Set(),
  });

  useEffect(() => () => cancelAnimationFrame(animationRef.current), []);

  /**
   * Replace the graph with `next`, tweening nodes that survive the change
   * from their old geometry to the new one. Entering nodes (and nodes
   * whose parent changed, where relative coordinates are incomparable)
   * fade in instead. Boundary width/height interpolate alongside, so an
   * expansion visibly grows out of the collapsed element.
   */
  const animateToNodes = useCallback(
    (next: Node[]) => {
      cancelAnimationFrame(animationRef.current);
      const prevById = new Map(nodesRef.current.map((n) => [n.id, n]));
      const tweens = new Map<string, Tween>();

      const prepared = next.map((n) => {
        const before = prevById.get(n.id);
        const sameParent =
          before !== undefined &&
          (before.parentNode ?? null) === (n.parentNode ?? null);
        if (!before || !sameParent) {
          const entering = ["node-enter", n.className]
            .filter(Boolean)
            .join(" ");
          return { ...n, className: entering };
        }
        const toWidth = Number(n.style?.width) || undefined;
        const toHeight = Number(n.style?.height) || undefined;
        const fromWidth =
          before.width ?? (Number(before.style?.width) || undefined);
        const fromHeight =
          before.height ?? (Number(before.style?.height) || undefined);
        tweens.set(n.id, {
          from: before.position,
          to: n.position,
          fromWidth,
          fromHeight,
          toWidth,
          toHeight,
        });
        return n;
      });

      const start = performance.now();
      const step = (now: number) => {
        const t = Math.min(1, (now - start) / TWEEN_MS);
        const k = easeInOutCubic(t);
        // Each frame keeps what the canvas holds of a node: the size React
        // Flow measured (handed over without it, a node is hidden, lines
        // and all, until measured again: the tween blinked on every other
        // frame) and whether it is selected (a click during the tween was
        // otherwise undone by the next frame).
        setNodes((current) => {
          const shown = new Map(current.map((n) => [n.id, n]));
          return prepared.map((fresh) => {
            const was = shown.get(fresh.id);
            const n = was
              ? {
                  ...fresh,
                  selected: was.selected,
                  ...(was.width && was.height ? { width: was.width, height: was.height } : {}),
                }
              : fresh;
            const tween = tweens.get(n.id);
            if (!tween) return n;
            const frame: Node = {
              ...n,
              position: {
                x: tween.from.x + (tween.to.x - tween.from.x) * k,
                y: tween.from.y + (tween.to.y - tween.from.y) * k,
              },
            };
            if (
              tween.toWidth !== undefined &&
              tween.toHeight !== undefined &&
              tween.fromWidth !== undefined &&
              tween.fromHeight !== undefined
            ) {
              frame.style = {
                ...n.style,
                width:
                  tween.fromWidth + (tween.toWidth - tween.fromWidth) * k,
                height:
                  tween.fromHeight + (tween.toHeight - tween.fromHeight) * k,
              };
            }
            return frame;
          });
        });
        if (t < 1) {
          animationRef.current = requestAnimationFrame(step);
        }
      };
      animationRef.current = requestAnimationFrame(step);
    },
    [setNodes],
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
    const current = nodeOverride ?? nodesRef.current;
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
    ],
  );

  // The choice is the view's, saved in the layout sidecar so `c4 render`
  // draws it too (PP-222), and this browser's default for views with none.
  //
  // Choosing a different style is also choosing it over ELK's lines: their
  // routes go (PP-278), and those lines are drawn in the style. A route
  // made by hand stays, as it always has.
  const handleEdgeStyle = useCallback(
    (style: EdgeStyle) => {
      const changed = style !== edgeStyleRef.current;
      setEdgeStyle(style);
      window.localStorage.setItem(EDGE_STYLE_STORAGE_KEY, style);
      const current = edgesRef.current;
      const lines = changed
        ? current.map((edge) =>
            (edge.data as FloatingEdgeData | undefined)?.routing === "elk"
              ? { ...edge, data: withoutLayoutRoute(edge.data as FloatingEdgeData) }
              : edge,
          )
        : current;
      const dropped = lines.some((edge, i) => edge !== current[i]);
      if (dropped) {
        edgesRef.current = lines;
        setEdges(lines);
      }
      if (!view) return;
      // One write after the other: each rewrites the whole sidecar.
      const saved = saveLineStyle
        ? Promise.resolve(saveLineStyle(view.key, style)).catch(() => undefined)
        : Promise.resolve();
      if (dropped) void saved.then(() => saveCurrentLayout(lines));
    },
    [view, saveLineStyle, saveCurrentLayout, setEdges],
  );

  /**
   * Apply absolute-coordinate moves back onto the nodes.
   *
   * Nodes inside a boundary are positioned relative to their parent, so a
   * move computed in absolute space has to have the parent's absolute
   * origin subtracted again — the same conversion absolutePositions does
   * in the other direction. Getting this wrong lines elements up inside
   * their own boundaries while leaving them visually scattered.
   */
  const applyMoves = useCallback(
    (moves: Moves) => {
      if (Object.keys(moves).length === 0) return;
      const current = nodesRef.current;
      const byId = new Map(current.map((n) => [n.id, n]));
      const originOf = (node: Node): { x: number; y: number } => {
        let x = 0;
        let y = 0;
        let parent = node.parentNode ? byId.get(node.parentNode) : undefined;
        while (parent) {
          x += parent.position.x;
          y += parent.position.y;
          parent = parent.parentNode ? byId.get(parent.parentNode) : undefined;
        }
        return { x, y };
      };
      const updated = current.map((node) => {
        const move = moves[node.id];
        if (!move) return node;
        const origin = originOf(node);
        return {
          ...node,
          position: { x: move.x - origin.x, y: move.y - origin.y },
        };
      });
      nodesRef.current = updated;
      setNodes(updated);
      saveCurrentLayout();
    },
    [setNodes, saveCurrentLayout],
  );

  /** Selected nodes as absolute boxes, which is what the geometry wants. */
  const selectedBoxes = useCallback((): Box[] => {
    const current = nodesRef.current;
    const byId = new Map(current.map((n) => [n.id, n]));
    const absolute = (node: Node): { x: number; y: number } => {
      let x = node.position.x;
      let y = node.position.y;
      let parent = node.parentNode ? byId.get(node.parentNode) : undefined;
      while (parent) {
        x += parent.position.x;
        y += parent.position.y;
        parent = parent.parentNode ? byId.get(parent.parentNode) : undefined;
      }
      return { x, y };
    };
    return current
      .filter((node) => node.selected)
      .map((node) => {
        const { x, y } = absolute(node);
        return {
          id: node.id,
          x,
          y,
          width: node.width ?? Number(node.style?.width ?? 200),
          height: node.height ?? Number(node.style?.height ?? 110),
        };
      });
  }, []);

  const handleAlign = useCallback(
    (mode: AlignMode) => applyMoves(align(selectedBoxes(), mode)),
    [applyMoves, selectedBoxes],
  );

  const handleDistribute = useCallback(
    (mode: DistributeMode) => applyMoves(distribute(selectedBoxes(), mode)),
    [applyMoves, selectedBoxes],
  );

  // Arrow keys nudge the selection: 1px for placement, 10px with Shift to
  // cover ground. Modifier-free arrows would otherwise do nothing at all,
  // so there is no gesture to conflict with.
  useEffect(() => {
    const handler = (event: KeyboardEvent) => {
      const deltas: Record<string, [number, number]> = {
        ArrowLeft: [-1, 0],
        ArrowRight: [1, 0],
        ArrowUp: [0, -1],
        ArrowDown: [0, 1],
      };
      const delta = deltas[event.key];
      if (!delta || event.metaKey || event.ctrlKey || event.altKey) return;
      if (isTypingTarget(event.target)) return;
      const boxes = selectedBoxes();
      if (boxes.length === 0) return;
      event.preventDefault();
      const step = event.shiftKey ? 10 : 1;
      applyMoves(nudge(boxes, delta[0] * step, delta[1] * step));
    };
    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, [selectedBoxes, applyMoves]);


  /** Move one edge's label, then persist on drag end. */
  const handleLabelDrag = useCallback(
    (edgeId: string, dx: number, dy: number) => {
      const updated = edgesRef.current.map((edge) =>
        edge.id === edgeId
          ? { ...edge, data: { ...edge.data, labelOffset: [dx, dy] } }
          : edge,
      );
      edgesRef.current = updated;
      setEdges(updated);
    },
    [setEdges],
  );

  const handleLabelDragEnd = useCallback(() => {
    saveCurrentLayout(edgesRef.current);
  }, [saveCurrentLayout]);

  /** Replace one edge's bend points, then persist the whole layout. */
  const updateWaypoints = useCallback(
    (edgeId: string, next: [number, number][]) => {
      // Clearing the bends is a full reset: a re-routed edge goes back to
      // following the selected line style.
      const updated = edgesRef.current.map((edge) =>
        edge.id === edgeId
          ? {
              ...edge,
              data: {
                ...edge.data,
                waypoints: next,
                ...(next.length === 0
                  ? { routing: undefined, sides: undefined }
                  : {}),
              },
            }
          : edge,
      );
      edgesRef.current = updated;
      setEdges(updated);
      saveCurrentLayout(updated);
    },
    [setEdges, saveCurrentLayout],
  );

  const handleWaypointDrag = useCallback(
    (edgeId: string, index: number, x: number, y: number) => {
      setEdges((current) =>
        current.map((edge) => {
          if (edge.id !== edgeId) return edge;
          const points = [
            ...(((edge.data as FloatingEdgeData).waypoints ?? []) as [
              number,
              number,
            ][]),
          ];
          points[index] = [x, y];
          return { ...edge, data: { ...edge.data, waypoints: points } };
        }),
      );
    },
    [setEdges],
  );

  /**
   * A segment of an orthogonal route was dragged: store the route's new
   * corners and mark the edge re-routed, so it stays orthogonal in every
   * line style and in `c4 render` (PP-196). Saved when the drag ends.
   */
  const handleSegmentDrag = useCallback(
    (edgeId: string, bends: [number, number][]) => {
      setEdges((current) =>
        current.map((edge) =>
          edge.id === edgeId
            ? {
                ...edge,
                data: {
                  ...edge.data,
                  waypoints: bends,
                  routing: "orthogonal" as const,
                },
              }
            : edge,
        ),
      );
    },
    [setEdges],
  );

  /**
   * An end of an orthogonal route was dragged onto a side of its node:
   * pin it there (PP-201). Like a segment drag, this re-routes the edge,
   * and it is saved when the drag ends.
   */
  const handleSideDrag = useCallback(
    (edgeId: string, end: keyof Pins, side: Side) => {
      setEdges((current) =>
        current.map((edge) => {
          if (edge.id !== edgeId) return edge;
          const data = edge.data as FloatingEdgeData;
          return {
            ...edge,
            data: {
              ...data,
              sides: { ...data.sides, [end]: side },
              routing: "orthogonal" as const,
            },
          };
        }),
      );
    },
    [setEdges],
  );

  /** Whether an edge is drawn orthogonally, so its route can be edited. */
  const isOrthogonal = useCallback(
    (edge: Edge | undefined) =>
      (edge?.data as FloatingEdgeData | undefined)?.routing !== undefined ||
      (edge?.data as FloatingEdgeData | undefined)?.styleRouting === "orthogonal" ||
      edgeStyle === "step" ||
      edgeStyle === "smoothstep",
    [edgeStyle],
  );

  /**
   * The route an orthogonal edge is drawn along — the same call the edge
   * component makes, from the same data, so a step added here lands on
   * the line the person clicked.
   */
  const routeOf = useCallback((edge: Edge): Pt[] | null => {
    const rf = rfRef.current;
    const source = rf?.getNode(edge.source);
    const target = rf?.getNode(edge.target);
    if (!source?.width || !target?.width) return null;
    const rect = (node: Node): Rect => ({
      x: node.positionAbsolute?.x ?? 0,
      y: node.positionAbsolute?.y ?? 0,
      width: node.width ?? 0,
      height: node.height ?? 0,
    });
    const data = edge.data as FloatingEdgeData | undefined;
    return orthogonalRoute(
      rect(source),
      rect(target),
      data?.waypoints ?? [],
      data?.curveOffset ?? 0,
      data?.sides ?? {},
    );
  }, []);

  /**
   * Split the run of an orthogonal route nearest `at` into a step
   * (PP-201), and save. Returns false where no step can go — a run that
   * is only a pinned side's stub.
   */
  const addStep = useCallback(
    (edgeId: string, at: Pt): boolean => {
      const edge = edgesRef.current.find((e) => e.id === edgeId);
      const route = edge && routeOf(edge);
      if (!edge || !route) return false;
      const index = nearestRun(route, at);
      const run = segmentRuns(route)[index];
      if (!run) return false;
      const bends = insertStep(
        route,
        run,
        run.axis === "h" ? at.x : at.y,
        (edge.data as FloatingEdgeData | undefined)?.sides ?? {},
      );
      if (!bends) return false;
      const updated = edgesRef.current.map((e) =>
        e.id === edgeId
          ? {
              ...e,
              data: { ...e.data, waypoints: bends, routing: "orthogonal" as const },
            }
          : e,
      );
      edgesRef.current = updated;
      setEdges(updated);
      saveCurrentLayout(updated);
      return true;
    },
    [routeOf, setEdges, saveCurrentLayout],
  );

  /**
   * Double-click on an orthogonal line adds a step there (PP-201). React
   * Flow does not zoom on a double-click that lands on an edge, so there
   * is nothing to stop; `route-steps.spec.ts` checks the viewport stays.
   */
  const handleEdgeDoubleClick = useCallback(
    (event: ReactMouseEvent, edge: Edge) => {
      if (!isOrthogonal(edge) || !rfRef.current) return;
      addStep(
        edge.id,
        rfRef.current.screenToFlowPosition({ x: event.clientX, y: event.clientY }),
      );
    },
    [isOrthogonal, addStep],
  );

  /** Right-click on a relationship, or on one of its bend points. */
  const handleEdgeContextMenu = useCallback(
    (event: ReactMouseEvent, edge: Edge) => {
      event.preventDefault();
      const target = event.target as HTMLElement;
      const handle = target.closest<HTMLElement>(".edge-waypoint");
      const flow = rfRef.current?.screenToFlowPosition({
        x: event.clientX,
        y: event.clientY,
      }) ?? { x: 0, y: 0 };
      setEdgeMenu({
        x: event.clientX,
        y: event.clientY,
        edgeId: edge.id,
        waypointIndex: handle
          ? Number(handle.dataset.waypointIndex)
          : undefined,
        flowX: Math.round(flow.x),
        flowY: Math.round(flow.y),
      });
    },
    [],
  );

  /**
   * Menu entries for the open menu. A new bend point is inserted at the
   * segment nearest the click rather than appended, so bends stay in the
   * order the line visits them.
   */
  const edgeMenuActions = useMemo((): MenuAction[] => {
    if (!edgeMenu) return [];
    const edge = edgesRef.current.find((e) => e.id === edgeMenu.edgeId);
    const points = ((edge?.data as FloatingEdgeData | undefined)?.waypoints ??
      []) as [number, number][];
    const actions: MenuAction[] = [];

    // An orthogonal route is shaped by dragging its segments and ends, not
    // by placing bend points: the menu offers a new step, and the way back.
    if (isOrthogonal(edge)) {
      actions.push({
        label: "Add step here",
        onSelect: () => {
          addStep(edgeMenu.edgeId, { x: edgeMenu.flowX, y: edgeMenu.flowY });
        },
      });
      const sides = (edge?.data as FloatingEdgeData | undefined)?.sides;
      if (points.length > 0 || sides?.source || sides?.target) {
        actions.push({
          label: "Reset route",
          destructive: true,
          onSelect: () => updateWaypoints(edgeMenu.edgeId, []),
        });
      }
      return actions;
    }

    if (edgeMenu.waypointIndex === undefined) {
      actions.push({
        label: "Add bend point here",
        onSelect: () => {
          const next: [number, number][] = [...points];
          // Endpoints are needed to tell "before the bend" from "after"
          // it, so the insertion is measured against the real segments.
          const absolute = absolutePositions(nodesRef.current);
          const byId = new Map(nodesRef.current.map((n) => [n.id, n]));
          const centreOf = (id: string): [number, number] => {
            const at = absolute[id] ?? [0, 0];
            const node = byId.get(id);
            return [
              at[0] + (node?.width ?? 0) / 2,
              at[1] + (node?.height ?? 0) / 2,
            ];
          };
          next.splice(
            insertionIndex(
              centreOf(edge?.source ?? ""),
              centreOf(edge?.target ?? ""),
              points,
              edgeMenu.flowX,
              edgeMenu.flowY,
            ),
            0,
            [edgeMenu.flowX, edgeMenu.flowY],
          );
          updateWaypoints(edgeMenu.edgeId, next);
        },
      });
    } else {
      actions.push({
        label: "Remove bend point",
        destructive: true,
        onSelect: () =>
          updateWaypoints(
            edgeMenu.edgeId,
            points.filter((_, i) => i !== edgeMenu.waypointIndex),
          ),
      });
    }
    if (points.length > 0) {
      actions.push({
        label: "Straighten relationship",
        destructive: true,
        onSelect: () => updateWaypoints(edgeMenu.edgeId, []),
      });
    }
    return actions;
  }, [edgeMenu, updateWaypoints, isOrthogonal, addStep]);

  const handleWaypointMenu = useCallback(
    (edgeId: string, index: number, clientX: number, clientY: number) => {
      setEdgeMenu({
        x: clientX,
        y: clientY,
        edgeId,
        waypointIndex: index,
        flowX: 0,
        flowY: 0,
      });
    },
    [],
  );

  const handleWaypointDragEnd = useCallback(() => {
    saveCurrentLayout(edgesRef.current);
  }, [saveCurrentLayout]);

  const handleResetLayout = useCallback(
    (engine?: LayoutEngine) => {
      if (!view) return;
      resetLayout(view.key)
        .then(() => {
          setLayoutState("idle");
          setEngineOverride(engine ? { key: view.key, engine } : null);
          setLayoutEpoch((epoch) => epoch + 1);
        })
        .catch(() => setLayoutState("failed"));
    },
    [view, resetLayout],
  );

  const flushLayout = useCallback(
    () => saveCurrentLayout(edgesRef.current),
    [saveCurrentLayout],
  );

  // A named layout is now the working one on disk. Forgetting the
  // expansion state makes the refetch omit it, so the server serves the
  // snapshot's — the same path a view takes the first time it opens.
  const handleLayoutApplied = useCallback(() => {
    setExpansion({ key: "", ids: [], collapsed: [] });
    setLayoutEpoch((epoch) => epoch + 1);
  }, []);

  /** The shown perspective on some data, with any live value applied. */
  const shownPerspective = useCallback(
    (data: { perspectives?: GPerspective[] } | undefined, name: string) => {
      const found = findPerspective(data, name);
      return found && withLiveValue(found, liveValues);
    },
    [liveValues],
  );

  // Which relationships march, as a string so the edge memo below only
  // reruns when the set changes — node positions change on every drag
  // frame, and rebuilding every edge then would be wasted work.
  const marchingKey = useMemo(
    () =>
      animateEdges
        ? [...marchingEdgeIds(nodes, edges, hoveredNodeId)].sort().join("\n")
        : "",
    [animateEdges, nodes, edges, hoveredNodeId],
  );

  // The impact perspective added where it applies; the nodes and edges
  // themselves while there is no impact to show.
  // The card's previews on lines, laid over what the payload drew: the
  // previewed property over the line's own paint (PP-253).
  const previewedEdges = useMemo(() => {
    if (linePreviews.size === 0) return edges;
    const drawn = new Map((payload?.edges ?? []).map((e) => [e.id, e]));
    return edges.map((edge) => {
      let fields: { color?: string; lineStyle?: string } | null = null;
      for (const preview of linePreviews.values()) {
        if (!preview.ids.includes(edge.id) || preview.value === null) continue;
        fields = {
          ...(fields ?? {}),
          ...(preview.property === "color"
            ? { color: preview.value }
            : { lineStyle: preview.value }),
        };
      }
      return fields ? { ...edge, ...edgePaint({ ...drawn.get(edge.id), ...fields }) } : edge;
    });
  }, [edges, linePreviews, payload]);

  const overlaid = useMemo(
    () =>
      impactMap
        ? withImpact(nodes, previewedEdges, impactMap)
        : { nodes, edges: previewedEdges },
    [impactMap, nodes, previewedEdges],
  );

  // Routing is presentation-only, so it is applied on the way into React
  // Flow rather than baked into the edge state.
  const styledEdges = useMemo(() => {
    const activeHover = hoverEmphasis ? hoveredEdgeId : null;
    const marching = new Set(marchingKey ? marchingKey.split("\n") : []);
    return overlaid.edges.map((edge) => {
      const order = (edge.data as { order?: number } | undefined)?.order;
      const animState =
        isDynamic && animStep !== null && order !== undefined
          ? order === animStep
            ? ("active" as const)
            : order < animStep
              ? ("past" as const)
              : ("future" as const)
          : undefined;
      const hovered = edge.id === activeHover;
      const shown =
        overlay !== null ? shownPerspective(edge.data, overlay) : undefined;
      // A relationship `Perspective:` style recolours the line and its
      // arrowhead together, as a relationship style does.
      const recolour =
        shown?.color && !hovered
          ? {
              style: { ...edge.style, stroke: shown.color },
              markerEnd: {
                ...(edge.markerEnd as object),
                color: shown.color,
              } as Edge["markerEnd"],
            }
          : {};
      const marches = marching.has(edge.id);
      const painted = { ...edge, ...recolour };
      return {
        ...painted,
        ...(marches
          ? {
              className: "edge--marching",
              style: marchingStyle(painted.style as Record<string, unknown>),
            }
          : {}),
        // The marker swap is what lights the arrowhead up with the path:
        // markers keep their colour from edge definition, not from hover
        // styling, so the hovered edge gets the highlighted marker def.
        ...(hovered ? { zIndex: 1000, markerEnd: EDGE_HOVER_MARKER } : {}),
        data: {
          ...edge.data,
          pathStyle: edgeStyle,
          animState,
          hoverState: hovered ? ("hovered" as const) : undefined,
          dimmed: overlay !== null && !shown,
          perspective: shown,
          onHoverChange: hoverEmphasis ? setHoveredEdgeId : undefined,
          onWaypointDrag: handleWaypointDrag,
          onLabelDrag: handleLabelDrag,
          onLabelDragEnd: handleLabelDragEnd,
          onWaypointDragEnd: handleWaypointDragEnd,
          onWaypointMenu: handleWaypointMenu,
          onSegmentDrag: handleSegmentDrag,
          onSegmentDragEnd: handleWaypointDragEnd,
          onSideDrag: handleSideDrag,
          snapGrid: snapToGrid ? SNAP_GRID[0] : undefined,
        },
      };
    });
  }, [
    overlaid.edges,
    edgeStyle,
    isDynamic,
    animStep,
    hoverEmphasis,
    hoveredEdgeId,
    marchingKey,
    overlay,
    shownPerspective,
    handleWaypointDrag,
    handleWaypointDragEnd,
    handleWaypointMenu,
    handleSegmentDrag,
    handleSideDrag,
    snapToGrid,
  ]);

  // A node joins the animation at its earliest step; before that it dims.
  const firstStepByNode = useMemo(() => {
    const first = new Map<string, number>();
    for (const edge of edges) {
      const order = (edge.data as { order?: number } | undefined)?.order;
      if (order === undefined) continue;
      for (const id of [edge.source, edge.target]) {
        const known = first.get(id);
        if (known === undefined || order < known) first.set(id, order);
      }
    }
    return first;
  }, [edges]);

  // Rebuilt from what the diagram is showing, so the legend and the paint
  // cannot disagree. Null while no perspective is shown, which leaves the
  // server's style rows in place.
  const perspectiveLegend = useMemo(
    () =>
      overlay === null
        ? null
        : perspectiveLegendEntries(
            overlaid.nodes,
            overlaid.edges,
            overlay,
            liveValues,
            overlay === IMPACT ? IMPACT_FADED : undefined,
          ),
    [overlaid, overlay, liveValues],
  );

  // Poll while a perspective with URLs is shown. One request covers the
  // whole workspace, and the interval is upstream's default.
  useEffect(() => {
    if (activePerspective === null || !loadPerspectiveValues) return;
    const hasUrl =
      nodes.some((node) =>
        node.data.perspectives?.some(
          (p: GPerspective) => p.name === activePerspective && p.url,
        ),
      ) ||
      edges.some((edge) =>
        (edge.data as { perspectives?: GPerspective[] } | undefined)
          ?.perspectives?.some((p) => p.name === activePerspective && p.url),
      );
    if (!hasUrl) return;

    let cancelled = false;
    const read = () => {
      loadPerspectiveValues(activePerspective)
        .then((values) => {
          if (!cancelled) setLiveValues(values);
        })
        // A refresh that fails leaves the previous values on screen; the
        // next tick tries again. The server already turns an unreachable
        // host into a value, so this is the route itself being gone.
        .catch(() => undefined);
    };
    read();
    const timer = window.setInterval(read, PERSPECTIVE_REFRESH_MS);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, [activePerspective, loadPerspectiveValues, nodes, edges]);

  // Values belong to the perspective they were read for.
  useEffect(() => {
    setLiveValues({});
  }, [activePerspective]);

  const restyledNodes = useMemo(() => {
    const animating = isDynamic && animStep !== null;
    if (!animating && overlay === null) return nodes;
    // Upstream fades the boundaries too once anything is faded, so the
    // eye is left on what carries the perspective.
    const anyFaded =
      overlay !== null &&
      overlaid.nodes.some(
        (node) => node.type === "element" && !findPerspective(node.data, overlay),
      );
    return overlaid.nodes.map((node) => {
      const classes: string[] = [];
      if (animating) {
        const firstStep = firstStepByNode.get(node.id);
        if (firstStep !== undefined && firstStep > animStep) {
          classes.push("anim-future");
        }
      }
      let data = node.data;
      if (overlay !== null && isChromeNode(node.id)) {
        // The legend explains styles; under a perspective the diagram is
        // painted by perspective, so the rows are replaced rather than
        // left saying something the colours no longer mean (PP-176).
        if (node.data.kind === "legend") {
          data = { ...node.data, entries: perspectiveLegend ?? [] };
        }
      } else if (overlay !== null) {
        const shown =
          node.type === "element" ? shownPerspective(node.data, overlay) : undefined;
        if (shown) {
          data = {
            ...node.data,
            color: shown.background ?? node.data.color,
            textColor: shown.textColor ?? node.data.textColor,
            stroke: shown.stroke ?? node.data.stroke,
            perspective: shown,
          };
        } else if (node.type === "element" || anyFaded) {
          classes.push("perspective-faded");
        }
      }
      return {
        ...node,
        data,
        className: classes.length > 0 ? classes.join(" ") : undefined,
      };
    });
  }, [
    nodes,
    overlaid,
    isDynamic,
    animStep,
    firstStepByNode,
    overlay,
    perspectiveLegend,
    shownPerspective,
  ]);
  // The title's logo opens the logo picker, where the logo can be written.
  const pickLogo = styleEditing && details ? handleTitleLogo : undefined;
  // The card's previews on boxes, laid over what the payload drew.
  const previewedNodes = useMemo(() => {
    if (boxPreviews.size === 0) return restyledNodes;
    const drawn = new Map((payload?.nodes ?? []).map((n) => [n.id, n.data]));
    return restyledNodes.map((node) => {
      let data = node.data;
      for (const preview of boxPreviews.values()) {
        if (!preview.ids.includes(node.id) || preview.value === null) continue;
        data = { ...data, ...previewFields(preview.property, preview.value, preview.tint, drawn.get(node.id)) };
      }
      return data === node.data ? node : { ...node, data };
    });
  }, [restyledNodes, boxPreviews, payload]);
  const styledNodes = useMemo(
    () =>
      pickLogo || logoPreview
        ? previewedNodes.map((node) =>
            node.id === TITLE_NODE_ID
              ? {
                  ...node,
                  data: {
                    ...node.data,
                    ...(pickLogo ? { onLogo: pickLogo } : {}),
                    ...(logoPreview ? { logo: logoPreview } : {}),
                  },
                }
              : node,
          )
        : previewedNodes,
    [previewedNodes, pickLogo, logoPreview],
  );

  // Model-check findings by element (PP-282), put on the nodes here rather
  // than in the graph load, so a new check result never refetches a view.
  const findingsByElement = useMemo(() => {
    const byElement = new Map<string, ModelFinding[]>();
    for (const finding of findings ?? []) {
      if (!finding.elementId) continue;
      const list = byElement.get(finding.elementId) ?? [];
      list.push({ severity: finding.severity, message: finding.message });
      byElement.set(finding.elementId, list);
    }
    return byElement;
  }, [findings]);
  const checkedNodes = useMemo(
    () =>
      findingsByElement.size === 0
        ? styledNodes
        : styledNodes.map((node) => {
            const found = findingsByElement.get(node.id);
            return found ? { ...node, data: { ...node.data, findings: found } } : node;
          }),
    [styledNodes, findingsByElement],
  );

  useEffect(() => {
    if (!view || !view.supported) {
      setNodes([]);
      setEdges([]);
      setStatus("idle");
      setError(null);
      return;
    }

    let cancelled = false;
    setStatus("loading");
    setError(null);

    loadGraph(view.key, expandedIds, collapsedIds)
      .then(async (data) => {
        if (cancelled) return;
        // Chrome restored from the sidecar counts as moved, so the next
        // layout save keeps it rather than silently dropping the section.
        movedChromeRef.current = {
          key: view.key,
          ids: new Set(
            Object.keys(data.chrome ?? {}).map((name) => CHROME_PREFIX + name),
          ),
        };
        // First graph of a view: seed the toggles from what the server
        // applied (the sidecar's saved state). Only non-empty state needs
        // seeding — empty matches the fresh default already.
        if (
          expandedIds === null &&
          ((data.expandedIds?.length ?? 0) > 0 ||
            (data.collapsedIds?.length ?? 0) > 0)
        ) {
          setExpansion({
            key: view.key,
            ids: data.expandedIds ?? [],
            collapsed: data.collapsedIds ?? [],
          });
        }
        setPerspectiveNames(data.perspectives ?? []);
        // The view's saved line style, else this browser's (PP-222).
        setEdgeStyle(asLineStyle(data.lineStyle) ?? storedEdgeStyle());
        setPayload(data);
        const flow = await toFlow(
          data,
          view,
          views,
          workspace,
          handleToggleExpand,
          saveCurrentLayout,
          showDetails,
          engineOverride?.key === view.key ? engineOverride.engine : undefined,
        );
        if (cancelled) return;
        const sameView =
          shownViewRef.current === view.key && nodesRef.current.length > 0;
        shownViewRef.current = view.key;
        if (sameView) {
          animateToNodes(flow.nodes);
        } else {
          // A tween still running from the previous view paints one frame
          // of *its* nodes per animation frame; left alone it lands on top
          // of these, and the canvas shows the view just left under the
          // breadcrumb of the one chosen (PP-200).
          cancelAnimationFrame(animationRef.current);
          setNodes(flow.nodes);
        }
        setEdges(flow.edges);
        // What the view's ELK routes, if any, were drawn round (PP-278).
        routeFrameRef.current = { key: view.key, boxes: boxFrame(flow.nodes) };
        // A layout picked from the Reset layout menu is kept: saved now,
        // lines and all, rather than lost on the next reload (PP-278).
        if (flow.laidOut && engineOverride?.key === view.key) {
          void saveCurrentLayout(flow.edges, flow.nodes);
        }
        setStatus("ready");
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        const message =
          err instanceof Error ? err.message : "Failed to load graph";
        setError(message);
        setStatus("error");
      });

    return () => {
      cancelled = true;
    };
  }, [
    view,
    views,
    workspace,
    expandedIds,
    collapsedIds,
    layoutEpoch,
    engineOverride,
    handleToggleExpand,
    saveCurrentLayout,
    showDetails,
    animateToNodes,
    setNodes,
    setEdges,
    loadGraph,
  ]);

  const handleNodeDoubleClick = useCallback(
    (_event: unknown, node: Node) => {
      // Chrome goes back to its computed placement, the same affordance a
      // dragged edge label has.
      if (isChromeNode(node.id)) {
        if (movedChromeRef.current.key === view?.key) {
          movedChromeRef.current.ids.delete(node.id);
        }
        const placement = chromePlacement(
          nodesRef.current.filter((n) => !isChromeNode(n.id)),
        );
        const spot =
          node.id === TITLE_NODE_ID ? placement.title : placement.legend;
        setNodes((current) =>
          current.map((n) => (n.id === node.id ? { ...n, position: spot } : n)),
        );
        saveCurrentLayout();
        return;
      }
      const key = (node.data as ElementNodeData | undefined)?.drillKey;
      if (!key) return;
      const target = views.find((v) => v.key === key);
      if (target) onNavigate(target);
    },
    [views, onNavigate, view, setNodes, saveCurrentLayout],
  );

  const selectedCount = useMemo(
    () => nodes.filter((node) => node.selected).length,
    [nodes],
  );

  // The card opens on request, not on click, so it has to be findable:
  // the first time one element is selected with it closed, say how —
  // once, ever (PP-205).
  useEffect(() => {
    if (!details || detailsOpen || selectedCount !== 1) return;
    if (window.localStorage.getItem(DETAILS_HINT_STORAGE_KEY) === "shown") return;
    window.localStorage.setItem(DETAILS_HINT_STORAGE_KEY, "shown");
    setDetailsHint(true);
  }, [details, detailsOpen, selectedCount]);

  useEffect(() => {
    if (!detailsHint) return;
    const timer = window.setTimeout(() => setDetailsHint(false), 6000);
    return () => window.clearTimeout(timer);
  }, [detailsHint]);

  const trail = useMemo(
    () => (view ? buildTrail(view, views, workspace) : []),
    [view, views, workspace],
  );

  const isEmpty = status === "ready" && nodes.length === 0;

  // Re-fit the viewport when switching views, but not on expand/collapse.
  const fitKey = useMemo(() => view?.key ?? "none", [view]);

  if (!view) {
    return (
      <div className="notice">
        <div className="notice__title">No view selected</div>
        <p>Choose a renderable view from the sidebar to see its diagram.</p>
      </div>
    );
  }

  if (!view.supported) {
    return (
      <div className="notice">
        <div className="notice__title">This view is not renderable yet</div>
        <p>
          <code>{view.type}</code> views are not supported. Try a system
          context, container, component, or deployment view.
        </p>
      </div>
    );
  }

  if (status === "loading" && nodes.length === 0) {
    return (
      <div className="notice">
        <div className="notice__title">Loading diagram…</div>
      </div>
    );
  }

  if (status === "error") {
    return (
      <div className="notice">
        <div className="notice__title">Could not load this diagram</div>
        <p>{error}</p>
      </div>
    );
  }

  if (isEmpty) {
    return (
      <div className="notice">
        <div className="notice__title">Nothing to show</div>
        <p>This view has no elements to display.</p>
      </div>
    );
  }

  return (
    <div className="graph">
      <ReactFlow
        key={fitKey}
        nodes={checkedNodes}
        edges={styledEdges}
        nodeTypes={NODE_TYPES}
        edgeTypes={EDGE_TYPES}
        onNodesChange={onNodesChange}
        onEdgesChange={onEdgesChange}
        onNodeDoubleClick={handleNodeDoubleClick}
        // React Flow's default of 0 makes every click a zero-length drag:
        // a click on the title pinned it in the sidecar and cleared the
        // selection (PP-242). A few pixels separates a click from a drag.
        nodeDragThreshold={NODE_DRAG_THRESHOLD}
        onNodeDragStart={(_, node) => {
          dragStartRef.current = { id: node.id, ...node.position };
        }}
        onNodeDragStop={(_, node) => {
          const start = dragStartRef.current;
          dragStartRef.current = null;
          // Snapping can put a short drag back where it began.
          const moved =
            start === null ||
            start.id !== node.id ||
            start.x !== node.position.x ||
            start.y !== node.position.y;
          if (!moved) return;
          // A dragged title/legend starts persisting; everything else
          // keeps following the computed placement.
          if (isChromeNode(node.id)) {
            if (movedChromeRef.current.key !== view?.key) {
              movedChromeRef.current = {
                key: view?.key ?? "",
                ids: new Set(),
              };
            }
            movedChromeRef.current.ids.add(node.id);
          }
          saveCurrentLayout();
        }}
        onInit={(instance) => {
          rfRef.current = instance;
        }}
        onEdgeContextMenu={handleEdgeContextMenu}
        onEdgeDoubleClick={handleEdgeDoubleClick}
        onNodeMouseEnter={(_, node) =>
          setHoveredNodeId(isChromeNode(node.id) ? null : node.id)
        }
        onNodeMouseLeave={() => setHoveredNodeId(null)}
        onEdgeMouseEnter={(_, edge) => setHoveredEdgeId(edge.id)}
        onEdgeMouseLeave={() => setHoveredEdgeId(null)}
        snapToGrid={snapToGrid}
        snapGrid={SNAP_GRID}
        selectionOnDrag={interaction === "select"}
        // Full (reactflow's default) rather than Partial: a node must be
        // wholly inside the box. Partial would catch any node the box
        // merely touches, which means every boundary containing the
        // gesture — dragging a box around two containers inside a
        // container would take the container too. Boundaries are still
        // selectable by clicking their border or label, or by enclosing
        // them completely.
        selectionMode={SelectionMode.Full}
        panOnDrag={interaction === "select" ? PAN_BUTTONS : true}
        panOnScroll={interaction === "select"}
        // Views are derived from the model, so removing a node from the
        // canvas means nothing — without this, Backspace silently deletes
        // the selection until the next reload.
        deleteKeyCode={null}
        fitView
        minZoom={0.1}
        proOptions={{ hideAttribution: true }}
      >
        <Panel
          position="top-left"
          className={
            "graph-controls" +
            (details && detailsOpen ? " graph-controls--beside-card" : "")
          }
        >
          <div className="graph-controls__column" ref={controlsRef}>
            {trail.length > 1 ? (
              <nav className="breadcrumb" aria-label="Breadcrumb">
                {trail.map((crumb, index) => (
                  <span key={crumb.key} className="breadcrumb__item">
                    {index > 0 ? <span className="breadcrumb__sep">›</span> : null}
                    {crumb.key === view.key ? (
                      <span className="breadcrumb__crumb breadcrumb__crumb--current">
                        {crumbLabel(crumb, workspace)}
                      </span>
                    ) : (
                      <button
                        className="breadcrumb__crumb"
                        onClick={() => onNavigate(crumb)}
                      >
                        {crumbLabel(crumb, workspace)}
                      </button>
                    )}
                  </span>
                ))}
              </nav>
            ) : null}
            <div className="edge-style">
              <span className="edge-style__title">Mouse</span>
              {INTERACTIONS.map((mode) => (
                <button
                  key={mode.value}
                  className={
                    "edge-style__option" +
                    (mode.value === interaction ? " edge-style__option--active" : "")
                  }
                  title={
                    mode.value === "pan"
                      ? "Drag pans the diagram; Shift+drag selects"
                      : "Drag draws a selection box; scroll or middle-drag pans"
                  }
                  onClick={() => handleInteraction(mode.value)}
                >
                  {mode.label}
                </button>
              ))}
              <span className="edge-style__divider" />
              <span className="edge-style__title">Edges</span>
              {EDGE_STYLES.map((style) => (
                <button
                  key={style.value}
                  className={
                    "edge-style__option" +
                    (style.value === edgeStyle ? " edge-style__option--active" : "")
                  }
                  onClick={() => handleEdgeStyle(style.value)}
                >
                  {style.label}
                </button>
              ))}
              <span className="edge-style__divider" />
              <ToolbarMenu label="Export" title="Download this diagram" closeOnClick>
                <ExportButtons viewKey={view.key} />
              </ToolbarMenu>
              <ToolbarMenu
                label="Reset layout"
                title="Discard saved positions and re-run auto-layout"
                closeOnClick
              >
                {LAYOUT_ENGINE_CHOICES.map((choice) => {
                  const own = (asLayoutEngine(payload?.layoutEngine) ?? "dagre") === choice.value;
                  return (
                    <button
                      key={choice.value}
                      className="edge-style__option"
                      title={choice.title}
                      onClick={() => handleResetLayout(own ? undefined : choice.value)}
                    >
                      {choice.label}
                      {own ? " (this view's)" : ""}
                    </button>
                  );
                })}
              </ToolbarMenu>
              {layouts ? (
                <LayoutsMenu
                  viewKey={view.key}
                  api={layouts}
                  flush={flushLayout}
                  onApplied={handleLayoutApplied}
                />
              ) : null}
              <span className="edge-style__divider" />
              <ToolbarMenu label="View" title="How the diagram reacts to the mouse">
                <button
                  className={
                    "edge-style__option" +
                    (hoverEmphasis ? " edge-style__option--active" : "")
                  }
                  title="Highlight the hovered relationship and dim the rest"
                  aria-pressed={hoverEmphasis}
                  onClick={handleHoverToggle}
                >
                  Hover
                </button>
                <button
                  className={
                    "edge-style__option" +
                    (animateEdges ? " edge-style__option--active" : "")
                  }
                  title="Animate the relationships of the hovered element"
                  aria-pressed={animateEdges}
                  onClick={handleAnimateToggle}
                >
                  Animate
                </button>
                <button
                  className={
                    "edge-style__option" +
                    (snapToGrid ? " edge-style__option--active" : "")
                  }
                  title={`Snap dragged nodes to a ${SNAP_GRID[0]}px grid`}
                  aria-pressed={snapToGrid}
                  onClick={handleSnapToggle}
                >
                  Snap
                </button>
              </ToolbarMenu>
              {details ? (
                <button
                  className={
                    "edge-style__option" +
                    (detailsOpen ? " edge-style__option--active" : "")
                  }
                  title="Details of the selected element or relationship, or of the workspace (i)"
                  aria-pressed={detailsOpen}
                  onClick={handleDetailsToggle}
                >
                  Details
                </button>
              ) : null}
              {impact ? (
                <>
                  <span className="edge-style__divider" />
                  <span className="impact-chip" role="status">
                    Impact of <strong>{impact.element.name}</strong>
                    <button
                      className="impact-chip__clear"
                      aria-label="Clear impact"
                      title="Clear impact"
                      onClick={handleClearImpact}
                    >
                      ×
                    </button>
                  </span>
                </>
              ) : null}
              {perspectiveNames.length > 0 ? (
                <>
                  <span className="edge-style__divider" />
                  <label
                    className="edge-style__title"
                    htmlFor="perspective-picker"
                  >
                    Perspective
                  </label>
                  <select
                    id="perspective-picker"
                    className={
                      "edge-style__select" +
                      (activePerspective !== null
                        ? " edge-style__select--active"
                        : "")
                    }
                    title="Fade everything that does not carry this perspective"
                    value={activePerspective ?? ""}
                    onChange={(event) => {
                      setPerspective(event.target.value || null);
                      setImpact(null);
                    }}
                  >
                    <option value="">None</option>
                    {perspectiveNames.map((name) => (
                      <option key={name} value={name}>
                        {name}
                      </option>
                    ))}
                  </select>
                </>
              ) : null}
              {layoutState !== "idle" ? (
                <span
                  className={
                    "layout-status" +
                    (layoutState === "failed" ? " layout-status--failed" : "")
                  }
                >
                  {layoutState === "saved" ? "Saved ✓" : "Save failed"}
                </span>
              ) : null}
              {detailsHint ? (
                <span className="details-hint" role="status">
                  Press <kbd>i</kbd> for details
                </span>
              ) : null}
            </div>
            <SelectionTools
              count={selectedCount}
              onAlign={handleAlign}
              onDistribute={handleDistribute}
            />
          </div>
        </Panel>
        {details && detailsOpen ? (
          <Panel
            position="top-right"
            className="graph-corner"
            style={{ "--controls-height": `${controlsHeight}px` } as CSSProperties}
          >
            <DiagramDetails
              nodes={nodes}
              edges={edges}
              payload={payload}
              onSelectNode={selectOnly}
              onShowDefinition={details.onShowDefinition}
              onOpenDetail={details.onOpenDetail}
              styleLocations={styleLocations}
              onShowStyle={details.onShowStyle}
              styleEditing={styleEditing}
              workspace={workspaceDetails}
              impact={
                loadImpact
                  ? {
                      shown: impact,
                      failed: impactFailed,
                      onShow: handleShowImpact,
                      onClear: handleClearImpact,
                    }
                  : undefined
              }
              onClose={handleDetailsToggle}
            />
          </Panel>
        ) : null}
        {isDynamic && maxStep > 0 ? (
          <Panel position="bottom-center" className="anim-controls">
            <button
              className="anim-controls__button"
              onClick={() => {
                setPlaying(false);
                setAnimStep(null);
              }}
              disabled={animStep === null}
            >
              All
            </button>
            <button
              className="anim-controls__button"
              onClick={() => {
                setPlaying(false);
                setAnimStep((step) => Math.max(1, (step ?? 1) - 1));
              }}
              disabled={animStep === null || animStep <= 1}
            >
              ◀
            </button>
            <span className="anim-controls__step">
              {animStep === null ? "All steps" : `Step ${animStep}/${maxStep}`}
            </span>
            <button
              className="anim-controls__button"
              onClick={() => {
                setPlaying(false);
                setAnimStep((step) => Math.min(maxStep, (step ?? 0) + 1));
              }}
              disabled={animStep !== null && animStep >= maxStep}
            >
              ▶
            </button>
            <button
              className="anim-controls__button"
              onClick={() => {
                if (playing) {
                  setPlaying(false);
                } else {
                  setAnimStep((step) =>
                    step === null || step >= maxStep ? 1 : step,
                  );
                  setPlaying(true);
                }
              }}
            >
              {playing ? "Pause" : "Play"}
            </button>
          </Panel>
        ) : null}
        <KeyboardShortcuts
          viewKey={view.key}
          onHoverToggle={handleHoverToggle}
          onAnimateToggle={handleAnimateToggle}
          onSnapToggle={handleSnapToggle}
          onInteractionToggle={handleInteractionToggle}
          onDetailsToggle={details ? handleDetailsToggle : undefined}
        />
        {edgeMenu && edgeMenuActions.length > 0 ? (
          <EdgeContextMenu
            state={edgeMenu}
            actions={edgeMenuActions}
            onClose={() => setEdgeMenu(null)}
          />
        ) : null}
        <Background gap={16} />
        <Controls />
        <MiniMap
          pannable
          zoomable
          nodeColor={(n) => {
            const data = n.data as ElementNodeData | undefined;
            if (data?.kind === "boundary") return "rgba(144, 164, 174, 0.25)";
            return data?.color ?? "#78909c";
          }}
        />
      </ReactFlow>
    </div>
  );
}
