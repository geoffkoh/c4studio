import { memo, useCallback, type CSSProperties, type MouseEvent } from "react";
import {
  Handle,
  NodeResizer,
  Position,
  useStore,
  useStoreApi,
  type NodeProps,
} from "reactflow";
import type { ElementMarks, ElementNotation } from "../notation";
import { isDrawn, nodeShapePrims, } from "../shapes";
import { Drawing } from "./Drawing";
import { NodeMarks } from "./NodeMarks";
import { perspectiveInset } from "../marks";
import { fitMono, MONO } from "../badges";
import { inkOnCanvas } from "../colour";
import { outlineOf, type Box } from "../outlines";
import { ringPrim } from "../ring";
import { tagPrims } from "../tags";
import { FindingsMark, type ModelFinding } from "./ModelFindings";

import {
  nodeWidth,
  ID_SIZE,
  lastPiece,
  RING_GAP,
  RING_SIZE,
  TAG_GAP,
  tagsHeight,
  PERSON_HEAD_DROP,
  metaLine,
  nodeContentHeight,
  nodeDrawnBox,
  nodeInsets,
  nodeTooltip,
  nodeTypography,
  shapeSize,
  textWidth,
  labelInset,
  shapeBox,
  textBelow,
  UNDER_GAP,
  underIcon,
  iconRoom,
  ICON_MARGIN_BOTTOM,
  ICON_MARGIN_TOP,
} from "../nodeMetrics";

/** The active perspective as it applies to one item (PP-173). */
export interface PerspectiveBadge {
  name: string;
  description: string;
  value: string;
}

/** Colour used when the backend supplies no palette colour for a kind. */
const FALLBACK_COLOR = "#78909c";

export interface ElementNodeData {
  label: string;
  kind: string;
  color: string | null;
  technology: string;
  description: string;
  tags: string[];
  /** Tag-based style overrides from the DSL styles block or a theme. */
  textColor?: string;
  shape?: string;
  /** False when an element style declares `metadata false`. */
  showMetadata?: boolean;
  /** Icon image URL (e.g. a cloud-provider service logo from a theme). */
  icon?: string;
  /** `Bottom` or `Left`; over the text without it (PP-235). */
  iconPosition?: string;
  /** Paint the icon in this one colour (PP-234), keeping its shape. */
  iconTint?: string;
  /** Outline from the element style: "Solid" | "Dashed" | "Dotted". */
  border?: string;
  stroke?: string;
  strokeWidth?: number;
  /** Percentage, as Structurizr spells it. */
  opacity?: number;
  /** What `c4studio.*` keys in the element's styles ask for (PP-363). */
  notation?: ElementNotation;
  /** What the element's own `c4studio.*` properties add. */
  marks?: ElementMarks;
  /** Key of the view this node drills into on double-click, if any. */
  drillKey?: string;
  /** Label of the drill target, used for the hover hint. */
  drillLabel?: string;
  /** Whether this container can be expanded in place. */
  expandable?: boolean;
  /** Callback wired by the graph pane to expand/collapse this node. */
  onToggleExpand?: (id: string, expand: boolean) => void;
  /** Set while a perspective is shown and this element carries it. */
  perspective?: PerspectiveBadge;
  /** The element's own properties, without `c4studio.*` settings. */
  properties?: Record<string, string>;
  /** The badge's colour from a `c4studio.badge` style property (PP-208);
      otherwise it takes the element's text colour. */
  badgeColor?: string;
  /** Wired by a surface with a details card: the node then shows a
      properties badge that opens it (PP-207). Absent in exports and the
      headless renderer, which draw the diagram and nothing to click. */
  onShowDetails?: (id: string) => void;
  /** The size a Structurizr JSON layout placed this element at (PP-220);
      absent, the box is sized by its text. */
  boxSize?: { width: number; height: number };
  /** Structurizr's base text size for an element its JSON layout placed
      (PP-228); absent, the stylesheet's sizes apply. */
  fontSize?: number;
  styleFontSize?: number;
  /** The style's own size, where the shape keeps it (PP-401). */
  styleSize?: { width?: number; height?: number };
  /** Wired by a surface that saves layouts: the node can then be resized
      (PP-224), and this is called when a resize ends. */
  onGeometryChange?: () => void;
  /** Model checks this element fails (PP-282), marked on the box. */
  findings?: ModelFinding[];
}

/** Narrowest a box can be resized to; its height floor is its text's. */
const MIN_ELEMENT_WIDTH = 100;

