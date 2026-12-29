import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type CSSProperties,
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
  BoundaryNode,
  ChromeNode,
  CHROME_PREFIX,
  chromePlacement,
  isChromeNode,
  ElementNode,
  FloatingEdge,
  asLineStyle,
  withoutLayoutRoute,
  type EdgeRouting,
  type ElementNodeData,
  type LayoutEngine,
  type LineStyle,
  type FloatingEdgeData,
  type Pins,
  HatchDefs,
} from "@c4studio/diagram-core";
import { boxFrame, TITLE_NODE_ID, toFlow } from "../graph/flow";
import {
  EDGE_STYLE_STORAGE_KEY,
  SNAP_GRID,
  storedEdgeStyle,
  type EdgeStyle,
} from "../graph/settings";
import { useArrange } from "../graph/useArrange";
import { useCanvasToggles } from "../graph/useCanvasToggles";
import { VisionDefs, visionFilter } from "../graph/vision";
import { useDetailsCard, useDetailsHint } from "../graph/useDetailsCard";
import { useEdgeEditing } from "../graph/useEdgeEditing";
import { useExpansion } from "../graph/useExpansion";
import { useImpact } from "../graph/useImpact";
import { useLayoutSaver } from "../graph/useLayoutSaver";
import { useLiveValues } from "../graph/useLiveValues";
import { useNodeTween } from "../graph/useNodeTween";
import { usePaintedGraph } from "../graph/usePaintedGraph";
import { useStepPlayer } from "../graph/useStepPlayer";
import { buildTrail } from "../navigation";
import { IMPACT } from "../impact";
import type {
  DslDiagnostic,
  GraphData,
  ImpactResult,
  StyleEditRequest,
  StyleLocation,
  ViewInfo,
  Workspace,
} from "../types";
import { Breadcrumb } from "./Breadcrumb";
import { DiagramDetails } from "./DiagramDetails";
import { EdgeContextMenu } from "./EdgeContextMenu";
import { GraphToolbar } from "./GraphToolbar";
import { KeyboardShortcuts } from "./KeyboardShortcuts";
import type { LayoutsApi } from "./LayoutsMenu";
import { NudgeKeys } from "./NudgeKeys";
import { SelectionTools } from "./SelectionTools";
import { StepPlayer } from "./StepPlayer";

const NODE_TYPES: NodeTypes = {
  element: ElementNode,
  boundary: BoundaryNode,
  chrome: ChromeNode,
};
const EDGE_TYPES: EdgeTypes = { floating: FloatingEdge };

// Screen pixels a press must travel before it is a drag rather than a click.
const NODE_DRAG_THRESHOLD = 3;

// Mouse buttons that pan while in select mode. Middle only: the right
// button opens the relationship context menu.
const PAN_BUTTONS = [1];

