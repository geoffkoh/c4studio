import {
  useCallback,
  useLayoutEffect,
  useRef,
  useState,
  type PointerEvent as ReactPointerEvent,
} from "react";
import {
  BaseEdge,
  EdgeLabelRenderer,
  useStore,
  type EdgeProps,
  type Node,
} from "reactflow";

import type { RelationshipMarks, RelationshipNotation } from "../notation";
import { edgeLabelLayout, hasLabel, labelColour, type EdgeLabelData } from "../edgeLabel";
import { edgeGeometry, type EdgeRouting, type LineStyle } from "../edgePath";
import { edgeLabelType } from "../nodeMetrics";
import { labelBox, lineMarkPrims } from "../lineMarks";
import { arrowheadMarker, asArrowhead } from "../arrowheads";
import { EDGE_COLOUR, EDGE_WIDTH } from "../edgeDefaults";
import { endRect, nodeEnd } from "../outlines";
import { Drawing } from "./Drawing";
import { EDGE_HOVER_COLOUR, EDGE_HOVER_WIDTH } from "../edgePaint";
import {
  dragRun,
  handlePoint,
  nearestSide,
  runIsDraggable,
  segmentRuns,
  type Pins,
  type Pt,
  type Rect,
  type Run,
  type Side,
} from "../orthogonal";
import { perspectiveHint, type PerspectiveBadge } from "./ElementNode";

export interface FloatingEdgeData {
  /** What a relationship style's `c4studio.*` properties set. */
  notation?: RelationshipNotation;
  /** What the relationship's own `c4studio.*` properties add. */
  marks?: RelationshipMarks;
  /** The style's `fontSize` and `width`, as written (PP-436). */
  styleFontSize?: number;
  styleWidth?: number;
  /** Dragged offset from the label's computed place, in flow units. */
  labelOffset?: [number, number];
  /** Live drag updates; absent when labels are not draggable. */
  onLabelDrag?: (edgeId: string, dx: number, dy: number) => void;
  /** End of gesture, for persisting to the layout sidecar. */
  onLabelDragEnd?: () => void;
  label?: string;
  /** Which path renderer to use; anchoring is floating in all cases. */
  pathStyle?: LineStyle;
  /** Dynamic-view animation state for this edge's step. */
  animState?: "past" | "active" | "future";
  /** Set on the hovered edge so it pops; other edges are unaffected. */
  hoverState?: "hovered";
  /** Faded because a perspective is shown that this relationship lacks. */
  dimmed?: boolean;
  /** Set while a perspective is shown and this relationship carries it. */
  perspective?: PerspectiveBadge;
  /** Lets the label participate in hover tracking. */
  onHoverChange?: (edgeId: string | null) => void;
  /**
   * Manual bend points in flow coordinates. When present the edge is
   * routed as straight segments through them and `curveOffset` is
   * ignored: the bends are an explicit instruction, so an automatic curve
   * fighting them would be worse than useless. In the step styles (or
   * once re-routed) they are the corners of an orthogonal route instead,
   * which passes through each of them.
   */
  waypoints?: [number, number][];
  /** Drag feedback for a bend point; index identifies which. */
  onWaypointDrag?: (edgeId: string, index: number, x: number, y: number) => void;
  /** Fired once a bend-point drag finishes, so the layout can be saved. */
  onWaypointDragEnd?: () => void;
  /** Right-click on a bend point; opens the menu at screen coordinates. */
  onWaypointMenu?: (
    edgeId: string,
    index: number,
    clientX: number,
    clientY: number,
  ) => void;
  /**
   * Set when the edge has been re-routed by dragging its segments
   * (PP-196), or keeps the route ELK drew (`elk`, PP-278). It is then
   * drawn orthogonally whatever `pathStyle` says, and `waypoints` are its
   * corners.
   */
  routing?: EdgeRouting;
  /**
   * A relationship style's `routing Orthogonal` (PP-209): drawn as a
   * re-routed edge is, but kept apart from `routing` so it is never saved
   * to the sidecar or cleared by Reset route.
   */
  styleRouting?: "orthogonal";
  /**
   * Live segment-drag updates: the bends the dragged route now has.
   * Absent where routes are not editable (the Explorer).
   */
  onSegmentDrag?: (edgeId: string, bends: [number, number][]) => void;
  /** Fired once a segment drag finishes, so the layout can be saved. */
  onSegmentDragEnd?: () => void;
  /**
   * Sides the route's ends are pinned to (PP-201). Only an orthogonal
   * route honours them; an absent end attaches wherever the route meets
   * its node.
   */
  sides?: Pins;
  /**
   * Live end-handle drag: the end now snaps to `side`. Absent where
   * routes are not editable. Saved through `onSegmentDragEnd`.
   */
  onSideDrag?: (edgeId: string, end: keyof Pins, side: Side) => void;
  /** Grid step a dragged segment snaps to, when snapping is on. */
  snapGrid?: number;
  /**
   * Perpendicular offset (px) separating edges that share a node pair
   * (bidirectional flows, parallel relationships): the edge bows through
   * a control point this far from the centre line, and its label sits on
   * the curve's apex. Absent/0 keeps the straight centre line.
   */
  curveOffset?: number;
}

