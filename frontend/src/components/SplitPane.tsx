import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type KeyboardEvent as ReactKeyboardEvent,
  type MouseEvent as ReactMouseEvent,
  type ReactNode,
} from "react";

import type { EditorLayout } from "../editorLayout";

/** Neither half may be squeezed below this fraction of the container. */
const MIN_RATIO = 0.2;
const MAX_RATIO = 0.8;

const DIVIDER_PX = 6;

/** The two ways to divide the page, and what differs between them. */
const DIVISIONS = {
  side: {
    /** ...nor below this many px, which a ratio alone cannot express: 0.2
        of a 500px window is a pane narrower than the editor's gutter. */
    minPane: 320,
    cursor: "col-resize",
    less: "ArrowLeft",
    more: "ArrowRight",
    separator: "vertical",
    grip: "›",
  },
  stacked: {
    minPane: 180,
    cursor: "row-resize",
    less: "ArrowUp",
    more: "ArrowDown",
    separator: "horizontal",
    grip: "⌄",
  },
} as const;

type Division = keyof typeof DIVISIONS;

function clamp(ratio: number, extent: number, minPane: number): number {
  const bounded = Math.min(MAX_RATIO, Math.max(MIN_RATIO, ratio));
  if (extent < minPane * 2) return bounded;
  // Tighten the ratio bounds so neither pane falls under its minimum.
  const floor = minPane / extent;
  return Math.min(1 - floor, Math.max(floor, bounded));
}

function storedRatio(key: string, fallback: number): number {
  let raw = Number.NaN;
  try {
    raw = Number(window.localStorage.getItem(key) ?? Number.NaN);
  } catch {
    // Private windows and blocked site data throw rather than return null.
  }
  return Number.isFinite(raw) && raw >= MIN_RATIO && raw <= MAX_RATIO
    ? raw
    : fallback;
}

interface SplitPaneProps {
  first: ReactNode;
  second: ReactNode;
  /** Names of the panes, for the tabs, the rail and the collapse control. */
  firstLabel: string;
  secondLabel: string;
  /** How the two share the page. */
  layout: EditorLayout;
  /** Whether the second pane is shown; as tabs, whether it is the one in
      front. Owned by the caller, because something outside the split —
      "Show definition" — opens it, and an open request that only the split
      knew about could not reach it. */
  open: boolean;
  onOpenChange: (open: boolean) => void;
  /** Told when the panes become tabs or stop being, for want of room or by
      choice, so the caller knows that only one of them can be seen. */
  onTabbedChange?: (tabbed: boolean) => void;
  /** Marks the second pane's rail or tab, e.g. unsaved work behind it. */
  secondBadge?: string;
  /** Title for the second pane's rail, which says how else to open it. */
  secondTitle?: string;
  /** Where the first pane's share of the page is remembered. */
  ratioKeys: Record<Division, string>;
  defaultRatios: Record<Division, number>;
}

/**
 * Two panes sharing the page: side by side, one above the other, or as
 * tabs. In the first two the second pane collapses to a rail.
 *
 * Deliberately knows nothing about either child: the editor and the
 * diagram are passed in as nodes, so neither learns about the other and
 * `GraphPane` stays reusable outside this page.
 *
 * The first pane keeps one position in the tree in every layout, open or
 * not, so nothing here remounts the diagram and loses the viewport, the
 * selection and the fetched graph (PP-214, PP-394). Behind the editor's tab
 * it is still there at its full size, `inert` and out of sight: React Flow
 * measures its container, and one with no size has nothing to draw into.
 *
 * Without room for two panes there are tabs, whatever the layout asked
 * for. The choice is never rewritten, so making room brings it back. The
 * drag listens on `window`, not on the handle, so moving fast — or off the
 * edge of the window — does not drop the gesture. The ratios are per-user
 * UI state in `localStorage`, where the diagram's own toggles already live.
 */