/** Hover text for a perspective badge: its name, description and value. */
export function perspectiveHint(perspective: PerspectiveBadge): string {
  const head = perspective.value
    ? `${perspective.name}: ${perspective.value}`
    : perspective.name;
  return perspective.description ? `${head}\n${perspective.description}` : head;
}

/**
 * Black or white, whichever reads on `colour` — by relative luminance, so
 * yellow takes black and navy takes white. `null` for anything but a hex
 * colour, where the caller falls back to the box's own colour.
 */
export function readableOn(colour: string): string | null {
  const hex = /^#([0-9a-f]{3}|[0-9a-f]{6})$/i.exec(colour.trim())?.[1];
  if (!hex) return null;
  const full = hex.length === 3 ? [...hex].map((c) => c + c).join("") : hex;
  const [r, g, b] = [0, 2, 4].map((i) => {
    const v = parseInt(full.slice(i, i + 2), 16) / 255;
    return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b > 0.179 ? "#1c2530" : "#ffffff";
}

/**
 * A tinted icon: the image as an alpha mask over a fill of `tint`, so its
 * shape survives and its colours do not. Inline rather than a class, as
 * the image differs per node; html-to-image copies it into exports.
 */
function tintStyle(icon: string, tint: string): CSSProperties {
  const mask = `url("${icon.replace(/"/g, "%22")}") center / contain no-repeat`;
  return { backgroundColor: tint, mask, WebkitMask: mask };
}

/**
 * How big the node came out, in the canvas's own units: the drawing behind
 * a box follows its text, which the browser lays out. Until it has been
 * measured, the size the metrics expect.
 */
function useMeasured(id: string, data: ElementNodeData, wanted: boolean) {
  const key = useStore(
    useCallback(
      (state) => {
        const node = wanted ? state.nodeInternals.get(id) : undefined;
        return node?.width && node.height ? `${node.width}x${node.height}` : "";
      },
      [id, wanted],
    ),
  );
  if (!wanted) return null;
  const { above } = nodeInsets(data);
  const [width, height] = key
    ? key.split("x").map(Number)
    : [nodeWidth(data), nodeDrawnBox(data).height];
  // From the box's corner: a person's head is above it.
  const shape = shapeBox(data, { x: 0, y: 0, width, height });
  return { ...shape, y: shape.y - above };
}

/** The box as `c4 render` draws it, behind the node's text (PP-363). */
function DrawnShape({
  data,
  box,
  fill,
}: {
  data: ElementNodeData;
  box: Box;
  fill: string;
}) {
  return (
    <svg
      className="node__shape"
      width={box.width}
      height={box.height}
      style={{ left: box.x, top: box.y }}
      aria-hidden="true"
    >
      <Drawing prims={nodeShapePrims(data, { ...box, x: 0, y: 0 }, fill)} />
    </svg>
  );
}

/** The name with a ring after it, which wraps with its last word. */
function ProposedName({ name }: { name: string }) {
  const [before, last] = lastPiece(name);
  return (
    <>
      {before}
      <span className="node__proposed">
        {last}
        <svg width={RING_SIZE} height={RING_SIZE} style={{ marginLeft: RING_GAP }}>
          <Drawing prims={[ringPrim(0, RING_SIZE / 2, "currentColor")]} />
        </svg>
      </span>
    </>
  );
}

/** Padding for a drawn box: the room the metrics leave round the text,
    since there is no CSS border to take its share. */
function drawnStyle(
  data: ElementNodeData,
  width: number,
  isPerson: boolean,
  shape: Box | null,
): CSSProperties {
  const { border, padBottom, above, minHeight, ...rest } = nodeInsets(data);
  // Under the shape, however tall a resize has made it.
  const padTop = shape && textBelow(data) ? shape.height + UNDER_GAP : rest.padTop;
  const beside = iconRoom(data);
  const side = (width - textWidth(data, width) - beside) / 2;
  const controls = outlineOf(data.shape)?.controls;
  return {
    width,
    padding: `${border + padTop}px ${side}px ${border + padBottom}px ${side + beside}px`,
    ...(isPerson ? {} : { marginTop: above }),
    // What the corner buttons keep clear of (`index.css`).
    ...(controls
      ? {
          "--corner-left": `${controls.left}px`,
          "--corner-right": `${controls.right}px`,
          "--corner-top": `${controls.top ?? 0}px`,
        }
      : {}),
    ...(minHeight
      ? { minHeight, display: "flex", flexDirection: "column", justifyContent: "center" }
      : {}),
  };
}

/** An icon at the left of the text, level with its middle (PP-235). */
function besideStyle(data: ElementNodeData, width: number, room: number): CSSProperties {
  const { border, padTop, padBottom } = nodeInsets(data);
  return {
    position: "absolute",
    margin: "auto 0",
    left: (width - textWidth(data, width) - room) / 2,
    top: border + padTop,
    bottom: border + padBottom,
  };
}

/** CSS modifier class per Structurizr shape; unlisted shapes use the default. */
const SHAPE_CLASSES: Record<string, string> = {
  Box: "node--box",
  Cylinder: "node--cylinder",
  Bucket: "node--cylinder",
  Circle: "node--circle",
  Ellipse: "node--circle",
  Pipe: "node--pipe",
  Hexagon: "node--hexagon",
  Folder: "node--folder",
  MobileDevicePortrait: "node--mobile-portrait",
  MobileDeviceLandscape: "node--mobile-landscape",
};

/**
 * Custom React Flow node coloured by its element kind (or the workspace's
 * tag-based styles when defined). People render with the conventional C4
 * silhouette (head circle above the box); styled shapes (cylinder for
 * datastores, box, circle, pipe) render via CSS modifiers. All elements
 * show their `[Kind: technology]` metadata and description. Nodes with a
 * drill target open it on double-click; expandable containers show a ＋
 * control that expands them in place.
 */
function ElementNodeComponent({ id, data, selected }: NodeProps<ElementNodeData>) {
  const store = useStoreApi();
  // The node's own size when it has one — resized here, or placed by a
  // JSON layout — read from the store so the box follows a resize as it
  // happens. A string, so the selector's result compares by value.
  const sizeKey = useStore(
    useCallback(
      (state) => {
        const style = state.nodeInternals.get(id)?.style;
        const width = Number(style?.width);
        const height = Number(style?.height);
        return width > 0 && height > 0 ? `${width}x${height}` : "";
      },
      [id],
    ),
  );
  const [liveWidth, liveHeight] = sizeKey.split("x").map(Number);
  const size = sizeKey ? { width: liveWidth, height: liveHeight } : data.boxSize;
  const background = data.color ?? FALLBACK_COLOR;
  const isPerson =
    data.shape === "Person" ||
    data.shape === "Robot" ||
    (data.shape === undefined && data.kind.startsWith("person"));
  const shapeClass = (!isPerson && SHAPE_CLASSES[data.shape ?? ""]) || "";
  // Outline properties, matching what the SVG emitter draws so the viewer
  // and an exported diagram agree (PP-107). A border is only meaningful
  // with a width, so setting one implies a visible edge.
  const drawn = isDrawn(data);
  const below = textBelow(data);
  const measured = useMeasured(id, data, drawn);
  const outline: CSSProperties = drawn
    ? {}
    : data.border || data.stroke || data.strokeWidth !== undefined
        ? {
            borderStyle: (data.border ?? "Solid").toLowerCase(),
            borderWidth: data.strokeWidth ?? 1,
            borderColor: data.stroke || "rgba(0,0,0,0.35)",
          }
        : {};
  const drillable = Boolean(data.drillKey);
  const expandable = Boolean(data.expandable && data.onToggleExpand);
  // Boxes size themselves to their text, so anything still clipped is long
  // prose; hovering is how you read the rest of it.
  const overflow = nodeTooltip(data);
  const drillHint = drillable
    ? `Double-click to open ${data.drillLabel ?? "view"}`
    : null;
  const perspectiveText = data.perspective ? perspectiveHint(data.perspective) : null;
  const hint =
    [perspectiveText, overflow, drillHint].filter(Boolean).join("\n\n") ||
    undefined;

  // An element Structurizr placed is drawn in its type, centred in the
  // box, as Structurizr draws it (PP-228); the rest keep the stylesheet's.
  const type = data.fontSize || data.styleFontSize ? nodeTypography(data) : null;
  // The width its text has, for what is drawn among it.
  const column = textWidth(data, size?.width ?? nodeWidth(data));
  const typeStyle = (fontSize?: number, marginTop?: number): CSSProperties | undefined =>
    type ? { fontSize, marginTop } : undefined;
  // Drawn as chosen, not faded as the name's colour is for this text.
  const secondary = data.notation?.secondaryColor;
  const second: CSSProperties | undefined = secondary
    ? { color: below ? inkOnCanvas(secondary) : secondary, opacity: 1 }
    : undefined;
  const beside = iconRoom(data);
  // In the shape, when the text is under it.
  const iconSize = below && measured ? underIcon(measured) : 0;
  const iconStyle: CSSProperties | undefined = below && measured
    ? {
        position: "absolute",
        margin: 0,
        width: iconSize,
        height: iconSize,
        left: measured.x + (measured.width - iconSize) / 2,
        top: measured.y + (measured.height - iconSize) / 2,
      }
    : beside
      ? besideStyle(data, size?.width ?? nodeWidth(data), beside)
      : data.iconPosition === "Bottom"
        ? { margin: `${ICON_MARGIN_BOTTOM}px auto ${ICON_MARGIN_TOP}px` }
        : undefined;

  const handleExpand = (event: MouseEvent) => {
    event.stopPropagation();
    data.onToggleExpand?.(id, true);
  };

  const propertyCount = Object.keys(data.properties ?? {}).length;
  // A solid chip in the text colour, which already contrasts with the box,
  // unless a style chose one; the "i" in whichever of black or white reads
  // on the chip, so a chosen colour can never hide its own glyph (PP-208).
  const chip = data.badgeColor || data.textColor || "#ffffff";
  const showBadge = propertyCount > 0 && Boolean(data.onShowDetails);
  const handleDetails = (event: MouseEvent) => {
    event.stopPropagation();
    data.onShowDetails?.(id);
  };

  const icon =
    data.icon && data.iconTint ? (
      // The image is the mask, the tint its fill: a one-colour glyph
      // takes the box's colour instead of staying black (PP-234).
      <span
        className="node__icon node__icon--tint"
        style={{ ...tintStyle(data.icon, data.iconTint), ...iconStyle }}
      />
    ) : data.icon ? (
      <img className="node__icon" src={data.icon} alt="" loading="lazy" style={iconStyle} />
    ) : null;

  const box = (
    <div
      className={
        "node" +
        (isPerson ? " node--person" : "") +
        (drawn ? " node--drawn" : shapeClass ? ` ${shapeClass}` : "") +
        (drillable ? " node--drillable" : "") +
        (expandable ? " node--expandable" : "") +
        (data.marks?.glyph?.state ? " node--glyph-right" : "") +
        (data.marks?.glyph?.change ? " node--glyph-left" : "")
      }
      style={{
        ...(drawn
          ? // A size of its own replaces the least its style asks for.
            drawnStyle(
              size && !shapeSize(data) ? { ...data, styleSize: undefined } : data,
              size?.width ?? nodeWidth(data),
              isPerson,
              measured,
            )
          : { background }),
        color: below ? inkOnCanvas(data.textColor) : data.textColor || undefined,
        ...outline,
        ...(data.opacity !== undefined && data.opacity < 100
          ? { opacity: Math.max(0, data.opacity) / 100 }
          : {}),
        ...(size
          ? {
              width: size.width,
              // Less what rises above the box: a head, a cap, a title bar.
              height: size.height - nodeInsets(data).above,
              boxSizing: "border-box" as const,
            }
          : {}),
        ...((data.fontSize || beside) && !below
          ? {
              display: "flex",
              flexDirection: "column" as const,
              justifyContent: "center",
            }
          : {}),
      }}
      title={hint}
    >
      {measured ? <DrawnShape data={data} box={measured} fill={background} /> : null}
      <Handle type="target" position={Position.Top} />
      {data.iconPosition === "Bottom" ? null : icon}
      {data.marks?.labelId ? (
        <div
          className="node__id"
          style={{ fontFamily: MONO, paddingInline: labelInset(data) || undefined, ...second }}
          title={data.marks.labelId}
        >
          {fitMono(data.marks.labelId, ID_SIZE, column - 2 * labelInset(data))}
        </div>
      ) : null}
      <div
        className="node__label"
        style={{ ...typeStyle(type?.label), paddingInline: labelInset(data) || undefined }}
      >
        {data.marks?.proposed ? <ProposedName name={data.label} /> : data.label}
      </div>
      {metaLine(data) ? (
        <div className="node__kind" style={{ ...typeStyle(type?.meta, type?.metaGap), ...second }}>
          {metaLine(data)}
        </div>
      ) : null}
      {data.marks?.tags ? (
        <svg
          className="node__tags"
          width={column}
          height={tagsHeight(data.marks.tags, column)}
          style={{ marginTop: TAG_GAP }}
        >
          <Drawing prims={tagPrims(data.marks.tags, column / 2, 0, column)} />
        </svg>
      ) : null}
      {data.description ? (
        <div
          className="node__desc"
          style={{ ...typeStyle(type?.description, type?.descriptionGap), ...second }}
        >
          {data.description}
        </div>
      ) : null}
      {data.iconPosition === "Bottom" ? icon : null}
      {drillable ? <div className="node__drill export-hidden">⊕</div> : null}
      {data.perspective ? (
        // Absolutely placed on the border, so it never changes the size
        // the layout measured the box at.
        <div className="node__perspective" style={{ left: perspectiveInset(data, measured ?? undefined) }}>
          {data.perspective.value || data.perspective.name}
        </div>
      ) : null}
      {expandable ? (
        <button
          className="toggle node__expand export-hidden"
          title={data.kind === "group" ? "Expand group" : "Expand components in place"}
          onClick={handleExpand}
          onDoubleClick={(event) => event.stopPropagation()}
        >
          ＋
        </button>
      ) : null}
      {showBadge ? (
        // `nodrag` so a press here is a click, not the start of a drag;
        // `export-hidden` so a PNG or SVG export leaves it out.
        <button
          className="node__properties nodrag export-hidden"
          style={{ background: chip, color: readableOn(chip) ?? background }}
          title={`${propertyCount} ${propertyCount === 1 ? "property" : "properties"} — show details`}
          aria-label={`Show ${propertyCount} ${propertyCount === 1 ? "property" : "properties"} of ${data.label}`}
          onClick={handleDetails}
          onDoubleClick={(event) => event.stopPropagation()}
        >
          i
        </button>
      ) : null}
      <Handle type="source" position={Position.Bottom} />
    </div>
  );

  // Never smaller than its own text at the width it is being given, so a
  // narrower box wraps tighter rather than clipping (PP-224). The floor
  // depends on the width, and `minHeight` is only the floor of the width
  // the drag started at: a corner dragged in both directions at once got
  // under it. So each step is clamped to its own width's floor, keeping
  // the edge opposite the one being dragged where it is. React Flow calls
  // `onResize` before it applies the step, so the clamp is queued after.
  const textFloor = (width: number) =>
    nodeContentHeight(data, width) + (isPerson ? PERSON_HEAD_DROP : 0);
  const resizable = Boolean(data.onGeometryChange);
  const handleResize = (
    _event: unknown,
    params: { x: number; y: number; width: number; height: number; direction: number[] },
  ) => {
    const floor = textFloor(params.width);
    if (params.height >= floor) return;
    // The top edge is moving when the step moves the node's position.
    const before = store.getState().nodeInternals.get(id)?.position;
    const fromTop = before !== undefined && params.y !== before.y;
    queueMicrotask(() =>
    store.getState().triggerNodeChanges([
      {
        id,
        type: "dimensions",
        dimensions: { width: params.width, height: floor },
        updateStyle: true,
        resizing: true,
      },
      ...(fromTop
        ? [
            {
              id,
              type: "position" as const,
              position: { x: params.x, y: params.y - (floor - params.height) },
            },
          ]
        : []),
    ]),
    );
  };
  const resizer = resizable ? (
    <NodeResizer
      isVisible={selected}
      minWidth={MIN_ELEMENT_WIDTH}
      minHeight={textFloor(size?.width ?? nodeWidth(data))}
      onResize={handleResize}
      lineClassName="node-resize__line"
      handleClassName="node-resize__handle"
      onResizeEnd={() => data.onGeometryChange?.()}
    />
  ) : null;

  // Beside the box, not in it: a shape drawn with a clip-path (the
  // hexagon) would clip anything inside, the mark included (PP-282).
  const mark = (
    <>
      <NodeMarks id={id} data={data} />
      <FindingsMark findings={data.findings} />
    </>
  );

  if (!isPerson) {
    return (
      <>
        {resizer}
        {box}
        {mark}
      </>
    );
  }

  return (
    <>
      {resizer}
      <div className="person">
        <div
          className="person__head"
          // Drawn with the box, but still the room the head takes.
          style={drawn ? { visibility: "hidden" } : { background }}
        />
        {box}
      </div>
      {mark}
    </>
  );
}

export const ElementNode = memo(ElementNodeComponent);