function rectOf(node: Node): Rect {
  const box = {
    x: node.positionAbsolute?.x ?? 0,
    y: node.positionAbsolute?.y ?? 0,
    width: node.width ?? 0,
    height: node.height ?? 0,
  };
  return node.type === "boundary"
    ? endRect(box, node.data?.notation?.shape)
    : nodeEnd(box, node.data ?? {});
}

/** How far along the line, from the node, an end handle sits. */
const END_HANDLE_INSET = 14;

/** Runs shorter than this get no handle: there is nothing to grab. */
const MIN_HANDLE_RUN = 16;

interface WaypointHandleProps {
  edgeId: string;
  index: number;
  x: number;
  y: number;
  onDrag: (edgeId: string, index: number, x: number, y: number) => void;
  onDragEnd?: () => void;
  onMenu?: (
    edgeId: string,
    index: number,
    clientX: number,
    clientY: number,
  ) => void;
}

/**
 * A draggable bend point, drawn in the edge's own SVG group rather than in
 * the edge-label portal: the edges layer is where pointer hit-testing
 * already works for this app (it is how the line itself receives clicks),
 * and the label layer is pointer-transparent with its own stacking.
 *
 * Pointer capture keeps the gesture alive when the pointer leaves the
 * small circle, and screen deltas are divided by the viewport zoom so
 * dragging tracks the cursor at any scale. Right-click is handled here
 * rather than left to bubble, so "remove" is always reachable.
 */
function WaypointHandle({
  edgeId,
  index,
  x,
  y,
  onDrag,
  onDragEnd,
  onMenu,
}: WaypointHandleProps) {
  const zoom = useStore((store) => store.transform[2]);
  const origin = useRef<{ px: number; py: number; x: number; y: number } | null>(
    null,
  );

  return (
    <circle
      className="edge-waypoint nodrag nopan export-hidden"
      cx={x}
      cy={y}
      r={5}
      pointerEvents="all"
      onPointerDown={(event) => {
        if (event.button !== 0) return;
        event.stopPropagation();
        origin.current = { px: event.clientX, py: event.clientY, x, y };
        event.currentTarget.setPointerCapture(event.pointerId);
      }}
      onPointerMove={(event) => {
        const start = origin.current;
        if (!start) return;
        event.stopPropagation();
        const scale = zoom || 1;
        onDrag(
          edgeId,
          index,
          Math.round(start.x + (event.clientX - start.px) / scale),
          Math.round(start.y + (event.clientY - start.py) / scale),
        );
      }}
      onPointerUp={(event) => {
        if (!origin.current) return;
        origin.current = null;
        event.currentTarget.releasePointerCapture(event.pointerId);
        onDragEnd?.();
      }}
      onContextMenu={(event) => {
        event.preventDefault();
        event.stopPropagation();
        onMenu?.(edgeId, index, event.clientX, event.clientY);
      }}
    />
  );
}

