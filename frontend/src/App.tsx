import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import {
  ApiError,
  applyNamedLayout,
  createFolder,
  deleteFile,
  deleteFolder,
  deleteLayout,
  deleteNamedLayout,
  getCapabilities,
  getFile,
  getImpact,
  getPerspectiveValues,
  getModelChecks,
  getStatus,
  getViewGraph,
  getWorkspace,
  listFiles,
  listLayouts,
  listViews,
  loadFile,
  planStyleEdit,
  renameSource,
  saveExpansion,
  saveLayout,
  saveLineStyle,
  saveNamedLayout,
  saveConflict,
  saveSource,
} from "./api";
import type {
  Capabilities,
  DslDiagnostic,
  SaveSourceResult,
  SourceEntry,
  SourceKind,
  StyleEditRequest,
  ViewInfo,
  Workspace,
  ModelChecks,
} from "./types";
import { completionModel } from "./dslComplete";
import { anyDirty, isDirty } from "./sourceBuffers";
import { storedEditorLayout, storeEditorLayout, type EditorLayout } from "./editorLayout";
import { buildTrail } from "./navigation";
import { isTypingTarget } from "./shortcuts";
import { DocsPane } from "./components/DocsPane";
import { ElementTree } from "./components/ElementTree";
import { ExplorerPane } from "./components/ExplorerPane";
import { FileTree, type FileOperations } from "./components/FileTree";
import { AssistantChat, type AssistantContext } from "./components/AssistantChat";
import { NewWorkspaceDialog } from "./components/NewWorkspaceDialog";
import { GraphPane } from "./components/GraphPane";
import { ModelChecksPanel } from "./components/ModelChecks";
import type { LayoutsApi } from "./components/LayoutsMenu";
import { ShortcutHelp } from "./components/ShortcutHelp";
import { SourcePane, type CodeFocus } from "./components/SourcePane";
import { useSourceBuffers, type OpenRequest } from "./useSourceBuffers";
import { SplitPane } from "./components/SplitPane";
import { TopBar, type AppPage } from "./components/TopBar";
import { ViewList } from "./components/ViewList";
import { resolveBeside } from "./fileTree";

/** Named layouts (PP-197), straight through to the server. */
const NAMED_LAYOUTS: LayoutsApi = {
  list: listLayouts,
  save: saveNamedLayout,
  apply: applyNamedLayout,
  remove: deleteNamedLayout,
};

/** Sidebar visibility, remembered like the split's ratio and collapsed
    state — the same per-user UI state, so the same storage. */
const SIDEBAR_KEY = "c4studio.sidebarOpen";

/** Below this the sidebar is worth more as width than as navigation. */
const SIDEBAR_AUTO_HIDE_PX = 900;

/** The source editor beside the diagram (PP-214). New keys rather than
    the old Source page's `c4studio.splitOpen` / `splitRatio`: the panes
    swapped sides, so an old "closed" meant the *diagram* was hidden and an
    old ratio was the editor's share. */
const EDITOR_KEY = "c4studio.editorOpen";
const EDITOR_RATIO_KEYS = {
  side: "c4studio.diagramRatio",
  stacked: "c4studio.diagramHeightRatio",
};

/** The diagram's share of the split. At 1440px with the sidebar open, 0.6
    leaves the diagram wide enough (≥640px) for the details card to sit
    beside the controls rather than over the canvas. */
const DIAGRAM_RATIOS = { side: 0.6, stacked: 0.6 };

/** Closed unless the user left it open: the page is the diagram first. */
function storedEditorOpen(): boolean {
  try {
    return window.localStorage.getItem(EDITOR_KEY) === "open";
  } catch {
    return false;
  }
}

function storedSidebarOpen(): boolean {
  let stored: string | null = null;
  try {
    stored = window.localStorage.getItem(SIDEBAR_KEY);
  } catch {
    // Private windows and blocked site data throw rather than return null.
  }
  // An explicit choice always wins, at any width — being overridden by a
  // resize is worse than a cramped sidebar.
  if (stored === "open") return true;
  if (stored === "closed") return false;
  // No choice yet: start collapsed where there is no room. This is the
  // VS Code preview, which loads the whole SPA into a ~500px panel, and
  // where an open sidebar leaves the editor about 280px wide.
  return window.innerWidth >= SIDEBAR_AUTO_HIDE_PX;
}

