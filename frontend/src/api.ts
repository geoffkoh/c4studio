// Centralized, typed API client for the c4studio backend.
// All network access goes through these wrappers so error handling and the
// URL scheme live in exactly one place. In dev, "/api" is proxied to the
// FastAPI server (see vite.config.ts); in production the SPA is served from
// the same origin as the backend.

import type {
  AssistantChatReply,
  AssistantChatRequest,
  BundledPack,
  Capabilities,
  CheckResult,
  ExplorerLevel,
  GraphData,
  IconLibrary,
  ImpactResult,
  LayoutResult,
  LoadResult,
  LogoCopy,
  LogoLibrary,
  ModelGraphData,
  SaveConflict,
  SaveSourceResult,
  SingleFile,
  SourceEntry,
  TemplateFormat,
  TemplateInfo,
  SourceResult,
  ModelChecks,
  StatusResult,
  StyleEditPlan,
  StyleEditRequest,
  ViewInfo,
  Workspace,
} from "./types";

/** Raised for any non-2xx API response, carrying the HTTP status. */
export class ApiError extends Error {
  readonly status: number;
  /** The response's `detail`, undecoded. A string for most errors; an
      object for the ones a client has to act on rather than just show —
      see {@link saveConflict}. */
  readonly detail: unknown;

  constructor(status: number, message: string, detail: unknown = null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

/** Build the ApiError for a failed response, message and detail together. */
async function failure(response: Response): Promise<ApiError> {
  const fallback = response.statusText || `HTTP ${response.status}`;
  try {
    const body = (await response.json()) as unknown;
    const detail =
      body && typeof body === "object" && "detail" in body
        ? (body as { detail: unknown }).detail
        : body;
    const message =
      typeof detail === "string" ? detail : JSON.stringify(detail) || fallback;
    return new ApiError(response.status, message, detail);
  } catch {
    return new ApiError(response.status, fallback);
  }
}

/** The structured body of a 409 from {@link saveSource}, or null if the
    error is anything else. Carries the on-disk text, so showing both sides
    of the conflict needs no second round trip. */
export function saveConflict(error: unknown): SaveConflict | null {
  if (!(error instanceof ApiError) || error.status !== 409) return null;
  const detail = error.detail;
  if (
    detail &&
    typeof detail === "object" &&
    (detail as { code?: unknown }).code === "conflict"
  ) {
    return detail as SaveConflict;
  }
  return null;
}

/** Perform a fetch and decode JSON, throwing ApiError on failure. */
async function request<T>(url: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(url, init);
  } catch (cause) {
    throw new ApiError(
      0,
      cause instanceof Error ? cause.message : "Network request failed",
    );
  }
  if (!response.ok) {
    throw await failure(response);
  }
  return (await response.json()) as T;
}

/** GET /api/files -> every source under the root, each with its kind.

    Includes `!include` fragments, which are not loadable but are editable;
    callers that want only what `POST /api/load` accepts filter on
    `kind === "workspace"`. */
export function listFiles(): Promise<SourceEntry[]> {
  return request<SourceEntry[]>("/api/files");
}

/** GET /api/file -> one source file under the root, loaded or not. */
export function getFile(path: string): Promise<SingleFile> {
  return request<SingleFile>(`/api/file?path=${encodeURIComponent(path)}`);
}

/** POST /api/load -> load the workspace at the given relative path. */
export function loadFile(path: string): Promise<LoadResult> {
  return request<LoadResult>("/api/load", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ path }),
  });
}

/** GET /api/status -> live-reload heartbeat for the loaded workspace. */
export function getStatus(): Promise<StatusResult> {
  return request<StatusResult>("/api/status");
}

/** GET /api/checks -> the model check: lint rules and the schema (PP-282). */
export function getModelChecks(): Promise<ModelChecks> {
  return request<ModelChecks>("/api/checks");
}

/** GET /api/source -> DSL files and element definition locations. */
export function getSource(): Promise<SourceResult> {
  return request<SourceResult>("/api/source");
}

/** GET /api/workspace -> the full loaded workspace model. */
export function getWorkspace(): Promise<Workspace> {
  return request<Workspace>("/api/workspace");
}