/**
 * An edge that ignores fixed handles and anchors to node centres: the line
 * is aimed centre-to-centre and clipped to each node's border, so arrows
 * enter nodes head-on from any direction. The `pathStyle` in `data` picks
 * the renderer (bezier, straight, step, smooth step); a `curveOffset`
 * bows the edge sideways so overlapping relationships fan apart.
 */
interface EdgeLabelProps {
  id: string;
  label: EdgeLabelData;
  /** What the style chose for its words; the emphasised label has its own. */
  colour?: string;
  x: number;
  y: number;
  offset?: [number, number];
  animState?: string;
  hovered: boolean;
  dimmed?: boolean;
  perspective?: PerspectiveBadge;
  onHoverChange?: (edgeId: string | null) => void;
  onDrag?: (edgeId: string, dx: number, dy: number) => void;
  onDragEnd?: () => void;
  /** Reports the label's rendered size, in canvas units. */
  onSize?: (width: number, height: number) => void;
}

/**
 * The relationship label, draggable away from the point on the line where
 * it would otherwise sit.
 *
 * The gesture mirrors WaypointHandle: pointer capture so it survives the
 * pointer leaving the small target, and screen deltas divided by the
 * viewport zoom so it tracks the cursor at any scale. The offset is stored
 * relative to the computed position, not absolutely, so a re-layout or a
 * dragged endpoint carries the label along with its line.
 *
 * Upstream Structurizr places labels with the `position` relationship
 * style (0-100 along the line); a free 2-D offset is ours, and lives in
 * the layout sidecar as per-user UI state.
 */

const layoutMarked = (label: EdgeLabelData): boolean => edgeLabelLayout(label).marked;

/**
 * The label's words, wrapped by the browser as it always has; or, when a
 * relationship's properties add something, the rows `c4 render` draws,
 * so what follows the first line follows it here too (PP-367).
 */
function LabelText({ label }: { label: EdgeLabelData }) {
  const layout = edgeLabelLayout(label);
  if (!layout.marked) return <>{label.label}</>;
  return (
    <>
      {layout.lines.map((line, index) => (
        <span
          key={index}
          className="edge-label__line"
          style={{ height: layout.type.leading, lineHeight: `${layout.type.leading}px` }}
        >
          {line}
          {index === 0 ? (
            <svg className="edge-label__after" width={layout.after} height={layout.type.leading}>
              <Drawing prims={layout.afterPrims(0, layout.type.leading / 2)} />
            </svg>
          ) : null}
        </span>
      ))}
    </>
  );
}
function EdgeLabel({
  id,
  label,
  colour,
  x,
  y,
  offset,
  animState,
  hovered,
  dimmed,
  perspective,
  onHoverChange,
  onDrag,
  onDragEnd,
  onSize,
}: EdgeLabelProps) {
  const zoom = useStore((store) => store.transform[2]);
  const type = edgeLabelType(label);
  const box = useRef<HTMLDivElement | null>(null);
  // The label layer is inside the viewport transform, so offsetWidth is
  // already in canvas units — what the edge needs to keep a handle clear.
  useLayoutEffect(() => {
    const element = box.current;
    if (!element || !onSize) return;
    const report = () => onSize(element.offsetWidth, element.offsetHeight);
    report();
    const observer = new ResizeObserver(report);
    observer.observe(element);
    return () => observer.disconnect();
  }, [onSize]);
  const origin = useRef<{ px: number; py: number; dx: number; dy: number } | null>(
    null,
  );
  const draggable = Boolean(onDrag);

  return (
    <div
      ref={box}
      className={
        "edge-label nodrag nopan" +
        (animState === "active" ? " edge-label--active" : "") +
        (animState === "future" || dimmed ? " edge-label--future" : "") +
        (hovered ? " edge-label--hovered" : "") +
        (draggable ? " edge-label--draggable" : "") +
        (!perspective && edgeLabelLayout(label).bare ? " edge-label--bare" : "")
      }
      style={{
        transform: `translate(-50%, -50%) translate(${x}px, ${y}px)`,
        pointerEvents: "all",
        zIndex: hovered ? 1000 : undefined,
        color: hovered || animState === "active" ? undefined : colour,
        // Shared with `c4 render`, which wraps at the same width (PP-222).
        // Rows of their own are already broken, and what follows the first
        // may be wider.
        ...(layoutMarked(label)
          ? { whiteSpace: "nowrap" as const }
          : { maxWidth: type.maxWidth }),
        ...(label.styleFontSize
          ? { fontSize: type.size, lineHeight: `${type.leading}px` }
          : {}),
      }}
      onMouseEnter={() => onHoverChange?.(id)}
      onMouseLeave={() => onHoverChange?.(null)}
      onPointerDown={(event) => {
        if (!onDrag || event.button !== 0) return;
        event.stopPropagation();
        origin.current = {
          px: event.clientX,
          py: event.clientY,
          dx: offset?.[0] ?? 0,
          dy: offset?.[1] ?? 0,
        };
        event.currentTarget.setPointerCapture(event.pointerId);
      }}
      onPointerMove={(event) => {
        const start = origin.current;
        if (!start || !onDrag) return;
        onDrag(
          id,
          start.dx + (event.clientX - start.px) / zoom,
          start.dy + (event.clientY - start.py) / zoom,
        );
      }}
      onPointerUp={(event) => {
        if (!origin.current) return;
        origin.current = null;
        event.currentTarget.releasePointerCapture(event.pointerId);
        onDragEnd?.();
      }}
      onDoubleClick={(event) => {
        // Double-click returns the label to the line, the same affordance
        // the waypoint context menu offers for bend points.
        if (!onDrag) return;
        event.stopPropagation();
        onDrag(id, 0, 0);
        onDragEnd?.();
      }}
      title={
        [
          perspective ? perspectiveHint(perspective) : null,
          draggable ? "Drag to move; double-click to reset" : null,
        ]
          .filter(Boolean)
          .join("\n\n") || undefined
      }
    >
      <LabelText label={label} />
      {perspective ? (
        <span className="edge-label__perspective">
          {perspective.value || perspective.name}
        </span>
      ) : null}
    </div>
  );
}

