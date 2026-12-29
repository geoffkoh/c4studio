import { memo, useCallback, type MouseEvent } from "react";
import {
  EdgeLabelRenderer,
  Handle,
  NodeResizer,
  Position,
  useStore,
  useStoreApi,
  type NodeProps,
} from "reactflow";
import type { ElementMarks, ElementNotation } from "../notation";
import { FindingsMark, type ModelFinding } from "./ModelFindings";

import {
  boundaryLabelColour,
  boundaryLabelPrims,
  boundaryPads,
  boundaryPrims,
  isStyledBoundary,
  labelAtTop,
  titleBackground,
  titlePlatePrims,
  type BoundaryData,
} from "../boundary";
import { CANVAS } from "../colour";
import { boundaryMeta } from "../nodeMetrics";
import { Drawing } from "./Drawing";
import { NodeMarks } from "./NodeMarks";

// A resized boundary must always enclose its children (plus breathing room
// and label space) and never collapse below a sensible floor.
const MIN_WIDTH = 220;
const MIN_HEIGHT = 140;
const CHILD_PAD_X = 28;

// The boundary's interior is pointer-transparent (edges behind it must
// stay hoverable), so its interactive surface is the border: four thin
// strips that select on click and act as drag handles.
const HIT_STRIPS: React.CSSProperties[] = [
  { top: 0, left: 0, right: 0, height: 12 },
  { bottom: 0, left: 0, right: 0, height: 12 },
  { top: 0, bottom: 0, left: 0, width: 12 },
  { top: 0, bottom: 0, right: 0, width: 12 },
];

export interface BoundaryNodeData {
  label: string;
  kind: string;
  technology: string;
  description?: string;
  /** What styles for `Boundary`, `Group` or the element's own tags set
      (PP-364); absent, the dashed grey line. */
  background?: string;
  textColor?: string;
  stroke?: string;
  strokeWidth?: number;
  border?: string;
  /** Percentage, as Structurizr spells it. */
  opacity?: number;
  /** Lacks the shown perspective: the node fades by class, its box by this. */
  faded?: boolean;
  notation?: ElementNotation;
  /** What the element's own `c4studio.*` properties add. */
  marks?: ElementMarks;
  /** What the boundary is: "Software System", "Container", "Deployment Node". */
  boundaryLabel?: string;
  /** Fallback used when the backend sends no boundaryLabel. */
  boundaryType: string;
  /** Set when this boundary is an in-place-expanded element. */
  expanded?: boolean;
  /** Set on group boundaries, which can collapse to a stand-in node. */
  collapsible?: boolean;
  /** Key of the parent view to navigate to on double-click, if any. */
  drillKey?: string;
  drillLabel?: string;
  onToggleExpand?: (id: string, expand: boolean) => void;
  /** Called after the user finishes resizing, so the layout can be saved. */
  onGeometryChange?: () => void;
  /** Model checks this element fails (PP-282) — a deployment node, say. */
  findings?: ModelFinding[];
}

/** As `.perspective-faded` in the Studio's stylesheet, and upstream. */
const PERSPECTIVE_FADE = 0.1;

/** Deepest nesting that keeps parents painted before their children. */
const MAX_DEPTH = 100;

/**
 * A styled boundary's box, below the lines (PP-365).
 *
 * React Flow draws every node above every line, so a fill in the node
 * itself washes over the lines inside the boundary, or hides them, where
 * `c4 render` paints boundaries first. The node stays where it is, with
 * its controls; only the drawing moves, through the one portal React Flow
 * offers inside the viewport, so a PNG or SVG export includes it.
 */
function BoundaryBox({ id, data }: { id: string; data: BoundaryNodeData }) {
  // The box follows the node as it is dragged, resized or tweened. As
  // text, so an unrelated store change does not redraw it.
  const placed = useStore(
    useCallback(
      (state) => {
        const node = state.nodeInternals.get(id);
        if (!node?.width || !node.height || node.hidden) return "";
        let depth = 0;
        for (let at = node.parentNode; at; at = state.nodeInternals.get(at)?.parentNode) depth += 1;
        const { x, y } = node.positionAbsolute ?? node.position;
        return [x, y, node.width, node.height, depth].join(" ");
      },
      [id],
    ),
  );
  if (!placed) return null;
  const [x, y, width, height, depth] = placed.split(" ").map(Number);
  const frame = { x: 0, y: 0, width, height };
  return (
    <EdgeLabelRenderer>
      <svg
        className="boundary__shape"
        data-boundary={id}
        width={width}
        height={height}
        style={{
          transform: `translate(${x}px, ${y}px)`,
          zIndex: Math.min(depth - MAX_DEPTH, -1),
          ...fade(data),
          ...(data.faded ? { opacity: PERSPECTIVE_FADE } : {}),
        }}
        aria-hidden="true"
      >
        <Drawing prims={boundaryPrims(data, frame)} />
      </svg>
    </EdgeLabelRenderer>
  );
}

/** A title at the top, over the lines (PP-397); one at the bottom is text. */
function BoundaryTitle({ id, data, background }: { id: string; data: BoundaryNodeData; background?: string }) {
  const size = useStore(
    useCallback(
      (state) => {
        const node = state.nodeInternals.get(id);
        return node?.width && node.height ? `${node.width} ${node.height}` : "";
      },
      [id],
    ),
  );
  if (!size) return null;
  const [width, height] = size.split(" ").map(Number);
  const box = { x: 0, y: 0, width, height };
  return (
    <svg className="boundary__title" width={width} height={height} aria-hidden="true">
      <Drawing prims={[...titlePlatePrims(data, box, background), ...boundaryLabelPrims(data, box)]} />
    </svg>
  );
}