/** POST /api/check -> diagnostics for text that may not be on disk.

    `path` is the root-relative file the buffer belongs to; a buffer that
    is part of the loaded workspace is checked in its root's context, so a
    fragment reports its own problems rather than "no workspace block".
    Writes nothing and changes no server state. */
export function checkSource(
  path: string,
  content: string,
  root?: string,
): Promise<CheckResult> {
  return request<CheckResult>("/api/check", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ path, content, ...(root ? { root } : {}) }),
  });
}

/** PUT /api/source -> write DSL text to a file under the root.

    `fingerprint` is the file as this client last saw it; pass `null` to
    assert the file does not exist yet (creating one). A mismatch throws
    ApiError with status 409, whose message carries the on-disk content so
    the caller can show both sides. `force` overwrites regardless, and
    should only be set after a person has seen the conflict and chosen. */
export function saveSource(
  path: string,
  content: string,
  fingerprint: string | null,
  force = false,
): Promise<SaveSourceResult> {
  return request<SaveSourceResult>("/api/source", {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ path, content, fingerprint, force }),
  });
}

/** POST /api/style -> the text edit that recolours an element or a line
    (PP-231). Writes nothing: the caller saves or buffers each file. */
export function planStyleEdit(
  edit: StyleEditRequest,
  buffers: Record<string, string>,
): Promise<StyleEditPlan> {
  return request<StyleEditPlan>("/api/style", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ...edit, buffers }),
  });
}

/** GET /api/icons -> the icon library beside the workspace (PP-233). */
export function listIcons(): Promise<IconLibrary> {
  return request<IconLibrary>("/api/icons");
}

/** Where one library icon is served, for a thumbnail or a preview. */
export function iconFileUrl(path: string): string {
  return `/api/icons/file?path=${encodeURIComponent(path)}`;
}

let bundled: Promise<BundledPack[]> | null = null;

/** GET /api/icons/bundled -> the packs c4studio ships, read once (PP-239). */
export function listBundledIcons(): Promise<BundledPack[]> {
  bundled ??= request<{ packs: BundledPack[] }>("/api/icons/bundled").then(
    (body) => body.packs,
    (err: unknown) => {
      bundled = null;
      throw err;
    },
  );
  return bundled;
}

/** Where one bundled icon is served, for a thumbnail or a preview. */
export function bundledIconUrl(pack: string, name: string): string {
  return `/api/icons/bundled/${encodeURIComponent(pack)}/${encodeURIComponent(name)}.svg`;
}

/** POST /api/icons/bundled/copy -> the icon's copy in the workspace, root-relative. */
export function copyBundledIcon(pack: string, name: string): Promise<{ path: string; written: boolean }> {
  return request("/api/icons/bundled/copy", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ pack, name }),
  });
}

/** GET /api/logos -> the workspace's images and its logo (PP-238). */
export function listLogos(): Promise<LogoLibrary> {
  return request<LogoLibrary>("/api/logos");
}

/** GET /api/logos/aspect -> one image's width over height, or null. */
export async function logoAspect(path: string): Promise<number | null> {
  const result = await request<{ aspect: number | null }>(
    `/api/logos/aspect?path=${encodeURIComponent(path)}`,
  );
  return result.aspect;
}

/** POST /api/logos/copy -> copy a picked file into `brand/` (PP-238), or
    with `dryRun` only say where it would go. */
export function copyLogo(name: string, content: string, dryRun: boolean): Promise<LogoCopy> {
  return request<LogoCopy>("/api/logos/copy", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name, content, dry_run: dryRun }),
  });
}

/** POST /api/folder -> create an empty folder under the root. */
export function createFolder(path: string): Promise<{ path: string }> {
  return request<{ path: string }>("/api/folder", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ path }),
  });
}

/** POST /api/rename -> move a listed source file. Never clobbers: an
    existing destination comes back as a 409. */
export function renameSource(
  path: string,
  to: string,
): Promise<{ path: string; from: string }> {
  return request<{ path: string; from: string }>("/api/rename", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ path, to }),
  });
}

/** DELETE /api/file -> remove one listed source file. */
export function deleteFile(path: string): Promise<{ deleted: string }> {
  return request<{ deleted: string }>(
    `/api/file?path=${encodeURIComponent(path)}`,
    { method: "DELETE" },
  );
}