export interface GraphPaneProps {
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

/**
 * Renders the selected view's graph with React Flow: nested C4 boundaries
 * (to any depth — deployment nodes, expanded containers), centre-anchored
 * floating edges, draggable nodes, zoom/pan, a breadcrumb for drill in/out
 * navigation, controls and a minimap. Falls back to friendly notices for
 * unsupported/empty views and load errors.
 *
 * What is here is the state everything shares, the load of a view's graph,
 * and the canvas itself. Each separate concern is a hook in `../graph/`.
 * React runs effects in the order the hooks are called, so keep that order
 * unless a change means to alter it.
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
  const activePerspective =
    perspective !== null && perspectiveNames.includes(perspective)
      ? perspective
      : null;
  // Bumped by "reset layout" to force a refetch of the current view.
  const [layoutEpoch, setLayoutEpoch] = useState(0);
  // An engine picked from the Reset layout menu, for the view it was
  // picked in (PP-277). The layout it gives is saved at once, ELK's lines
  // with it (PP-278), so the view stays that way after a reload.
  const [engineOverride, setEngineOverride] = useState<{
    key: string;
    engine: LayoutEngine;
  } | null>(null);

  const player = useStepPlayer(view, edges);
  const toggles = useCanvasToggles();
  const {
    setHoveredEdgeId,
    setHoveredNodeId,
    snapToGrid,
    interaction,
    handleHoverToggle,
    handleAnimateToggle,
    handleSnapToggle,
    handleInteractionToggle,
  } = toggles;
  const loadImpact = details?.loadImpact;
  const { impact, setImpact, impactMap, impactFailed, handleShowImpact, handleClearImpact } =
    useImpact(workspace, loadImpact, setPerspective);
  const overlay = impactMap ? IMPACT : activePerspective;
  const card = useDetailsCard({ view, details, payload, nodes, setNodes, setEdges });
  const {
    detailsOpen,
    detailsHint,
    setDetailsHint,
    handleDetailsToggle,
    selectOnly,
    showDetails,
    styleEditing,
    workspaceDetails,
  } = card;
  const { setExpansion, expandedIds, collapsedIds, handleToggleExpand } = useExpansion(
    view,
    saveExpansion,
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

  const { animateToNodes, landTween, stopTween } = useNodeTween(nodesRef, setNodes);
  const { layoutState, setLayoutState, saveCurrentLayout } = useLayoutSaver({
    view,
    saveLayout,
    setEdges,
    landTween,
    edgesRef,
    routeFrameRef,
    movedChromeRef,
  });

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

  const { handleAlign, handleDistribute, handleNudge } = useArrange(
    nodesRef,
    setNodes,
    saveCurrentLayout,
    landTween,
  );
  const editing = useEdgeEditing({
    edgeStyle,
    nodesRef,
    edgesRef,
    rfRef,
    setEdges,
    saveCurrentLayout,
  });
  const {
    edgeMenu,
    setEdgeMenu,
    edgeMenuActions,
    handleEdgeContextMenu,
    handleEdgeDoubleClick,
  } = editing;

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

  const liveValues = useLiveValues(activePerspective, loadPerspectiveValues, nodes, edges);
  const { checkedNodes, styledEdges } = usePaintedGraph({
    nodes,
    edges,
    payload,
    findings,
    details,
    edgeStyle,
    overlay,
    liveValues,
    impactMap,
    isDynamic: player.isDynamic,
    animStep: player.animStep,
    toggles,
    card,
    editing,
  });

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
          stopTween();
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
    stopTween,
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
          landTween().filter((n) => !isChromeNode(n.id)),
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
    [views, onNavigate, view, setNodes, saveCurrentLayout, landTween],
  );

  const selectedCount = useMemo(
    () => nodes.filter((node) => node.selected).length,
    [nodes],
  );

  useDetailsHint(details, detailsOpen, selectedCount, detailsHint, setDetailsHint);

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
    <div
      className="graph"
      style={{ "--vision": visionFilter(toggles.vision) } as CSSProperties}
    >
      <VisionDefs />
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
          landTween();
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
            <Breadcrumb
              view={view}
              trail={trail}
              workspace={workspace}
              onNavigate={onNavigate}
            />
            <GraphToolbar
              view={view}
              payload={payload}
              toggles={toggles}
              edgeStyle={edgeStyle}
              handleEdgeStyle={handleEdgeStyle}
              handleResetLayout={handleResetLayout}
              layouts={layouts}
              flushLayout={flushLayout}
              handleLayoutApplied={handleLayoutApplied}
              layoutState={layoutState}
              details={details !== undefined}
              detailsOpen={detailsOpen}
              detailsHint={detailsHint}
              handleDetailsToggle={handleDetailsToggle}
              impact={impact}
              setImpact={setImpact}
              handleClearImpact={handleClearImpact}
              perspectiveNames={perspectiveNames}
              activePerspective={activePerspective}
              setPerspective={setPerspective}
            />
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
        <StepPlayer player={player} />
        <NudgeKeys onNudge={handleNudge} />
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
        <HatchDefs />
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