export function FloatingEdge({
  id,
  source,
  target,
  markerEnd,
  style,
  data,
}: EdgeProps<FloatingEdgeData>) {
  const sourceNode = useStore(
    useCallback((store) => store.nodeInternals.get(source), [source]),
  );
  const targetNode = useStore(
    useCallback((store) => store.nodeInternals.get(target), [target]),
  );
  const zoom = useStore((store) => store.transform[2]);
  // Window listeners of a segment drag in progress, rather than pointer
  // capture on the handle: the route's shape — and so its set of handles —
  // changes mid-drag (a new elbow at a node), which would unmount the very
  // handle being dragged.
  //
  // Deliberately *not* torn down when this component unmounts. With hover
  // emphasis on, leaving the line mid-drag changes the edge's z-index and
  // React Flow re-renders it in another layer — an unmount and remount.
  // Cleaning up there silently ended the drag after its first few pixels.
  // The listeners need nothing from the component (everything is captured
  // when the drag starts), and they always remove themselves on pointerup
  // or pointercancel.
  const endDrag = useRef<(() => void) | null>(null);
  // The label's size, so a segment handle can be kept out from under it.
  const [labelSize, setLabelSize] = useState<[number, number] | null>(null);
  const onLabelSize = useCallback(
    (width: number, height: number) =>
      setLabelSize((old) =>
        old && old[0] === width && old[1] === height ? old : [width, height],
      ),
    [],
  );

  if (!sourceNode || !targetNode || !sourceNode.width || !targetNode.width) {
    return null;
  }

  const bends = data?.waypoints ?? [];
  const pins: Pins = data?.sides ?? {};
  // One implementation for the canvas and `c4 render` (PP-222).
  const {
    path,
    labelX,
    labelY,
    orthogonal,
    route,
  } = edgeGeometry({
    source: rectOf(sourceNode),
    target: rectOf(targetNode),
    lineStyle: data?.pathStyle,
    waypoints: bends,
    curveOffset: data?.curveOffset,
    routing: data?.routing,
    styleRouting: data?.styleRouting,
    sides: pins,
  });

  const animState = data?.animState;
  const hovered = data?.hoverState === "hovered";
  // The hovered edge pops (colour, weight, glow); nothing else changes.
  // Dynamic-view animation still dims future steps. Widths sit above the
  // resting EDGE_WIDTH so emphasis stays visible as that value is tuned.
  const emphasis = hovered
    ? {
        stroke: EDGE_HOVER_COLOUR,
        strokeWidth: EDGE_HOVER_WIDTH,
        filter: "drop-shadow(0 0 3px rgba(25, 118, 210, 0.55))",
      }
    : animState === "active"
      ? { stroke: EDGE_HOVER_COLOUR, strokeWidth: EDGE_HOVER_WIDTH - 0.4 }
      : animState === "future"
        ? { opacity: 0.08 }
        : data?.dimmed
          ? // Upstream fades what lacks the shown perspective to 0.1.
            { opacity: 0.1 }
          : {};
  const edgeStyle = { ...style, ...emphasis };
  // A head the style chose replaces React Flow's own, and takes whatever
  // colour the line has now: a style's, a perspective's or the hover's.
  const kind = asArrowhead(data?.notation?.arrowhead);
  const colour = String(edgeStyle.stroke ?? EDGE_COLOUR);
  const weight = Number(style?.strokeWidth ?? EDGE_WIDTH);
  const head = kind ? arrowheadMarker(kind, colour, weight) : null;
  const end = kind ? (head ? `url(#${String(head.attrs.id)})` : undefined) : markerEnd;

  /**
   * Start dragging one run of the route. Moves are measured from where
   * the pointer went down against the route as it was then, so the drag
   * is stable however the route reshapes along the way.
   */
  const startSegmentDrag = (
    event: ReactPointerEvent,
    run: Run,
    snapshot: Pt[],
  ) => {
    const onDrag = data?.onSegmentDrag;
    if (!onDrag || event.button !== 0) return;
    event.stopPropagation();
    event.preventDefault();
    const horizontal = run.axis === "h";
    const origin = horizontal ? snapshot[run.start].y : snapshot[run.start].x;
    const from = horizontal ? event.clientY : event.clientX;
    const scale = zoom || 1;
    const snap = data?.snapGrid;
    const onEnd = data?.onSegmentDragEnd;
    const move = (e: PointerEvent) => {
      const now = horizontal ? e.clientY : e.clientX;
      let value = origin + (now - from) / scale;
      if (snap) value = Math.round(value / snap) * snap;
      onDrag(id, dragRun(snapshot, run, value, pins));
    };
    const stop = () => {
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerup", up);
      window.removeEventListener("pointercancel", up);
      endDrag.current = null;
    };
    const up = () => {
      stop();
      onEnd?.();
    };
    endDrag.current?.();
    endDrag.current = stop;
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up);
    window.addEventListener("pointercancel", up);
  };

  /**
   * Start dragging one end of the route onto a side of its node. The
   * pointer is tracked in flow units from the end's own position, and the
   * end snaps to whichever side of the node the pointer is nearest, so
   * the gesture reads as "drag the end where it should attach".
   */
  const startEndDrag = (event: ReactPointerEvent, end: keyof Pins, at: Pt) => {
    const onSide = data?.onSideDrag;
    const node = end === "source" ? sourceNode : targetNode;
    if (!onSide || !node || event.button !== 0) return;
    event.stopPropagation();
    event.preventDefault();
    const rect = rectOf(node);
    const from = { x: event.clientX, y: event.clientY };
    const scale = zoom || 1;
    const onEnd = data?.onSegmentDragEnd;
    let current = pins[end];
    const move = (e: PointerEvent) => {
      const side = nearestSide(rect, {
        x: at.x + (e.clientX - from.x) / scale,
        y: at.y + (e.clientY - from.y) / scale,
      });
      if (side === current) return;
      current = side;
      onSide(id, end, side);
    };
    const stop = () => {
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerup", up);
      window.removeEventListener("pointercancel", up);
      endDrag.current = null;
    };
    const up = () => {
      stop();
      onEnd?.();
    };
    endDrag.current?.();
    endDrag.current = stop;
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up);
    window.addEventListener("pointercancel", up);
  };

  return (
    <>
      {head ? (
        <defs>
          <Drawing prims={[head]} />
        </defs>
      ) : null}
      <BaseEdge id={id} path={path} markerEnd={end} style={edgeStyle} />
      {data?.marks ? (
        <g opacity={animState === "future" ? 0.08 : data.dimmed ? 0.1 : undefined} pointerEvents="none">
          <Drawing prims={lineMarkPrims(data.marks, path, colour, labelBox(data, { labelX, labelY }))} />
        </g>
      ) : null}
      {orthogonal && data?.onSegmentDrag
        ? segmentRuns(route).map((run, index) => {
            const a = route[run.start];
            const b = route[run.end];
            if (Math.hypot(b.x - a.x, b.y - a.y) < MIN_HANDLE_RUN) return null;
            if (!runIsDraggable(route, run, pins)) return null;
            const horizontal = run.axis === "h";
            const { x: cx, y: cy } = handlePoint(
              a,
              b,
              run,
              hasLabel(data) && labelSize
                ? {
                    x: labelX + (data.labelOffset?.[0] ?? 0),
                    y: labelY + (data.labelOffset?.[1] ?? 0),
                    width: labelSize[0],
                    height: labelSize[1],
                  }
                : undefined,
            );
            return (
              <rect
                key={index}
                className={
                  "edge-segment-handle nodrag nopan export-hidden" +
                  (horizontal ? " edge-segment-handle--h" : " edge-segment-handle--v")
                }
                data-run={index}
                x={cx - (horizontal ? 9 : 3)}
                y={cy - (horizontal ? 3 : 9)}
                width={horizontal ? 18 : 6}
                height={horizontal ? 6 : 18}
                rx={3}
                pointerEvents="all"
                onPointerDown={(event) => startSegmentDrag(event, run, route)}
              />
            );
          })
        : null}
      {orthogonal && data?.onSideDrag && route.length > 1
        ? (["source", "target"] as const).map((end) => {
            const at = end === "source" ? route[0] : route[route.length - 1];
            const next = end === "source" ? route[1] : route[route.length - 2];
            // A little way along the line rather than on the border: the
            // nodes layer is above the edges, so a handle centred on the
            // border would be half under its own node — and the target
            // end has the arrowhead there too.
            const length = Math.hypot(next.x - at.x, next.y - at.y) || 1;
            const inset = Math.min(END_HANDLE_INSET, length / 2);
            const cx = at.x + ((next.x - at.x) / length) * inset;
            const cy = at.y + ((next.y - at.y) / length) * inset;
            return (
              <circle
                key={end}
                className={
                  "edge-end-handle nodrag nopan export-hidden" +
                  (pins[end] ? " edge-end-handle--pinned" : "")
                }
                data-end={end}
                cx={cx}
                cy={cy}
                r={5}
                pointerEvents="all"
                onPointerDown={(event) => startEndDrag(event, end, { x: cx, y: cy })}
              >
                <title>
                  {pins[end]
                    ? `Attached to the ${pins[end]} side — drag to another side`
                    : "Drag onto a side of the element to attach there"}
                </title>
              </circle>
            );
          })
        : null}
      {!orthogonal && data?.onWaypointDrag
        ? bends.map(([x, y], index) => (
            <WaypointHandle
              key={index}
              edgeId={id}
              index={index}
              x={x}
              y={y}
              onDrag={data.onWaypointDrag!}
              onDragEnd={data.onWaypointDragEnd}
              onMenu={data.onWaypointMenu}
            />
          ))
        : null}
      {data && hasLabel(data) ? (
        <EdgeLabelRenderer>
          <EdgeLabel
            id={id}
            label={data}
            colour={labelColour(data, String(style?.stroke ?? EDGE_COLOUR))}
            x={labelX + (data.labelOffset?.[0] ?? 0)}
            y={labelY + (data.labelOffset?.[1] ?? 0)}
            offset={data.labelOffset}
            animState={animState}
            hovered={hovered}
            dimmed={data.dimmed}
            perspective={data.perspective}
            onHoverChange={data.onHoverChange}
            onDrag={data.onLabelDrag}
            onDragEnd={data.onLabelDragEnd}
            onSize={onLabelSize}
          />
        </EdgeLabelRenderer>
      ) : null}
    </>
  );
}
