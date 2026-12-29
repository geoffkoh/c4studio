import {
  asLayoutEngine,
  ExportButtons,
  type LayoutEngine,
} from "@c4studio/diagram-core";
import { SNAP_GRID, type EdgeStyle, type Interaction } from "../graph/settings";
import type { useCanvasToggles } from "../graph/useCanvasToggles";
import { VISION_KEYS, VISIONS, type Vision } from "../graph/vision";
import type { GraphData, ImpactResult, ViewInfo } from "../types";
import { LayoutsMenu, type LayoutsApi } from "./LayoutsMenu";
import { ToolbarMenu } from "./ToolbarMenu";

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

const INTERACTIONS: { value: Interaction; label: string }[] = [
  { value: "pan", label: "Pan" },
  { value: "select", label: "Select" },
];

interface GraphToolbarProps {
  view: ViewInfo;
  payload: GraphData | null;
  toggles: ReturnType<typeof useCanvasToggles>;
  edgeStyle: EdgeStyle;
  handleEdgeStyle: (style: EdgeStyle) => void;
  handleResetLayout: (engine?: LayoutEngine) => void;
  /** Named layouts (PP-197); the menu is shown only when given. */
  layouts?: LayoutsApi;
  flushLayout: () => Promise<boolean>;
  handleLayoutApplied: () => void;
  layoutState: "idle" | "saved" | "failed";
  /** Whether there is a details card to open. */
  details: boolean;
  detailsOpen: boolean;
  detailsHint: boolean;
  handleDetailsToggle: () => void;
  impact: ImpactResult | null;
  setImpact: (impact: ImpactResult | null) => void;
  handleClearImpact: () => void;
  perspectiveNames: string[];
  activePerspective: string | null;
  setPerspective: (name: string | null) => void;
}

/** The row of controls over the canvas. */
export function GraphToolbar({
  view,
  payload,
  toggles,
  edgeStyle,
  handleEdgeStyle,
  handleResetLayout,
  layouts,
  flushLayout,
  handleLayoutApplied,
  layoutState,
  details,
  detailsOpen,
  detailsHint,
  handleDetailsToggle,
  impact,
  setImpact,
  handleClearImpact,
  perspectiveNames,
  activePerspective,
  setPerspective,
}: GraphToolbarProps) {
  const {
    hoverEmphasis,
    animateEdges,
    snapToGrid,
    interaction,
    vision,
    setVision,
    handleHoverToggle,
    handleAnimateToggle,
    handleSnapToggle,
    handleInteraction,
  } = toggles;
  return (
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
      <ToolbarMenu label="View" title="How the diagram reacts to the mouse, and seeing it in other colours">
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
        <label className="edge-style__title" htmlFor="vision-picker">
          Seen in
        </label>
        <select
          id="vision-picker"
          className={
            "edge-style__select" + (vision !== null ? " edge-style__select--active" : "")
          }
          title="Preview the diagram in greyscale or with a colour-vision deficiency. Exports keep their colours"
          value={vision ?? ""}
          onChange={(event) => setVision((event.target.value || null) as Vision | null)}
        >
          <option value="">Full colour</option>
          {VISION_KEYS.map((key) => (
            <option key={key} value={key}>
              {VISIONS[key].label}
            </option>
          ))}
        </select>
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
      {vision !== null ? (
        <>
          <span className="edge-style__divider" />
          <span className="impact-chip" role="status">
            Preview: <strong>{VISIONS[vision].label}</strong>
            <button
              className="impact-chip__clear"
              aria-label="Back to full colour"
              title="Back to full colour"
              onClick={() => setVision(null)}
            >
              ×
            </button>
          </span>
        </>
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
  );
}