/** A style's opacity, over the whole boundary. */
const fade = ({ opacity }: BoundaryNodeData): React.CSSProperties =>
  opacity !== undefined && opacity < 100 ? { opacity: Math.max(0, opacity) / 100 } : {};

/**
 * The C4 boundary, dashed unless a style says otherwise, that groups the
 * scoped element's children (also used for deployment nodes, the enterprise, and in-place-expanded
 * elements). Sized by the layout (via node style); the label sits
 * bottom-left per Structurizr convention.
 *
 * The interior is pointer-transparent so relationships routed behind the
 * box stay hoverable; the border strips and the label are the interactive
 * surface — click to select (showing resize handles that always enclose
 * the children), drag to move. The view's own boundary drills up a level
 * on double-click; expanded elements show a − control to collapse.
 */
function BoundaryNodeComponent({ id, data, selected }: NodeProps<BoundaryNodeData>) {
  const meta = boundaryMeta(data);
  const collapsible = Boolean(
    (data.expanded || data.collapsible) && data.onToggleExpand,
  );
  const store = useStoreApi();

  // Selecting must not depend on React Flow's wrapper hit-testing (the
  // wrapper is pointer-transparent), so the border/label select explicitly.
  const select = useCallback(() => {
    const { addSelectedNodes } = store.getState();
    addSelectedNodes([id]);
  }, [store, id]);

  // Minimum size that keeps every (possibly dragged) child inside.
  const minSize = useStore(
    useCallback(
      (state) => {
        let width = MIN_WIDTH;
        let height = MIN_HEIGHT;
        const { bottom } = boundaryPads(state.nodeInternals.get(id)?.data ?? {});
        state.nodeInternals.forEach((node) => {
          if (node.parentNode !== id) return;
          width = Math.max(
            width,
            node.position.x + (node.width ?? 0) + CHILD_PAD_X,
          );
          height = Math.max(
            height,
            node.position.y + (node.height ?? 0) + bottom,
          );
        });
        return { width, height };
      },
      [id],
    ),
    (a, b) => a.width === b.width && a.height === b.height,
  );

  // The colour its title is on, the boundaries it is in included.
  const background = useStore(
    useCallback(
      (state) => {
        const chain: BoundaryData[] = [];
        for (let at = state.nodeInternals.get(id); at; at = state.nodeInternals.get(at.parentNode ?? "")) {
          chain.unshift(at.data);
        }
        return titleBackground(chain, CANVAS);
      },
      [id],
    ),
  );

  const styled = isStyledBoundary(data);
  const top = labelAtTop(data);

  const handleCollapse = (event: MouseEvent) => {
    event.stopPropagation();
    data.onToggleExpand?.(id, false);
  };

  const hint = data.drillKey
    ? `Double-click to go up to ${data.drillLabel ?? "the parent view"}`
    : "Click the border to select and resize";

  return (
    <div
      className={"boundary" + (styled || top ? " boundary--drawn" : "")}
      style={fade(data)}
      title={hint}
    >
      {styled || top ? <BoundaryBox id={id} data={data} /> : null}
      <NodeResizer
        isVisible={selected}
        minWidth={minSize.width}
        minHeight={minSize.height}
        lineClassName="boundary__resize-line"
        handleClassName="boundary__resize-handle"
        onResizeEnd={() => data.onGeometryChange?.()}
      />
      {HIT_STRIPS.map((style, index) => (
        <div
          key={index}
          className="boundary__hit"
          style={style}
          onClick={select}
        />
      ))}
      {top ? (
        <>
          <BoundaryTitle id={id} data={data} background={background} />
          {/* The words are in the drawing; this is what can be grabbed. */}
          <div className="boundary__label boundary__label--top" onClick={select} aria-label={data.label} />
        </>
      ) : (
        <div
          className="boundary__label"
          style={{
            ...(styled ? { color: boundaryLabelColour(data) } : {}),
            backgroundColor: background,
          }}
          onClick={select}
        >
          {data.label}
          {meta ? <span className="boundary__type">[{meta}]</span> : null}
        </div>
      )}
      {/* A relationship can end at a group (PP-289, a CALM ecosystem).
          React Flow draws an edge only between handles; these are
          invisible, and the floating edge takes its geometry from the
          boundary's box, not from them. */}
      <Handle
        type="target"
        position={Position.Top}
        isConnectable={false}
        style={HIDDEN_HANDLE}
      />
      <Handle
        type="source"
        position={Position.Bottom}
        isConnectable={false}
        style={HIDDEN_HANDLE}
      />
      <NodeMarks id={id} data={data} boundary />
      <FindingsMark findings={data.findings} boundary />
      {collapsible ? (
        <button
          className="toggle boundary__collapse export-hidden"
          title={data.expanded ? "Collapse back in place" : "Collapse group"}
          onClick={handleCollapse}
          onDoubleClick={(event) => event.stopPropagation()}
        >
          −
        </button>
      ) : null}
    </div>
  );
}

const HIDDEN_HANDLE = { opacity: 0, pointerEvents: "none" } as const;

export const BoundaryNode = memo(BoundaryNodeComponent);
