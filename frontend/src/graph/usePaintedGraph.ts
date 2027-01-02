import { useCallback, useMemo } from "react";
import type { Edge, Node } from "reactflow";

import {
  edgePaint,
  EDGE_HOVER_MARKER,
  isChromeNode,
  perspectiveLegendEntries,
  withLiveValue,
  type ModelFinding,
} from "@c4studio/diagram-core";
import type { GraphPaneProps } from "../components/GraphPane";
import { IMPACT, IMPACT_FADED, withImpact } from "../impact";
import { marchingEdgeIds, marchingStyle } from "../marching";
import type { GPerspective, GraphData } from "../types";
import { TITLE_NODE_ID } from "./flow";
import { SNAP_GRID, type EdgeStyle } from "./settings";
import type { useCanvasToggles } from "./useCanvasToggles";
import type { useDetailsCard } from "./useDetailsCard";
import type { EdgeEditing } from "./useEdgeEditing";
import type { useImpact } from "./useImpact";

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
    case "iconPosition":
      return { iconPosition: value };
    default:
      return { stroke: value };
  }
}

/** The named perspective on a node's or edge's data, if it carries one. */
function findPerspective(
  data: { perspectives?: GPerspective[] } | undefined,
  name: string,
): GPerspective | undefined {
  return data?.perspectives?.find((p) => p.name === name);
}

/**
 * The nodes and edges as they are drawn: what the layout holds, with the
 * overlays laid over it. Overlays are never written back into the nodes and
 * edges, so a rebuild of those cannot wipe one, nor a save keep one.
 */
export function usePaintedGraph({
  nodes,
  edges,
  payload,
  findings,
  details,
  edgeStyle,
  overlay,
  liveValues,
  impactMap,
  isDynamic,
  animStep,
  toggles,
  card,
  editing,
}: {
  nodes: Node[];
  edges: Edge[];
  payload: GraphData | null;
  findings: GraphPaneProps["findings"];
  details: GraphPaneProps["details"];
  edgeStyle: EdgeStyle;
  /** The perspective shown, a model's or the impact; null for none. */
  overlay: string | null;
  liveValues: Record<string, string>;
  impactMap: ReturnType<typeof useImpact>["impactMap"];
  isDynamic: boolean;
  animStep: number | null;
  toggles: ReturnType<typeof useCanvasToggles>;
  card: ReturnType<typeof useDetailsCard>;
  editing: EdgeEditing;
}) {
  const {
    hoverEmphasis,
    hoveredEdgeId,
    setHoveredEdgeId,
    animateEdges,
    hoveredNodeId,
    snapToGrid,
  } = toggles;
  const { boxPreviews, linePreviews, logoPreview, handleTitleLogo, styleEditing } = card;
  const {
    handleLabelDrag,
    handleLabelDragEnd,
    handleWaypointDrag,
    handleWaypointDragEnd,
    handleWaypointMenu,
    handleSegmentDrag,
    handleSideDrag,
  } = editing;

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
          // An overlay you open is shown instead of the view's own highlight.
          dimmed: overlay !== null ? !shown : Boolean(edge.data?.muted),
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

  const restyledNodes = useMemo(() => {
    const animating = isDynamic && animStep !== null;
    const highlighted = overlay === null && nodes.some((node) => node.data.muted);
    if (!animating && overlay === null && !highlighted) return nodes;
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
          // A styled boundary's box is drawn outside its node (PP-365).
          if (node.type === "boundary") data = { ...node.data, faded: true };
        }
      } else if (node.data.muted) {
        classes.push("perspective-faded");
        if (node.type === "boundary") data = { ...node.data, faded: true };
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

  return { checkedNodes, styledEdges };
}
