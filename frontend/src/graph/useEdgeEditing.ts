import {
  useCallback,
  useMemo,
  useState,
  type MouseEvent as ReactMouseEvent,
  type MutableRefObject,
} from "react";
import type { Edge, Node, ReactFlowInstance } from "reactflow";

import {
  insertionIndex,
  insertStep,
  nearestRun,
  orthogonalRoute,
  segmentRuns,
  type FloatingEdgeData,
  type Pins,
  type Pt,
  type Rect,
  type Side,
} from "@c4studio/diagram-core";
import type { EdgeMenuState, MenuAction } from "../components/EdgeContextMenu";
import { absolutePositions } from "./flow";
import type { EdgeStyle } from "./settings";
import type { SaveCurrentLayout, SetEdges } from "./types";

/** Shaping a line by hand: its label, its bends, its route and its menu. */
export function useEdgeEditing({
  edgeStyle,
  nodesRef,
  edgesRef,
  rfRef,
  setEdges,
  saveCurrentLayout,
}: {
  edgeStyle: EdgeStyle;
  nodesRef: MutableRefObject<Node[]>;
  edgesRef: MutableRefObject<Edge[]>;
  rfRef: MutableRefObject<ReactFlowInstance | null>;
  setEdges: SetEdges;
  saveCurrentLayout: SaveCurrentLayout;
}) {
  const [edgeMenu, setEdgeMenu] = useState<EdgeMenuState | null>(null);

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

  return {
    edgeMenu,
    setEdgeMenu,
    edgeMenuActions,
    handleEdgeContextMenu,
    handleEdgeDoubleClick,
    handleLabelDrag,
    handleLabelDragEnd,
    handleWaypointDrag,
    handleWaypointDragEnd,
    handleWaypointMenu,
    handleSegmentDrag,
    handleSideDrag,
  };
}

/** What an edge calls back when it is shaped by hand. */
export type EdgeEditing = ReturnType<typeof useEdgeEditing>;
