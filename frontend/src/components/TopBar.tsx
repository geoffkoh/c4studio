import { EDITOR_LAYOUTS, type EditorLayout } from "../editorLayout";

export type AppPage =
  | "diagrams"
  | "explorer"
  | "documentation"
  | "decisions";

interface TopBarProps {
  workspaceName: string | null;
  /** The workspace logo (PP-237), before its name. */
  workspaceIcon?: string | null;
  filePath: string | null;
  page: AppPage;
  onPageChange: (page: AppPage) => void;
  /** Counts drive which tabs appear; docs tabs hide when empty. */
  sectionCount: number;
  decisionCount: number;
  /** Server mode. Viewer is badged; Studio is the default and unlabelled. */
  readOnly: boolean;
  /** The loaded workspace is drawn but not edited here (a FINOS CALM
      architecture that locks itself, PP-322). Badged separately from
      Viewer: it is the file, not the server, that is read-only. */
  modelReadOnly?: boolean;
  /** Back up from a CALM detailed architecture (PP-293) to the one that
      opened it; absent when nothing was drilled into. */
  back?: { label: string; onBack: () => void };
  /** Sidebar visibility, owned by App and persisted. */
  sidebarOpen: boolean;
  onToggleSidebar: () => void;
  /** The source editor's toggle (PP-215); absent with nothing loaded. The
      right-edge rail alone proved too easy to miss. */
  source?: {
    /** Shown beside the diagram right now. */
    open: boolean;
    unsaved: boolean;
    onToggle: () => void;
    /** How it shares the page with the diagram (PP-394), when it does. */
    layout?: { current: EditorLayout; onChange: (layout: EditorLayout) => void };
  };
  /** The assistant's chat window (PP-301); absent when the server does
      not have the assistant on. */
  assistant?: { open: boolean; onToggle: () => void };
}

/** Each layout as a small picture of the page: its outline, and the lines
    that divide it. */
const LAYOUT_LINES: Record<EditorLayout, string> = {
  side: "M9 2.5V13.5",
  stacked: "M1.5 9H14.5",
  tabs: "M1.5 6H14.5M8 2.5V6",
};

function LayoutPicker({
  current,
  onChange,
}: {
  current: EditorLayout;
  onChange: (layout: EditorLayout) => void;
}) {
  return (
    <div className="topbar__layouts" role="group" aria-label="Layout">
      {EDITOR_LAYOUTS.map(({ id, label }) => (
        <button
          key={id}
          className="topbar__layout"
          aria-pressed={id === current}
          aria-label={label}
          title={label}
          onClick={() => onChange(id)}
        >
          <svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true">
            <rect x="1.5" y="2.5" width="13" height="11" rx="1.5" />
            <path d={LAYOUT_LINES[id]} />
          </svg>
        </button>
      ))}
    </div>
  );
}

/**
 * Application header showing the title, the currently loaded file, and —
 * when the workspace carries documentation or ADRs — tabs to switch
 * between the diagram, documentation and decision pages.
 */
export function TopBar({
  sidebarOpen,
  onToggleSidebar,
  workspaceName,
  workspaceIcon,
  filePath,
  page,
  onPageChange,
  sectionCount,
  decisionCount,
  readOnly,
  modelReadOnly = false,
  back,
  source,
  assistant,
}: TopBarProps) {
  const tabs: { id: AppPage; label: string }[] = [
    { id: "diagrams", label: "Diagrams" },
    ...(filePath ? [{ id: "explorer" as const, label: "Explorer" }] : []),
    ...(sectionCount > 0
      ? [{ id: "documentation" as const, label: `Documentation (${sectionCount})` }]
      : []),
    ...(decisionCount > 0
      ? [{ id: "decisions" as const, label: `Decisions (${decisionCount})` }]
      : []),
  ];

  return (
    <header className="topbar">
      <button
        className="topbar__toggle"
        onClick={onToggleSidebar}
        aria-expanded={sidebarOpen}
        aria-label={sidebarOpen ? "Hide the sidebar" : "Show the sidebar"}
        title={`${sidebarOpen ? "Hide" : "Show"} the sidebar  (⌘B)`}
      >
        ☰
      </button>
      <span className="topbar__title">c4studio</span>
      {readOnly ? (
        <span
          className="topbar__mode"
          title="Read-only: the DSL cannot be edited here. Diagrams can still be arranged."
        >
          Viewer
        </span>
      ) : null}
      {back ? (
        <button
          className="topbar__back"
          onClick={back.onBack}
          title={`Back to ${back.label}, which this detailed architecture belongs to`}
        >
          ← {back.label}
        </button>
      ) : null}
      {!readOnly && modelReadOnly ? (
        <span
          className="topbar__mode"
          title="This CALM architecture locks itself with c4studio.calm.readOnly: true, for a file another tool generates. Diagrams can be arranged; edit the JSON elsewhere and the Studio reloads it."
        >
          CALM · locked
        </span>
      ) : null}
      {tabs.length > 1 ? (
        <nav className="topbar__tabs">
          {tabs.map((tab) => (
            <button
              key={tab.id}
              className={
                "topbar__tab" + (tab.id === page ? " topbar__tab--active" : "")
              }
              onClick={() => onPageChange(tab.id)}
            >
              {tab.label}
            </button>
          ))}
        </nav>
      ) : null}
      <span className="topbar__file">
        {filePath ? (
          <>
            {workspaceIcon ? <img className="topbar__logo" src={workspaceIcon} alt="" /> : null}
            <strong>{workspaceName ?? filePath}</strong>
            {workspaceName ? ` — ${filePath}` : null}
          </>
        ) : (
          "No file loaded"
        )}
      </span>
      {/* Apart from the tabs, on the right: it shows or hides a panel on
          the diagram rather than changing page, and a pressed button among
          page tabs would read as a page. */}
      {assistant ? (
        <button
          className="topbar__assistant"
          onClick={assistant.onToggle}
          aria-pressed={assistant.open}
          title={`${assistant.open ? "Hide" : "Show"} the assistant. It sends your workspace to Anthropic.`}
        >
          Assistant
        </button>
      ) : null}
      {source?.layout ? <LayoutPicker {...source.layout} /> : null}
      {source ? (
        <button
          className="topbar__source"
          onClick={source.onToggle}
          aria-pressed={source.open}
          title={`${source.open ? "Hide" : "Show"} the source editor  (e)`}
        >
          Source
          {source.unsaved ? (
            <span className="topbar__unsaved" aria-label="Unsaved changes" title="Unsaved changes">
              {" "}●
            </span>
          ) : null}
        </button>
      ) : null}
    </header>
  );
}