/** DELETE /api/folder -> remove an empty folder. */
export function deleteFolder(path: string): Promise<{ deleted: string }> {
  return request<{ deleted: string }>(
    `/api/folder?path=${encodeURIComponent(path)}`,
    { method: "DELETE" },
  );
}

/** POST /api/assistant/chat -> the assistant's reply to one message.

    The only call in this client that leaves the machine. Refused with 403
    unless the server was started with `--assistant`; 503 when the optional
    dependency or ANTHROPIC_API_KEY is missing; 404 when the conversation is
    gone (the server restarted). A reply may carry a proposed file, which
    the caller shows as a diff; nothing is written. */
export function sendAssistantMessage(
  body: AssistantChatRequest,
): Promise<AssistantChatReply> {
  return request<AssistantChatReply>("/api/assistant/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

/** POST /api/assistant/chat/{id}/proposals/{pid} -> tell the assistant
    whether a proposal was applied, for its next reply. */
export function decideAssistantProposal(
  conversationId: string,
  proposalId: string,
  decision: "applied" | "rejected",
): Promise<{ ok: boolean }> {
  return request<{ ok: boolean }>(
    `/api/assistant/chat/${encodeURIComponent(conversationId)}/proposals/${encodeURIComponent(proposalId)}`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ decision }),
    },
  );
}

/** DELETE /api/assistant/chat/{id} -> forget a conversation. */
export function clearAssistantChat(conversationId: string): Promise<{ ok: boolean }> {
  return request<{ ok: boolean }>(
    `/api/assistant/chat/${encodeURIComponent(conversationId)}`,
    { method: "DELETE" },
  );
}

/** GET /api/templates -> the starter workspaces this server ships. */
export function listTemplates(): Promise<TemplateInfo[]> {
  return request<TemplateInfo[]>("/api/templates");
}

/** GET /api/templates/{name} -> one starter workspace, optionally renamed.

    Rendered server-side so the name substitution has one implementation,
    the one `c4 new` uses. The caller writes the result through the normal
    save path, which is why creating a workspace needs no route of its own. */
export function getTemplate(
  name: string,
  format: TemplateFormat,
  workspaceName?: string,
): Promise<{ name: string; content: string }> {
  const query = new URLSearchParams({ format });
  if (workspaceName) query.set("workspace", workspaceName);
  return request<{ name: string; content: string }>(
    `/api/templates/${encodeURIComponent(name)}?${query}`,
  );
}

/** GET /api/capabilities -> what this server allows. Needs no workspace. */
export function getCapabilities(): Promise<Capabilities> {
  return request<Capabilities>("/api/capabilities");
}

/** GET /api/perspectives/{name}/values -> live values, keyed by the URL
    they were read from (PP-179).

    Keyed by URL because a relationship declared in DSL has no id of its
    own, and because two items watching one endpoint should cost one
    request. Refuses with 403 unless the server was started with
    `--dynamic-perspectives`. */
export function getPerspectiveValues(
  name: string,
): Promise<{ values: Record<string, string> }> {
  return request<{ values: Record<string, string> }>(
    `/api/perspectives/${encodeURIComponent(name)}/values`,
  );
}

/** GET /api/impact/{id} -> what else is involved when the element
    changes (PP-193): the answer `c4 impact --json` gives, plus the
    element's family. 404 when the model has no such element. */
export function getImpact(elementId: string): Promise<ImpactResult> {
  return request<ImpactResult>(`/api/impact/${encodeURIComponent(elementId)}`);
}

/** GET /api/views -> the index of views in the loaded workspace. */
export function listViews(): Promise<ViewInfo[]> {
  return request<ViewInfo[]>("/api/views");
}

/** GET /api/model/graph -> the full-model explorer graph at a level. */
export function getModelGraph(level: ExplorerLevel): Promise<ModelGraphData> {
  return request<ModelGraphData>(`/api/model/graph?level=${level}`);
}

/** GET /api/views/{key}/graph -> React Flow graph data for a view.

    `null` omits a parameter, telling the server to apply the state saved
    in the layout sidecar; an array — even an empty one — is sent
    explicitly and overrides what is saved. */
