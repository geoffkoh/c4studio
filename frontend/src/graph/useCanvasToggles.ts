import { useCallback, useState } from "react";

import {
  ANIMATE_EDGES_STORAGE_KEY,
  HOVER_EMPHASIS_STORAGE_KEY,
  INTERACTION_STORAGE_KEY,
  SNAP_TO_GRID_STORAGE_KEY,
  storedAnimateEdges,
  storedHoverEmphasis,
  storedInteraction,
  storedSnapToGrid,
  type Interaction,
} from "./settings";
import type { Vision } from "./vision";

/** How the canvas reacts to the mouse, each choice kept in this browser. */
export function useCanvasToggles() {
  // Hover emphasis: highlight the hovered relationship, dim the rest.
  const [hoverEmphasis, setHoverEmphasis] = useState<boolean>(storedHoverEmphasis);
  const [hoveredEdgeId, setHoveredEdgeId] = useState<string | null>(null);
  // Marching ants (PP-195): the hovered node's relationships animate.
  const [animateEdges, setAnimateEdges] = useState<boolean>(storedAnimateEdges);
  const [hoveredNodeId, setHoveredNodeId] = useState<string | null>(null);
  const [snapToGrid, setSnapToGrid] = useState<boolean>(storedSnapToGrid);
  const [vision, setVision] = useState<Vision | null>(null);
  const [interaction, setInteraction] =
    useState<Interaction>(storedInteraction);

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

  return {
    hoverEmphasis,
    hoveredEdgeId,
    setHoveredEdgeId,
    animateEdges,
    hoveredNodeId,
    setHoveredNodeId,
    snapToGrid,
    interaction,
    vision,
    setVision,
    handleHoverToggle,
    handleAnimateToggle,
    handleSnapToggle,
    handleInteraction,
    handleInteractionToggle,
  };
}