export function SplitPane({
  first,
  second,
  firstLabel,
  secondLabel,
  layout,
  open,
  onOpenChange,
  onTabbedChange,
  secondBadge,
  secondTitle,
  ratioKeys,
  defaultRatios,
}: SplitPaneProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const firstRef = useRef<HTMLDivElement>(null);
  const [ratios, setRatios] = useState<Record<Division, number>>(() => ({
    side: storedRatio(ratioKeys.side, defaultRatios.side),
    stacked: storedRatio(ratioKeys.stacked, defaultRatios.stacked),
  }));
  const [dragging, setDragging] = useState(false);
  // The container, not the viewport: the sidebar takes width from it
  // without the window changing, which a media query would miss.
  const [size, setSize] = useState({ width: 0, height: 0 });

  useEffect(() => {
    const element = containerRef.current;
    if (!element) return;
    const observer = new ResizeObserver((entries) => {
      const box = entries[0]?.contentRect;
      if (box) setSize({ width: box.width, height: box.height });
    });
    observer.observe(element);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    try {
      window.localStorage.setItem(ratioKeys.side, String(ratios.side));
      window.localStorage.setItem(ratioKeys.stacked, String(ratios.stacked));
    } catch {
      // Nothing to do: the ratios simply will not persist.
    }
  }, [ratioKeys, ratios]);

  const division: Division = layout === "stacked" ? "stacked" : "side";
  const { minPane, cursor, less, more, separator, grip } = DIVISIONS[division];
  const extent = division === "stacked" ? size.height : size.width;
  // Nothing measured yet counts as room, or every load would start as tabs.
  const roomy = extent === 0 || extent >= minPane * 2 + DIVIDER_PX;
  const tabbed = layout === "tabs" || !roomy;
  const ratio = clamp(ratios[division], extent, minPane);
  const divided = open && !tabbed;
  const firstHidden = open && tabbed;

  useEffect(() => onTabbedChange?.(tabbed), [onTabbedChange, tabbed]);

  // React 18 has no `inert` prop.
  useEffect(() => {
    firstRef.current?.toggleAttribute("inert", firstHidden);
  }, [firstHidden]);

  // The editor keeps its scroll and undo history behind the diagram's tab,
  // once it has been opened. Closed beside the diagram, it is gone.
  const [kept, setKept] = useState(false);
  useEffect(() => {
    if (!tabbed) setKept(false);
    else if (open) setKept(true);
  }, [tabbed, open]);

  const setRatio = useCallback(
    (next: (value: number) => number) =>
      setRatios((all) => ({
        ...all,
        [division]: clamp(next(clamp(all[division], extent, minPane)), extent, minPane),
      })),
    [division, extent, minPane],
  );

  useEffect(() => {
    if (!dragging) return;
    const onMove = (event: MouseEvent) => {
      const box = containerRef.current?.getBoundingClientRect();
      if (!box || box.width === 0 || box.height === 0) return;
      setRatio(() =>
        division === "stacked"
          ? (event.clientY - box.top) / box.height
          : (event.clientX - box.left) / box.width,
      );
    };
    const onUp = () => setDragging(false);
    window.addEventListener("mousemove", onMove);
    window.addEventListener("mouseup", onUp);
    // While the pointer is over the diagram it must not select text, nor
    // become an I-beam over the editor it just left.
    document.body.style.userSelect = "none";
    document.body.style.cursor = cursor;
    return () => {
      window.removeEventListener("mousemove", onMove);
      window.removeEventListener("mouseup", onUp);
      document.body.style.userSelect = "";
      document.body.style.cursor = "";
    };
  }, [dragging, division, cursor, setRatio]);

  /** Resize from the keyboard, so the divider is not a mouse-only control. */
  const onKeyDown = (event: ReactKeyboardEvent) => {
    if (event.key !== less && event.key !== more) return;
    setRatio((value) => value + (event.key === less ? -0.02 : 0.02));
    event.preventDefault();
  };

  /** Collapse without the mousedown also starting a drag. */
  const onCollapse = (event: ReactMouseEvent) => {
    event.stopPropagation();
    onOpenChange(false);
  };

  const badge = secondBadge ? (
    <span className="rail__badge" aria-label={secondBadge} title={secondBadge}>
      {" "}●
    </span>
  ) : null;

  return (
    <div className={`split split--${tabbed ? "tabs" : division}`} ref={containerRef}>
      {tabbed ? (
        <div className="split__tabs" key="tabs">
          {[false, true].map((isSecond) => (
            <button
              key={String(isSecond)}
              className="split__tab"
              aria-pressed={open === isSecond}
              onClick={() => onOpenChange(isSecond)}
              title={`Show the ${isSecond ? secondLabel : firstLabel}`}
            >
              {isSecond ? secondLabel : firstLabel}
              {isSecond ? badge : null}
            </button>
          ))}
        </div>
      ) : null}

      <div
        key="first"
        ref={firstRef}
        className={"split__pane" + (firstHidden ? " split__pane--behind" : "")}
        style={tabbed ? undefined : { flex: divided ? `0 0 ${ratio * 100}%` : "1 1 0" }}
      >
        {first}
      </div>

      {divided ? (
        <div
          key="divider"
          className={"split__divider" + (dragging ? " split__divider--active" : "")}
          role="separator"
          aria-orientation={separator}
          aria-valuenow={Math.round(ratio * 100)}
          tabIndex={0}
          onMouseDown={() => setDragging(true)}
          onDoubleClick={() => setRatio(() => 0.5)}
          onKeyDown={onKeyDown}
          title="Drag to resize, double-click to even up"
        >
          <button
            className="split__grip"
            onMouseDown={(event) => event.stopPropagation()}
            onClick={onCollapse}
            title={`Hide the ${secondLabel}`}
            aria-label={`Hide the ${secondLabel}`}
          >
            {grip}
          </button>
        </div>
      ) : null}

      {open || (tabbed && kept) ? (
        <div key="second" className="split__pane split__pane--second" hidden={!open}>
          {second}
        </div>
      ) : null}

      {!open && !tabbed ? (
        <button
          key="rail"
          className={`rail rail--${division === "stacked" ? "bottom" : "right"}`}
          onClick={() => onOpenChange(true)}
          aria-expanded={false}
          title={secondTitle ?? `Show the ${secondLabel}`}
        >
          <span className="rail__label">
            {secondLabel}
            {badge}
          </span>
        </button>
      ) : null}
    </div>
  );
}
