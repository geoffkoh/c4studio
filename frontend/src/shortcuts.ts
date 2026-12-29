// Shared helpers for keyboard shortcut handling.

/** Whether a key event originated in a text-entry element and must be ignored. */
export function isTypingTarget(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false;
  return (
    target.tagName === "INPUT" ||
    target.tagName === "TEXTAREA" ||
    target.tagName === "SELECT" ||
    target.isContentEditable
  );
}

/** Whether the diagram is behind the editor's tab (PP-394), where its keys
    would change something out of sight. */
export function isDiagramBehind(): boolean {
  return document.querySelector(".split__pane--behind .react-flow") !== null;
}

/** Mouse gestures shown by the `?` help overlay alongside the keys. */
export const GESTURES: readonly { keys: string; action: string }[] = [
  { keys: "Drag", action: "Pan, or select in a box — whichever mode is on" },
  { keys: "Shift + drag", action: "Select in a box (either mode)" },
  { keys: "⌘ / Ctrl + click", action: "Add / remove one node from the selection" },
  { keys: "Middle drag", action: "Pan the diagram" },
  { keys: "Right-click edge", action: "Bend points menu for a relationship" },
  {
    keys: "Drag a line's handle",
    action: "Re-route a relationship (Step / Smooth step)",
  },
  {
    keys: "Double-click a step line",
    action: "Add a step there; drag it flat to remove it",
  },
  {
    keys: "Drag a line's end",
    action: "Attach it to another side of the element",
  },
  { keys: "Click an element's ⓘ", action: "Show its properties in the details card" },
  { keys: "Scroll", action: "Zoom in pan mode, pan in select mode" },
  { keys: "Pinch", action: "Zoom" },
];

/** The shortcut list shown by the `?` help overlay. */
export const SHORTCUTS: readonly { keys: string; action: string }[] = [
  { keys: "j / k", action: "Next / previous view" },
  { keys: "u", action: "Up one level (breadcrumb)" },
  { keys: "e", action: "Show / hide the source editor, or switch tabs" },
  { keys: "⌘ / Ctrl + F", action: "Find (and replace) in the source editor" },
  {
    keys: "⌘ ⌥ [ / ] (Ctrl ⇧ [ / ])",
    action: "Fold / unfold the block at the cursor in the source editor",
  },
  { keys: "Ctrl ⌥ [ / ]", action: "Fold / unfold every block in the source editor" },
  { keys: "⌘ / Ctrl + + − 0", action: "Larger / smaller / default text in the source editor" },
  {
    keys: "F12",
    action: "CALM: go to where the id at the cursor is defined, or to its next use",
  },
  { keys: "F2", action: "CALM: rename the id at the cursor and every reference to it" },
  { keys: "Ctrl + Space", action: "Show completions in the source editor" },
  { keys: "f", action: "Fit diagram to window" },
  { keys: "↑ ↓ ← →", action: "Nudge the selection by 1px" },
  { keys: "Shift + arrows", action: "Nudge the selection by 10px" },
  { keys: "p", action: "Export diagram as PNG" },
  { keys: "s", action: "Export diagram as SVG" },
  { keys: "h", action: "Toggle hover emphasis" },
  { keys: "a", action: "Toggle animated relationships on hover" },
  { keys: "g", action: "Toggle snap to grid" },
  { keys: "v", action: "Switch pan / select mode" },
  { keys: "i", action: "Show / hide details of the selection" },
  { keys: "?", action: "Show / hide this help" },
  { keys: "Esc", action: "Close this help" },
];
