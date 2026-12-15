// The source editor's text size (PP-300): a few fixed steps, remembered in
// localStorage like the Studio's other per-browser choices.

import { useCallback, useEffect, useState } from "react";

/** The sizes the controls step through, in px. 12.5 was the only size before. */
export const EDITOR_FONT_SIZES: readonly number[] = [
  10, 11, 12, 12.5, 13, 14, 15, 16, 18, 20, 22, 24,
];

export const DEFAULT_EDITOR_FONT_SIZE = 12.5;

const STORAGE_KEY = "c4studio.editorFontSize";

/** The stored size, or the default when none is stored or it is not a step. */
export function readEditorFontSize(): number {
  let raw: string | null = null;
  try {
    raw = window.localStorage.getItem(STORAGE_KEY);
  } catch {
    return DEFAULT_EDITOR_FONT_SIZE;
  }
  const size = Number(raw);
  return EDITOR_FONT_SIZES.includes(size) ? size : DEFAULT_EDITOR_FONT_SIZE;
}

/** One step larger (`+1`) or smaller (`-1`) than `size`, held at the ends. */
export function stepEditorFontSize(size: number, direction: 1 | -1): number {
  const index = EDITOR_FONT_SIZES.indexOf(size);
  const from = index < 0 ? EDITOR_FONT_SIZES.indexOf(DEFAULT_EDITOR_FONT_SIZE) : index;
  const next = Math.min(Math.max(from + direction, 0), EDITOR_FONT_SIZES.length - 1);
  return EDITOR_FONT_SIZES[next];
}

/** A change to the size: a step either way, or back to the default (`0`). */
export type FontSizeChange = 1 | -1 | 0;

/** The editor's size, and a way to change it that is saved as it happens. */
export function useEditorFontSize(): [number, (change: FontSizeChange) => void] {
  const [size, setSize] = useState(readEditorFontSize);
  useEffect(() => {
    try {
      window.localStorage.setItem(STORAGE_KEY, String(size));
    } catch {
      // Private browsing or a full store: the size still applies this session.
    }
  }, [size]);
  const change = useCallback((delta: FontSizeChange) => {
    setSize((current) =>
      delta === 0 ? DEFAULT_EDITOR_FONT_SIZE : stepEditorFontSize(current, delta),
    );
  }, []);
  return [size, change];
}
