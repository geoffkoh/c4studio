// How the diagram and the source editor share the page (PP-394), kept in
// localStorage like the Studio's other per-browser choices.

export type EditorLayout = "side" | "stacked" | "tabs";

export const EDITOR_LAYOUTS: { id: EditorLayout; label: string }[] = [
  { id: "side", label: "Side by side" },
  { id: "stacked", label: "Diagram above source" },
  { id: "tabs", label: "Tabs, one at a time" },
];

const STORAGE_KEY = "c4studio.editorLayout";

export function storedEditorLayout(): EditorLayout {
  let raw: string | null = null;
  try {
    raw = window.localStorage.getItem(STORAGE_KEY);
  } catch {
    // Private windows and blocked site data throw rather than return null.
  }
  return EDITOR_LAYOUTS.find((layout) => layout.id === raw)?.id ?? "side";
}

export function storeEditorLayout(layout: EditorLayout): void {
  try {
    window.localStorage.setItem(STORAGE_KEY, layout);
  } catch {
    // Nothing to do: the choice simply will not persist.
  }
}
