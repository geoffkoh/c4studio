import { useEffect } from "react";
import { useStoreApi } from "reactflow";

import { isDiagramBehind, isTypingTarget } from "../shortcuts";

const DIRECTIONS: Record<string, { x: number; y: number; name: string }> = {
  ArrowLeft: { x: -1, y: 0, name: "left" },
  ArrowRight: { x: 1, y: 0, name: "right" },
  ArrowUp: { x: 0, y: -1, name: "up" },
  ArrowDown: { x: 0, y: 1, name: "down" },
};

/** Where React Flow has arrow keys of its own: a box, or the frame it draws
    round several. */
const REACT_FLOW_KEYS = ".react-flow__node, .react-flow__nodesselection";

interface NudgeKeysProps {
  /** Move the selection; where its first box went, or null with none. */
  onNudge: (dx: number, dy: number) => { x: number; y: number } | null;
}

/**
 * Arrow keys nudge the selection: 1px for placement, 10px with Shift to
 * cover ground.
 *
 * React Flow moves a focused box by itself, 5px or 20px at a time and
 * without a save, so there its arrow keys are stopped before it sees them
 * (PP-357). `disableKeyboardA11y` would do that too, but would also take
 * Enter and Escape from a focused box. Its announcement for screen readers
 * is made here instead. Must sit inside the ReactFlow component.
 */
export function NudgeKeys({ onNudge }: NudgeKeysProps) {
  const store = useStoreApi();

  useEffect(() => {
    const nudge = (event: KeyboardEvent) => {
      const direction = DIRECTIONS[event.key];
      if (!direction || event.metaKey || event.ctrlKey || event.altKey) return;
      if (isTypingTarget(event.target) || isDiagramBehind()) return;
      const step = event.shiftKey ? 10 : 1;
      const at = onNudge(direction.x * step, direction.y * step);
      if (!at) return;
      event.preventDefault();
      store.setState({
        ariaLiveMessage: `Moved selected node ${direction.name}. New position, x: ${at.x}, y: ${at.y}`,
      });
    };
    // On the way down, before React Flow; stopping it there also keeps it
    // from the listener below.
    const first = (event: KeyboardEvent) => {
      if (!DIRECTIONS[event.key] || isTypingTarget(event.target)) return;
      if (!(event.target instanceof Element && event.target.closest(REACT_FLOW_KEYS))) return;
      event.stopPropagation();
      nudge(event);
    };
    window.addEventListener("keydown", first, true);
    window.addEventListener("keydown", nudge);
    return () => {
      window.removeEventListener("keydown", first, true);
      window.removeEventListener("keydown", nudge);
    };
  }, [onNudge, store]);

  return null;
}