export function getViewGraph(
  key: string,
  expand: string[] | null = null,
  collapse: string[] | null = null,
): Promise<GraphData> {
  const params = new URLSearchParams();
  // Repeated rather than joined: a group's name may hold a comma. An empty
  // list is one empty value, which is not the same as leaving it out.
  for (const [name, ids] of [["expand", expand], ["collapse", collapse]] as const) {
    if (ids === null) continue;
    for (const id of ids.length > 0 ? ids : [""]) params.append(name, id);
  }
  const query = params.size ? `?${params.toString()}` : "";
  return request<GraphData>(
    `/api/views/${encodeURIComponent(key)}/graph${query}`,
  );
}

/** POST /api/views/{key}/expansion -> persist expand/collapse UI state. */
export function saveExpansion(
  key: string,
  expanded: string[],
  collapsed: string[],
): Promise<LayoutResult> {
  return request<LayoutResult>(
    `/api/views/${encodeURIComponent(key)}/expansion`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ expanded, collapsed }),
    },
  );
}

/** PUT /api/views/{key}/line-style -> save the view's line style (PP-222). */
export function saveLineStyle(key: string, style: string): Promise<LayoutResult> {
  return request<LayoutResult>(
    `/api/views/${encodeURIComponent(key)}/line-style`,
    {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ style }),
    },
  );
}

/** DELETE /api/views/{key}/layout -> discard saved positions for a view. */
export function deleteLayout(key: string): Promise<{ reset: string }> {
  return request<{ reset: string }>(
    `/api/views/${encodeURIComponent(key)}/layout`,
    { method: "DELETE" },
  );
}

/** A named layout of one view (PP-197), as the server lists it. */
export interface SavedLayout {
  name: string;
  /** ISO timestamp of when it was last saved. */
  savedAt: string;
}

function layoutsRequest<T>(key: string, path: string, body?: object): Promise<T> {
  return request<T>(`/api/views/${encodeURIComponent(key)}/layouts${path}`, {
    method: body ? "POST" : "GET",
    ...(body
      ? {
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        }
      : {}),
  });
}

/** GET /api/views/{key}/layouts -> the view's named layouts, by name. */
export async function listLayouts(key: string): Promise<SavedLayout[]> {
  return (await layoutsRequest<{ layouts: SavedLayout[] }>(key, "")).layouts;
}

/** POST /api/views/{key}/layouts -> keep the working layout under a name.

    An existing name throws ApiError 409 unless `overwrite` is set. The
    server copies what the sidecar holds, so save the working layout first. */
export async function saveNamedLayout(
  key: string,
  name: string,
  overwrite = false,
): Promise<SavedLayout[]> {
  return (
    await layoutsRequest<{ layouts: SavedLayout[] }>(key, "", { name, overwrite })
  ).layouts;
}

/** POST /api/views/{key}/layouts/apply -> make a named layout the working one. */
export function applyNamedLayout(
  key: string,
  name: string,
): Promise<{ applied: string }> {
  return layoutsRequest<{ applied: string }>(key, "/apply", { name });
}

/** POST /api/views/{key}/layouts/delete -> forget a named layout. */
export async function deleteNamedLayout(
  key: string,
  name: string,
): Promise<SavedLayout[]> {
  return (
    await layoutsRequest<{ layouts: SavedLayout[] }>(key, "/delete", { name })
  ).layouts;
}

/** POST /api/views/{key}/layout -> persist node positions and boundary sizes. */
export function saveLayout(
  key: string,
  positions: Record<string, [number, number]>,
  sizes: Record<string, [number, number]> = {},
  waypoints: Record<string, [number, number][]> = {},
  labels: Record<string, [number, number]> = {},
  chrome: Record<string, [number, number]> = {},
  routing: Record<string, "orthogonal" | "elk"> = {},
  sides: Record<string, { source?: string; target?: string }> = {},
): Promise<LayoutResult> {
  return request<LayoutResult>(
    `/api/views/${encodeURIComponent(key)}/layout`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        positions,
        sizes,
        waypoints,
        labels,
        chrome,
        routing,
        sides,
      }),
    },
  );
}
