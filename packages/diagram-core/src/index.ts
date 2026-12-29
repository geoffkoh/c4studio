/**
 * The renderer-agnostic half of a c4studio diagram.
 *
 * Everything here is driven by the graph JSON the Python side emits
 * (`c4studio.graph.view_graph`) and knows nothing about the web app:
 * no API calls, no app state, no view navigation. That is what lets the
 * same code back the Studio SPA, the headless SVG renderer and the
 * embedded surfaces (Confluence, github.dev).
 *
 * The layout entry point is **async** because one of its two engines,
 * ELK, is (PP-277); dagre is synchronous inside.
 */

export {
  layoutGraph,
  layoutGraphWithRoutes,
  withLayoutRoute,
  withoutLayoutRoute,
  normalizeStoredPositions,
  needsAutoLayout,
  chromePlacement,
  NODE_WIDTH,
  NODE_HEIGHT,
  ICON_ALLOWANCE,
  asLayoutEngine,
  LAYOUT_ENGINES,
  type LayoutEngine,
  type LayoutOptions,
  type LayoutResult,
  type EdgeRoute,
  type RoutedEdgeFields,
  type RankDirection,
  type Spacing,
} from "./layout";
export { type ElkEngine, type ElkLoader } from "./layoutElk";
export {
  EDGE_PAINT,
  EDGE_COLOUR,
  EDGE_WIDTH,
  EDGE_LINE_STYLE,
  EDGE_ARROW_SIZE,
  EDGE_HOVER_COLOUR,
  EDGE_HOVER_WIDTH,
  EDGE_HOVER_MARKER,
  edgePaint,
  type EdgeLineStyle,
  type EdgePaintOverrides,
} from "./edgePaint";
export {
  nodeBox,
  nodeContentHeight,
  nodeHeight,
  nodeTextLines,
  nodeTooltip,
  metaLine,
  wrap,
  NODE_MIN_HEIGHT,
  PERSON_MIN_HEIGHT,
  LABEL_MAX_LINES,
  META_MAX_LINES,
  DESC_MAX_LINES,
  type NodeTextData,
} from "./nodeMetrics";
export { insertionIndex } from "./waypoints";
export {
  asEdgeRouting,
  asLineStyle,
  curveOffsets,
  edgeGeometry,
  type EdgeRouting,
  LINE_STYLES,
  type LineStyle,
} from "./edgePath";
export {
  dragRun,
  handlePoint,
  insertStep,
  nearestRun,
  nearestSide,
  orthogonalPath,
  orthogonalRoute,
  routeBends,
  routeLabelPoint,
  runIsDraggable,
  segmentRuns,
  type LabelBox,
  type Pins,
  type Pt,
  type Rect,
  type Run,
  type Side,
} from "./orthogonal";
export {
  align,
  distribute,
  nudge,
  type AlignMode,
  type Box,
  type DistributeMode,
  type Moves,
} from "./align";
export { exportDiagram, type ExportFormat } from "./export";
export {
  applyPerspective,
  perspectiveLegendEntries,
  withLiveValue,
  type LiveValues,
  type Perspective,
} from "./perspective";
export {
  renderSvg,
  type GraphPayload,
  type GraphPayloadEdge,
  type GraphPayloadNode,
  type RenderOptions,
} from "./svg";
export {
  ElementNode,
  type ElementNodeData,
  type PerspectiveBadge,
} from "./components/ElementNode";
export { BoundaryNode, type BoundaryNodeData } from "./components/BoundaryNode";
export {
  FindingsMark,
  worstSeverity,
  type ModelFinding,
} from "./components/ModelFindings";
export { FloatingEdge, type FloatingEdgeData } from "./components/FloatingEdge";
export { ExportButtons } from "./components/ExportButtons";
export {
  ChromeNode,
  CHROME_PREFIX,
  isChromeNode,
  type ChromeNodeData,
  type LegendEntryData,
} from "./components/ChromeNode";
export { noteLine, noteMarker, type MergedNote, type MergedRelationship } from "./notes";
export { LOGO_GAP, LOGO_HEIGHT, logoWidth, type WorkspaceLogo } from "./logo";
export type {
  ElementMarks,
  ElementNotation,
  RelationshipMarks,
  RelationshipNotation,
} from "./notation";
export { badgeColour } from "./badges";
export { type BadgeColours } from "./notation";
export { inkOn } from "./colour";
export { HatchDefs } from "./components/HatchDefs";
export { dashPaint } from "./drawing";