/** How often to ask the server whether the loaded source changed on disk. */
const RELOAD_POLL_MS = 2000;

function errorMessage(err: unknown, fallback: string): string {
  return err instanceof ApiError ? err.message : fallback;
}

export default function App() {
  const [files, setFiles] = useState<SourceEntry[]>([]);
  const [currentPath, setCurrentPath] = useState<string | null>(null);
  const [loadingPath, setLoadingPath] = useState<string | null>(null);
  const [workspace, setWorkspace] = useState<Workspace | null>(null);
  const [views, setViews] = useState<ViewInfo[]>([]);
  const [selectedView, setSelectedView] = useState<ViewInfo | null>(null);
  // The assistant's window. Closing it hides it, so the conversation stays.
  const [assistantOpen, setAssistantOpen] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [reloadError, setReloadError] = useState<string | null>(null);
  // Constructs the parser understood but skipped. They have always been in
  // the model and were never shown, so a workspace could render clean while
  // quietly missing parts of itself.
  const [diagnostics, setDiagnostics] = useState<DslDiagnostic[]>([]);
  const [page, setPage] = useState<AppPage>("diagrams");
  const [editorOpen, setEditorOpen] = useState(storedEditorOpen);
  const [editorLayout, setEditorLayout] = useState(storedEditorLayout);
  // Only one of the diagram and the editor can be seen: by choice, or for
  // want of room.
  const [tabbed, setTabbed] = useState(false);
  const [codeFocus, setCodeFocus] = useState<CodeFocus | null>(null);
  const [openRequest, setOpenRequest] = useState<OpenRequest | null>(null);
  const [newWorkspaceOpen, setNewWorkspaceOpen] = useState(false);
  const [sidebarOpen, setSidebarOpen] = useState(storedSidebarOpen);
  const [reloadTick, setReloadTick] = useState(0);
  // The model check (PP-282): lint and the workspace's schema, refetched
  // when the heartbeat's token says the result would differ.
  const [checks, setChecks] = useState<ModelChecks | null>(null);
  const checksTokenRef = useRef<string | null>(null);
  const refreshChecks = useCallback(() => {
    getModelChecks()
      .then((result) => {
        checksTokenRef.current = result.token;
        setChecks(result);
      })
      .catch(() => {
        checksTokenRef.current = null;
        setChecks(null);
      });
  }, []);
  const [helpOpen, setHelpOpen] = useState(false);
  // `null` until the probe answers, and if it never does. Treated as
  // read-only, so nothing offers to write against a server that may not
  // accept it.
  const [capabilities, setCapabilities] = useState<Capabilities | null>(null);
  const readOnly = capabilities?.readOnly ?? true;
  // False for a workspace the Studio draws but does not edit, a FINOS
  // CALM architecture that locks itself (PP-322): its layout can still be
  // arranged, so only the model's editors are switched off.
  const [modelEditable, setModelEditable] = useState(true);
  // The card's recolouring edits DSL only; a CALM source is editable as
  // text but not restyled from the card (PP-322).
  const [styleEditable, setStyleEditable] = useState(true);
  // "Only this element" tags the element, which CALM cannot (PP-324).
  const [elementStyleEditable, setElementStyleEditable] = useState(true);
  const modelReadOnly = readOnly || !modelEditable;
  // Passed only when the server says it will answer: the capability is
  // the server's to grant, so the pane cannot poll a route that refuses
  // (PP-179).
  const perspectiveValuesLoader = useMemo(
    () =>
      capabilities?.features?.dynamicPerspectives === true
        ? (name: string) =>
            getPerspectiveValues(name).then((result) => result.values)
        : undefined,
    [capabilities],
  );
  const generationRef = useRef(0);
  // Read inside handleSelectFile, which is memoised with no dependencies.
  const currentPathRef = useRef<string | null>(null);
  currentPathRef.current = currentPath;

  // App-level keyboard shortcuts (diagrams page): j/k cycle views, u goes
  // up a level, e shows or hides the source editor, ? toggles the help
  // overlay. Graph-scoped keys (f/p/s/h) live in KeyboardShortcuts inside
  // the graph pane. None fire while typing in the editor: CodeMirror's
  // surface is contentEditable, which isTypingTarget recognises.
  useEffect(() => {
    const handler = (event: KeyboardEvent) => {
      // The editor idiom, and it has to run before the guard below — this
      // is the one shortcut that *wants* a modifier.
      if ((event.metaKey || event.ctrlKey) && !event.altKey && event.key === "b") {
        if (isTypingTarget(event.target)) return;
        setSidebarOpen((open) => !open);
        event.preventDefault();
        return;
      }
      if (event.metaKey || event.ctrlKey || event.altKey) return;
      if (isTypingTarget(event.target)) return;
      if (event.key === "Escape") {
        setHelpOpen(false);
        return;
      }
      if (page !== "diagrams") return;
      if (event.key === "?") {
        setHelpOpen((open) => !open);
        event.preventDefault();
        return;
      }
      if (event.key === "e" && currentPathRef.current) {
        setEditorOpen((open) => !open);
        event.preventDefault();
        return;
      }
      if (event.key === "j" || event.key === "k") {
        const renderable = views.filter((v) => v.supported);
        if (renderable.length === 0) return;
        setSelectedView((current) => {
          const index = current
            ? renderable.findIndex((v) => v.key === current.key)
            : -1;
          const step = event.key === "j" ? 1 : -1;
          const next =
            (index + step + renderable.length) % renderable.length;
          return renderable[next];
        });
        event.preventDefault();
        return;
      }
      if (event.key === "u") {
        setSelectedView((current) => {
          if (!current) return current;
          const trail = buildTrail(current, views, workspace);
          const position = trail.findIndex((v) => v.key === current.key);
          return position > 0 ? trail[position - 1] : current;
        });
        event.preventDefault();
      }
    };
    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, [page, views, workspace]);

  useEffect(() => {
    try {
      window.localStorage.setItem(EDITOR_KEY, editorOpen ? "open" : "closed");
    } catch {
      // Nothing to do: the preference simply will not persist.
    }
  }, [editorOpen]);

  useEffect(() => {
    try {
      window.localStorage.setItem(SIDEBAR_KEY, sidebarOpen ? "open" : "closed");
    } catch {
      // Nothing to do: the preference simply will not persist.
    }
  }, [sidebarOpen]);

  // Load the file list once on mount.
  useEffect(() => {
    listFiles()
      .then(setFiles)
      .catch((err: unknown) =>
        setError(errorMessage(err, "Failed to list files")),
      );
  }, []);

  // What this server allows. A server too old to know the endpoint is
  // treated as read-only: assuming we may write when we cannot is the
  // failure that loses someone's work.
  useEffect(() => {
    getCapabilities()
      .then(setCapabilities)
      .catch(() => setCapabilities(null));
  }, []);

  // If a workspace is already loaded server-side, hydrate the UI on mount.
  useEffect(() => {
    let cancelled = false;
    Promise.all([getWorkspace(), listViews(), getStatus()])
      .then(([ws, vs, status]) => {
        if (cancelled) return;
        setWorkspace(ws);
        setViews(vs);
        setCurrentPath(status.path);
        setDiagnostics(status.diagnostics ?? []);
        setModelEditable(status.modelEditable ?? true);
        setStyleEditable(status.styleEditable ?? status.modelEditable ?? true);
        setElementStyleEditable(status.elementStyleEditable ?? true);
        generationRef.current = status.generation;
      })
      .catch(() => {
        // 409 (nothing loaded yet) is expected; ignore.
      });
    return () => {
      cancelled = true;
    };
  }, []);

  /**
   * Open a view as soon as there is one to open.
   *
   * Without this the app sits on "No view selected — Choose a renderable
   * view from the sidebar", and below 900px the sidebar starts collapsed,
   * so there is nothing visible to choose from.
   *
   * `/api/views` has sorted the DSL's `default` first since PP-119, so
   * this is mostly "the first one" — but it skips `image` and `custom`
   * views, which are listed as unsupported precisely so a caller does not
   * open a pane that can only be empty.
   */
  useEffect(() => {
    if (selectedView || views.length === 0) return;
    const opening =
      views.find((view) => view.default && view.supported) ??
      views.find((view) => view.supported);
    if (opening) setSelectedView(opening);
  }, [views, selectedView]);

  /** Refetch workspace + views after a server-side live reload. */
  const refresh = useCallback(async () => {
    const [ws, vs] = await Promise.all([getWorkspace(), listViews()]);
    setWorkspace(ws);
    setViews(vs);
    setReloadTick((tick) => tick + 1);
    // Keep the current view selected by key; a fresh object identity makes
    // the graph pane refetch. Deselect if the view no longer exists.
    setSelectedView((previous) =>
      previous ? (vs.find((v) => v.key === previous.key) ?? null) : null,
    );
  }, []);

  // Live reload: poll the server; when its generation changes the source
  // was edited on disk and successfully reloaded.
  useEffect(() => {
    if (!currentPath) return;
    const timer = window.setInterval(() => {
      getStatus()
        .then((status) => {
          setReloadError(status.error);
          setDiagnostics(status.diagnostics ?? []);
          setModelEditable(status.modelEditable ?? true);
          setStyleEditable(status.styleEditable ?? status.modelEditable ?? true);
          setElementStyleEditable(status.elementStyleEditable ?? true);
          if (status.checks !== undefined && status.checks !== checksTokenRef.current) {
            refreshChecks();
          }
          if (status.generation !== generationRef.current) {
            generationRef.current = status.generation;
            void refresh();
          }
        })
        .catch(() => {
          // Server briefly unreachable (e.g. restart); try again next tick.
        });
    }, RELOAD_POLL_MS);
    return () => window.clearInterval(timer);
  }, [currentPath, refresh, refreshChecks]);

  // A workspace loaded (or none): check it at once rather than on the
  // first heartbeat.
  useEffect(() => {
    if (currentPath) refreshChecks();
    else {
      checksTokenRef.current = null;
      setChecks(null);
    }
  }, [currentPath, refreshChecks]);

  // The editor's buffers live here, not in SourcePane: the pane unmounts
  // whenever the editor closes or the page changes, and while the pane
  // owned them, leaving it destroyed every unsaved edit without a prompt.
  const source = useSourceBuffers(reloadTick, openRequest);
  // Said on the editor's rail, so closing the editor does not hide work.
  const unsaved = anyDirty(source.state);

  /** Bring the editor into view, on the page that has it. */
  const showEditor = useCallback(() => {
    setPage("diagrams");
    setEditorOpen(true);
  }, []);

  const assistantOn = capabilities?.features?.assistant === true && !readOnly;
  const openAssistant = useCallback(() => setAssistantOpen(true), []);

  /** What the assistant is told about the screen when a message is sent. */
  const assistantContext = useCallback((): AssistantContext => {
    const state = source.state;
    return {
      buffers: Object.entries(state.buffers)
        .filter(([, buffer]) => buffer.text !== buffer.disk)
        .map(([path, buffer]) => ({ path, content: buffer.text })),
      view: selectedView ? `${selectedView.title} (${selectedView.key})` : null,
      editorPath:
        page === "diagrams" && editorOpen ? state.selectedPath : null,
    };
  }, [source.state, selectedView, page, editorOpen]);

  const assistantText = useCallback(
    (path: string) => source.state.buffers[path]?.text ?? null,
    [source.state],
  );

  /** Put an accepted proposal into the editor, unsaved, opening it first. */
  const applyAssistantEdit = useCallback(
    async (path: string, content: string) => {
      if (!source.state.buffers[path]) {
        const file = await getFile(path);
        source.adopt(
          path,
          file,
          files.find((entry) => entry.path === path)?.kind ?? "fragment",
        );
      }
      source.edit(path, content);
      source.select(path);
      showEditor();
    },
    [source, files, showEditor],
  );

  /** Re-read the file list after something on disk moved. */
  const refreshFiles = useCallback(() => {
    listFiles()
      .then(setFiles)
      .catch((err: unknown) =>
        setError(errorMessage(err, "Failed to list files")),
      );
    // A deleted or renamed fragment changes what the editor should show.
    setReloadTick((tick) => tick + 1);
  }, []);

  // Null in Viewer mode, which is what removes the menu rather than
  // disabling it. A server that never answered the capability probe is
  // treated as read-only, so nothing offers a write it cannot make.
  const fileOps = useMemo<FileOperations | null>(
    () =>
      readOnly
        ? null
        : {
            // Creating a file is a write of empty content asserting the
            // file does not exist — the same 409-on-clobber path a save
            // takes, so there is no second create route to keep in step.
            createFile: (path) => saveSource(path, "", null),
            createFolder,
            rename: renameSource,
            deleteFile,
            deleteFolder,
          },
    [readOnly],
  );

  /** Folders already in the tree, for the new-workspace dialog's picker. */
  const folders = useMemo(() => {
    const seen = new Set<string>();
    for (const entry of files) {
      const parts = entry.path.split("/").slice(0, -1);
      parts.forEach((_, index) => seen.add(parts.slice(0, index + 1).join("/")));
    }
    return [...seen].sort();
  }, [files]);

  // What the editor can complete. Rebuilt only when the model or the view
  // index actually changes, so the editor reconfigures on a reload rather
  // than on every render.
  const completions = useMemo(
    () => completionModel(workspace, views),
    [workspace, views],
  );

  /** A save from the editor. The server reloaded synchronously and told us
      the generation it produced, so adopting it here stops the poll from
      treating our own write as someone else's edit and refreshing twice. */
  const handleSaved = useCallback(
    (result: SaveSourceResult) => {
      generationRef.current = result.generation;
      setReloadError(result.error);
      setDiagnostics(result.diagnostics);
      if (result.reloaded) void refresh();
    },
    [refresh],
  );

  /** The top bar's Source button: from another page it brings the editor
      into view rather than closing one the user cannot see. */
  const handleToggleEditor = useCallback(() => {
    if (page !== "diagrams") showEditor();
    else setEditorOpen((open) => !open);
  }, [page, showEditor]);

  const handleEditorLayout = useCallback((layout: EditorLayout) => {
    setEditorLayout(layout);
    storeEditorLayout(layout);
  }, []);

  /** A view picked in the sidebar is a view to look at, so it comes out
      from behind the editor's tab. */
  const handlePickView = useCallback(
    (view: ViewInfo) => {
      setSelectedView(view);
      if (tabbed) setEditorOpen(false);
    },
    [tabbed],
  );

  /** Show definition, from the tree, the Explorer or the details card:
      open the editor beside the diagram at the element's definition. */
  const handleShowDefinition = useCallback(
    (elementId: string) => {
      setCodeFocus({ elementId, nonce: Date.now() });
      showEditor();
    },
    [showEditor],
  );

  /** A style chip in the details card (PP-230): the editor, at the rule. */
  const handleShowStyle = useCallback(
    (kind: "element" | "relationship", tag: string) => {
      setCodeFocus({ style: { kind, tag }, nonce: Date.now() });
      showEditor();
    },
    [showEditor],
  );

  // Read when a style edit is made, without re-creating the handler (and
  // so the details object below) on every keystroke in the editor.
  const sourceRef = useRef(source);
  sourceRef.current = source;

  /** A colour changed in the details card (PP-231). The server works out
      the text; each file is then saved through the editor's own save path,
      or — when it has unsaved edits — the change joins them in the buffer
      rather than being saved underneath them. */
  const handleEditStyle = useCallback(
    async (edit: StyleEditRequest): Promise<string> => {
      const { state, data } = sourceRef.current;
      const unsaved: Record<string, string> = {};
      for (const [path, buffer] of Object.entries(state.buffers)) {
        if (isDirty(buffer)) unsaved[path] = buffer.text;
      }
      const plan = await planStyleEdit(edit, unsaved);
      if (plan.files.length === 0) return "Nothing to change";
      const outcomes: string[] = [];
      for (const file of plan.files) {
        const buffer = sourceRef.current.state.buffers[file.path];
        if (buffer && isDirty(buffer)) {
          sourceRef.current.edit(file.path, file.content);
          outcomes.push(`Added to unsaved changes in ${file.path}: save to apply`);
          continue;
        }
        const fingerprint =
          buffer?.fingerprint ??
          data?.files.find((candidate) => candidate.path === file.path)?.fingerprint ??
          null;
        try {
          const result = await saveSource(file.path, file.content, fingerprint);
          // Not markSaved: that keeps the buffer's text, which here is the
          // file before the edit, and would leave it dirty with the old
          // colour. The buffer was clean, so it takes what was written.
          if (buffer) sourceRef.current.takeDisk(file.path, file.content, result.fingerprint);
          handleSaved(result);
          outcomes.push(`Saved to ${file.path}`);
        } catch (err: unknown) {
          if (saveConflict(err)) {
            throw new Error(`${file.path} changed on disk. Reload it and try again.`);
          }
          throw err;
        }
      }
      return outcomes.join(". ");
    },
    [handleSaved],
  );

  // A stable object, so the pane's effects do not re-run on every render.

  /** A file picked in the tree: show it in the editor, whatever it is.

      A workspace root is loaded as well (see handleSelectFile); a fragment
      only opens, because POST /api/load would fail on it. */
  const handleOpenFile = useCallback(
    (path: string, kind: SourceKind) => {
      setOpenRequest({ path, kind, nonce: Date.now() });
      if (kind !== "workspace") showEditor();
    },
    [showEditor],
  );

  /** "Appears in" link in the Explorer: jump to the view's diagram. */
  const handleOpenView = useCallback(
    (view: ViewInfo) => {
      handlePickView(view);
      setPage("diagrams");
    },
    [handlePickView],
  );

  const handleSelectFile = useCallback(async (path: string) => {
    // Read before the await, so it cannot depend on when React commits the
    // setCurrentPath below.
    const firstLoad = currentPathRef.current === null;
    setLoadingPath(path);
    setError(null);
    setReloadError(null);
    try {
      const result = await loadFile(path);
      setCurrentPath(result.path);
      setModelEditable(result.modelEditable ?? true);
      setStyleEditable(result.styleEditable ?? result.modelEditable ?? true);
      setElementStyleEditable(result.elementStyleEditable ?? true);
      setViews(result.views);
      setSelectedView(null);
      // Land on Diagrams only when there was nothing loaded before — that
      // first load has nowhere sensible to stay. Afterwards, stay where the
      // user is: loading a second workspace from the tree while editing
      // used to throw them out of the editor, which made browsing files and
      // writing DSL mutually exclusive.
      if (firstLoad) setPage("diagrams");
      setCodeFocus(null);
      setReloadTick((tick) => tick + 1);
      const [ws, status] = await Promise.all([getWorkspace(), getStatus()]);
      setWorkspace(ws);
      setDiagnostics(status.diagnostics ?? []);
      generationRef.current = status.generation;
    } catch (err) {
      setError(errorMessage(err, "Failed to load file"));
    } finally {
      setLoadingPath(null);
    }
  }, []);

  // The architectures opened by drilling into a CALM node's detailed
  // architecture (PP-293), so the top bar can go back up. Picking a file
  // in the tree starts afresh.
  const [drillStack, setDrillStack] = useState<string[]>([]);
  const handleOpenDetail = useCallback(
    (reference: string) => {
      const from = currentPathRef.current;
      const target = from ? resolveBeside(from, reference) : null;
      if (!from || !target) {
        setError(`${reference} is outside the folder the Studio serves`);
        return;
      }
      setDrillStack((stack) => [...stack, from]);
      void handleSelectFile(target);
    },
    [handleSelectFile],
  );
  const handleDrillBack = useCallback(() => {
    const parent = drillStack[drillStack.length - 1];
    if (!parent) return;
    setDrillStack((stack) => stack.slice(0, -1));
    void handleSelectFile(parent);
  }, [drillStack, handleSelectFile]);
  const handlePickFile = useCallback(
    (path: string) => {
      setDrillStack([]);
      return handleSelectFile(path);
    },
    [handleSelectFile],
  );

  const diagramDetails = useMemo(
    () => ({
      onShowDefinition: handleShowDefinition,
      onOpenDetail: handleOpenDetail,
      onShowStyle: handleShowStyle,
      onEditStyle: modelReadOnly || !styleEditable ? undefined : handleEditStyle,
      elementStyleEditable,
      loadImpact: getImpact,
    }),
    [
      handleShowDefinition,
      handleOpenDetail,
      handleShowStyle,
      handleEditStyle,
      modelReadOnly,
      styleEditable,
      elementStyleEditable,
    ],
  );

  /** Create a workspace from a starter template, then open it.

      Deliberately the ordinary save path rather than a create endpoint:
      conflict detection and the Viewer guard come with it. */
  const handleCreateWorkspace = useCallback(
    async (path: string, content: string) => {
      await saveSource(path, content, null);
      refreshFiles();
      await handleSelectFile(path);
      setOpenRequest({ path, kind: "workspace", nonce: Date.now() });
      showEditor();
    },
    [handleSelectFile, refreshFiles, showEditor],
  );

  const diagram = (
    <GraphPane
      view={selectedView}
      views={views}
      workspace={workspace}
      onNavigate={setSelectedView}
      loadGraph={getViewGraph}
      loadPerspectiveValues={perspectiveValuesLoader}
      saveExpansion={saveExpansion}
      saveLineStyle={saveLineStyle}
      saveLayout={saveLayout}
      resetLayout={deleteLayout}
      layouts={NAMED_LAYOUTS}
      details={diagramDetails}
      styleLocations={source.data?.styles}
      findings={checks?.findings}
    />
  );

  return (
    <div className="app">
      <TopBar
        workspaceName={workspace?.name ?? null}
        workspaceIcon={workspace?.icon}
        filePath={currentPath}
        page={page}
        onPageChange={setPage}
        sectionCount={workspace?.documentation.sections.length ?? 0}
        decisionCount={workspace?.documentation.decisions.length ?? 0}
        readOnly={readOnly}
        modelReadOnly={!modelEditable}
        back={
          drillStack.length
            ? {
                label: drillStack[drillStack.length - 1].split("/").pop() ?? "",
                onBack: handleDrillBack,
              }
            : undefined
        }
        sidebarOpen={sidebarOpen}
        onToggleSidebar={() => setSidebarOpen((open) => !open)}
        source={
          currentPath
            ? {
                open: page === "diagrams" && editorOpen,
                unsaved,
                onToggle: handleToggleEditor,
                // Only while there is a page to divide; as tabs, always,
                // or the diagram's tab would hide the way back.
                layout:
                  page === "diagrams" && (editorOpen || editorLayout === "tabs")
                    ? { current: editorLayout, onChange: handleEditorLayout }
                    : undefined,
              }
            : undefined
        }
        assistant={
          assistantOn
            ? {
                open: assistantOpen,
                onToggle: () => setAssistantOpen((open) => !open),
              }
            : undefined
        }
      />
      {/* The errors used to live inside the sidebar, which auto-collapses
          below 900px — so a failed reload showed a stale diagram and said
          nothing about why. A strip, and only when there is something to
          say. */}
      {error || reloadError ? (
        <div className="alerts">
          {error ? <div className="error">{error}</div> : null}
          {reloadError ? (
            <div className="error">
              <strong>Live reload paused:</strong> {reloadError}
            </div>
          ) : null}
        </div>
      ) : null}
      <div className="body">
        {sidebarOpen ? null : (
          <button
            className="rail rail--left"
            onClick={() => setSidebarOpen(true)}
            aria-expanded={false}
            title="Show the sidebar  (⌘B)"
          >
            <span className="rail__label">Files</span>
          </button>
        )}
        {/* `hidden` rather than unmounting: collapsing the sidebar must
            not throw away the file tree's expansion and search, which is
            exactly the state someone collapses it to get out of the way
            of, not to lose. */}
        <aside className="sidebar" hidden={!sidebarOpen}>
          {diagnostics.length > 0 ? (
            <details className="diagnostics">
              <summary>
                {diagnostics.length} skipped{" "}
                {diagnostics.length === 1 ? "construct" : "constructs"}
              </summary>
              <ul className="diagnostics__list">
                {diagnostics.map((d, index) => (
                  <li key={index} className={`diagnostics__item--${d.severity}`}>
                    <span className="diagnostics__where">
                      {d.path ?? "?"}
                      {d.line !== null ? `:${d.line}` : ""}
                    </span>{" "}
                    {d.message}
                  </li>
                ))}
              </ul>
            </details>
          ) : null}
          <ModelChecksPanel checks={checks} onShow={handleShowDefinition} />
          <FileTree
            entries={files}
            currentPath={currentPath}
            loadingPath={loadingPath}
            onSelect={handlePickFile}
            onOpen={handleOpenFile}
            fileOps={fileOps}
            onChanged={refreshFiles}
            onNewWorkspace={() => setNewWorkspaceOpen(true)}
          />
          <ViewList
            views={views}
            selectedKey={selectedView?.key ?? null}
            onSelect={handlePickView}
          />
          <ElementTree
            workspace={workspace}
            onShowDefinition={handleShowDefinition}
          />
        </aside>
        <main className="main">
          {page === "diagrams" ? (
            // The diagram, with the source editor as a panel beside it
            // (PP-214) — once its own page, which held a second copy of
            // the diagram. Nothing wires the two together: a save reloads
            // the workspace, `refresh` hands the view a new identity, and
            // the graph refetches — the loop an external editor drives.
            // Always the split, so opening the editor never remounts the
            // diagram; with no file loaded there is nothing to edit.
            currentPath ? (
              <SplitPane
                firstLabel="Diagram"
                secondLabel="Source"
                layout={editorLayout}
                open={editorOpen}
                onOpenChange={setEditorOpen}
                onTabbedChange={setTabbed}
                secondBadge={unsaved ? "Unsaved changes" : undefined}
                secondTitle="Show the source  (e)"
                ratioKeys={EDITOR_RATIO_KEYS}
                defaultRatios={DIAGRAM_RATIOS}
                first={diagram}
                second={
                  <SourcePane
                    source={source}
                    focus={codeFocus}
                    readOnly={readOnly}
                    completions={completions}
                    onOpenAssistant={assistantOn ? openAssistant : undefined}
                    onSaved={handleSaved}
                  />
                }
              />
            ) : (
              diagram
            )
          ) : page === "explorer" ? (
            <ExplorerPane
              views={views}
              workspace={workspace}
              reloadTick={reloadTick}
              onOpenView={handleOpenView}
              onShowDefinition={handleShowDefinition}
            />
          ) : (
            <DocsPane workspace={workspace} mode={page} onMode={setPage} />
          )}
        </main>
      </div>
      {assistantOn ? (
        <AssistantChat
          open={assistantOpen}
          onClose={() => setAssistantOpen(false)}
          context={assistantContext}
          currentText={assistantText}
          onApply={applyAssistantEdit}
        />
      ) : null}
      {helpOpen ? <ShortcutHelp onClose={() => setHelpOpen(false)} /> : null}
      {newWorkspaceOpen ? (
        <NewWorkspaceDialog
          folders={folders}
          onCreate={handleCreateWorkspace}
          onClose={() => setNewWorkspaceOpen(false)}
        />
      ) : null}
    </div>
  );
}
