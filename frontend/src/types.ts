// Type definitions mirroring the FastAPI backend contract exactly.
// The backend (src/c4studio/webapp/server.py + graph.py) is the source
// of truth; keep these shapes in sync with it.

import type {
  ElementMarks,
  ElementNotation,
  RelationshipMarks,
  RelationshipNotation,
} from "@c4studio/diagram-core";

/** One entry from GET /api/views. */
export interface ViewInfo {
  key: string;
  type: string;
  title: string;
  element_id: string;
  /** Only systemContext/container/component views are renderable. */
  supported: boolean;
  /**
   * The view the DSL marks `default`, which the server also sorts first.
   * It has been in `/api/views` since PP-119 and was never modelled here,
   * so nothing read it — and the app opened with no view selected.
   */
  default: boolean;
}

/** Response body from POST /api/load. */
export interface LoadResult {
  path: string;
  name: string;
  views: ViewInfo[];
  /** What the workspace was read from (PP-286). */
  format?: SourceEntry["format"] | null;
  /** False for a source the Studio draws but does not edit: a FINOS CALM
      architecture that locks itself with `c4studio.calm.readOnly` (PP-322).
      Absent from older servers: editable. */
  modelEditable?: boolean;
  /** Whether the details card can recolour (POST /api/style): DSL, and
      CALM through its theme file (PP-324). Absent from older servers: as
      modelEditable. */
  styleEditable?: boolean;
  /** Whether "only this element" is offered, which gives the element a tag
      of its own: DSL only, since CALM has no tags (PP-324). */
  elementStyleEditable?: boolean;
}

/** Node kinds emitted by the graph builder (data.kind). */
export type NodeKind =
  | "person"
  | "person-external"
  | "system"
  | "system-external"
  | "container"
  | "component"
  | "custom"
  | "boundary"
  | "infrastructure"
  | "container-instance"
  | "system-instance";

/** A React Flow node as returned by GET /api/views/{key}/graph. */
export interface GNode {
  id: string;
  data: {
    label: string;
    kind: string;
    color: string | null;
    technology: string;
    description: string;
    tags: string[];
    /** On boundary nodes: what the boundary is (e.g. "Deployment Node"). */
    boundaryLabel?: string;
    /** Tag-based style overrides (DSL styles block), when defined. */
    background?: string;
    textColor?: string;
    /** Structurizr shape name, e.g. "Cylinder", "Box", "Person". */
    shape?: string;
    /** Outline from the element style: "Solid" | "Dashed" | "Dotted". */
    border?: string;
    stroke?: string;
    strokeWidth?: number;
    /** Percentage, as Structurizr spells it. */
    opacity?: number;
    /** False when an element style declares `metadata false`. */
    showMetadata?: boolean;
    /** On containers that can be expanded in place (container views). */
    expandable?: boolean;
    /** On boundary nodes produced by expanding a container. */
    expanded?: boolean;
    /** What a style's `c4studio.*` drawing properties set (PP-363). */
    notation?: ElementNotation;
    /** What its own `c4studio.*` properties put on the box (PP-367). */
    marks?: ElementMarks;
    /** Left out by the view's `c4studio.highlight` (PP-413). */
    muted?: boolean;
    /** The element's perspectives, own then inherited (instances). */
    perspectives?: GPerspective[];
    /** `properties`, without `c4studio.*` settings; absent when none
        (PP-205). */
    properties?: Record<string, string>;
    /** From a `c4studio.badge` element style property (PP-208). */
    badgeColor?: string;
    /** Every element style rule that matched, in resolution order; the
        last wins where they overlap (PP-230). */
    matchedStyles?: string[];
    /** The tag every element of this kind carries implicitly
        (`Container`…): what "all of these" styles when no more specific
        rule matched (PP-231). */
    kindTag?: string;
    /** Which rule set each colour the card edits (PP-231). */
    styleOrigins?: Partial<Record<"background" | "color" | "stroke" | "icon" | "iconPosition", GStyleOrigin>>;
    /** The icon drawn: a `data:` URI for a file, else a theme's URL. */
    icon?: string;
    /** `Bottom` or `Left`; over the text without it (PP-235). */
    iconPosition?: string;
    /** The style's `icon` as written; `icon` is the embedded image (PP-232). */
    iconSource?: string;
    /** The icon drawn in this one colour (`c4studio.iconTint`, PP-234). */
    iconTint?: string;
  };
  /** Present on nodes nested inside a boundary group node. */
  parentId?: string;
  /** Usually ABSENT; when missing the frontend runs its own layout. */
  position?: { x: number; y: number };
  /** Persisted boundary dimensions, when the user resized it. */
  size?: { width: number; height: number };
}

/** One legend row. `kind` says which half of the shape applies: an
    element row draws a swatch of the node, a relationship row draws the
    line with an arrowhead. A relationship row carries only what a style
    set — the renderers supply the rest from the line defaults. */
export interface GLegendEntry {
  kind: "element" | "relationship";
  label: string;
  colour?: string;
  shape?: string;
  border?: string;
  /** A styled boundary's outline (PP-364). */
  stroke?: string;
  strokeWidth?: number;
  notation?: ElementNotation & RelationshipNotation;
  /** The row explains one style rule, which sets only these (PP-383). */
  cue?: boolean;
  textColour?: string;
  opacity?: number;
  lineStyle?: string;
  thickness?: number;
}

/** One perspective on a node or edge, with any `Perspective:` style
    already resolved by the server. Paint fields are absent when no style
    set them. */
export interface GPerspective {
  name: string;
  description: string;
  value: string;
  /** Set when the value is read from here rather than written in the DSL
      — a dynamic perspective, refreshed by the server (PP-179). */
  url?: string;
  /** Element paint. */
  background?: string;
  textColor?: string;
  stroke?: string;
  /** Relationship paint. */
  color?: string;
}

/** One element a change reaches, from GET /api/impact/{id} (PP-193). */
export interface ImpactHop {
  id: string;
  name: string;
  kind: string;
  /** Relationships away; 1 is a direct neighbour. */
  depth: number;
  /** The element it was reached from. */
  via: string;
}

/** GET /api/impact/{id}: what else is involved when the element changes. */
export interface ImpactResult {
  element: { id: string; name: string; kind: string };
  /** What reaches it, nearest first. */
  dependents: ImpactHop[];
  /** What it reaches, nearest first. */
  dependencies: ImpactHop[];
  /** Keys of the views that draw it. */
  views: string[];
  /** What contains it and what it contains: the change itself. */
  family: string[];
}

/** A React Flow edge as returned by GET /api/views/{key}/graph. */
export interface GEdge {
  id: string;
  source: string;
  target: string;
  label: string;
  /** 1-based step number; only present on dynamic-view edges. */
  order?: number;
  /** The one relationship this line draws, for the details card. Absent
      when it stands for several — a lifted edge (PP-205). */
  relationship?: {
    description: string;
    technology: string;
    properties: Record<string, string>;
  };
  /** On a line merged by collapsing a group, whose descriptions differ:
      the `marker` of the entry in `notes` it stands for (PP-229). */
  note?: number;
  /** Every relationship style rule that matched, `Relationship` included,
      in resolution order (PP-230). */
  matchedStyles?: string[];
  /** The tag of the rule that set the colour and the dash pattern
      (PP-231). */
  styleOrigins?: Partial<Record<"color" | "style", string>>;
  /** Manual bend points in flow coordinates, from the layout sidecar. */
  waypoints?: [number, number][];
  /** Set once re-routed by dragging a segment (PP-196), or `elk` while it
      keeps the route ELK drew (PP-278): `waypoints` are then the corners
      of an orthogonal route. */
  routing?: "orthogonal" | "elk";
  /** A relationship style's `routing Orthogonal` (PP-209): drawn
      orthogonally whatever the toolbar's line style, but never saved. */
  styleRouting?: "orthogonal";
  /** A relationship style's `fontSize` and `width` as written (PP-436). */
  styleFontSize?: number;
  styleWidth?: number;
  /** Sides a re-routed edge's ends are pinned to (PP-201). */
  sides?: {
    source?: "top" | "right" | "bottom" | "left";
    target?: "top" | "right" | "bottom" | "left";
  };
  /** Dragged label offset from its default place, from the sidecar. */
  labelOffset?: [number, number];
  /** Resolved relationship-style paint; absent fields use the defaults
      (dashed, per upstream Structurizr). */
  /** What a style's `c4studio.*` drawing properties set (PP-363). */
  notation?: RelationshipNotation;
  /** What its own `c4studio.*` properties add to the line (PP-367). */
  marks?: RelationshipMarks;
  /** Left out by the view's `c4studio.highlight` (PP-413). */
  muted?: boolean;
  color?: string;
  lineStyle?: string;
  thickness?: number;
  opacity?: number;
  /** Present only on an edge that is one relationship, not a lift of
      several. */
  perspectives?: GPerspective[];
}

/** One numbered marker on merged lines, and the relationships it stands
    for. Mirrors `MergedNote` in diagram-core's `notes.ts`. */
export interface GMergedNote {
  marker: number;
  /** A line's own `c4studio.ref` number, not a merged line's (PP-382). */
  reference?: boolean;
  relationships: {
    source: string;
    target: string;
    description: string;
    technology: string;
    properties?: Record<string, string>;
  }[];
}

/** Response body from GET /api/views/{key}/graph. */
export interface GraphData {
  nodes: GNode[];
  edges: GEdge[];
  /** dagre rank direction from the view's autoLayout: TB, BT, LR or RL. */
  rankDirection: "TB" | "BT" | "LR" | "RL";
  /** Separations from the view's autoLayout; the viewer's defaults when
      the view declares none. */
  rankSeparation?: number;
  nodeSeparation?: number;
  /** The view's auto-layout engine from `c4studio.layout.engine`:
      `elk` (the server's default, PP-305) or `dagre` (PP-277). */
  layoutEngine?: string;
  /** Distinct element styles used by this view, for the legend. */
  legend?: GLegendEntry[];
  /** What each merged line's `[n]` stands for, keyed in the legend
      (PP-229). */
  notes?: GMergedNote[];
  /** How many model elements and relationships carry each tag, the
      implicit ones (`Element`, `Container`…) included (PP-231). */
  styleTagCounts?: {
    element: Record<string, number>;
    relationship: Record<string, number>;
  };
  /** Every perspective name in the model, sorted; offered by the picker. */
  /** The `Workspace:Icon` logo drawn before the title (PP-237). */
  workspaceIcon?: { src: string; aspect?: number };
  perspectives?: string[];
  /** Expansion state the server applied — the request's explicit lists, or
      the layout sidecar's saved state when the request named none. Clients
      seed their toggles from these on first load of a view. */
  expandedIds?: string[];
  collapsedIds?: string[];
  /** Dragged title/legend positions from the sidecar, keyed "title" /
      "legend"; absent chrome keeps its computed placement. */
  chrome?: Record<string, [number, number]>;
  /** The view's line style from the layout sidecar (PP-222): "bezier",
      "straight", "step" or "smoothstep". Absent, the browser's own. */
  lineStyle?: string;
}

/** Response body from POST /api/views/{key}/layout. */
export interface LayoutResult {
  saved: string;
}

/** Response body from GET /api/capabilities — what this server allows.

    `features` is an open map: a newer server may report keys this client
    does not know, and must be free to. Read it defensively. */
export interface Capabilities {
  readOnly: boolean;
  mode: "studio" | "viewer";
  version: string;
  features: Record<string, boolean>;
}

/** Abstraction level rendered by the full-model explorer. */
export type ExplorerLevel = "systems" | "containers" | "components";

/** One entry of the explorer's flat element search index. */
export interface ModelElement {
  id: string;
  name: string;
  kind: string;
  technology: string;
  description: string;
  tags: string[];
  /** `properties`, in source order, without `c4studio.*` settings.
      Absent from servers older than PP-203. */
  properties?: Record<string, string>;
  /** Human-readable ancestry path, e.g. "Internet Banking › API". */
  parent: string;
  /** Shallowest explorer level at which this element has its own node. */
  level: ExplorerLevel;
}

/** A declared model relationship (implied ones are excluded). */
export interface ModelRelationship {
  id: string;
  source_id: string;
  destination_id: string;
  description: string;
  technology: string;
  /** As on `ModelElement`. */
  properties?: Record<string, string>;
}

/** Response body from GET /api/model/graph. */
export interface ModelGraphData {
  nodes: GNode[];
  edges: GEdge[];
  rankDirection: "TB" | "BT" | "LR" | "RL";
  elements: ModelElement[];
  relationships: ModelRelationship[];
  /** Element id -> keys of the supported views the element appears in. */
  views_by_element: Record<string, string[]>;
}

/** Response body from GET /api/status (live-reload heartbeat). */
export interface StatusResult {
  path: string | null;
  /** Increments on every successful server-side reload. */
  generation: number;
  /** Parse error from the last failed reload; old workspace still served. */
  error: string | null;
  /** Constructs the parser understood but skipped in the loaded workspace.
      Absent from servers older than PP-122. */
  diagnostics?: DslDiagnostic[];
  /** The model check's token (PP-282): refetch /api/checks when it changes. */
  checks?: string;
  /** As LoadResult.modelEditable, for the workspace now loaded. */
  modelEditable?: boolean;
  /** As LoadResult.styleEditable, for the workspace now loaded. */
  styleEditable?: boolean;
  /** As LoadResult.elementStyleEditable, for the workspace now loaded. */
  elementStyleEditable?: boolean;
}

/** One problem the parser found, positioned so an editor can place it.

    `path` is root-relative, matching the keys `GET /api/source` uses, so a
    diagnostic can be matched to the file it belongs to. `column` is
    1-based and `endColumn` exclusive; both may be null for a whole-line
    diagnostic. Shape matches `c4 check --json`, which the VS Code
    extension already consumes — one contract, not two. */
export interface DslDiagnostic {
  path: string | null;
  line: number | null;
  column: number | null;
  endColumn: number | null;
  severity: "error" | "warning";
  code: string;
  message: string;
  /** The element a model check is about (PP-282); absent on parse
      problems, which are about text rather than an element. */
  elementId?: string;
}

/** Response body from GET /api/checks: the model check (PP-282) — the
    rules `c4 lint` runs, and the workspace's schema. Findings have the
    shape of `c4 lint --json`. */
export interface ModelChecks {
  /** Changes when the check would; the heartbeat carries the same value. */
  token: string;
  findings: DslDiagnostic[];
  /** The schema checked against, root-relative, when the workspace names one. */
  schema: string | null;
  /** Why the named schema could not be used; the built-in rules still ran. */
  schemaError: string | null;
  /** Why `c4studio.lint.json` could not be read; defaults were used. */
  configError?: string | null;
}

/** Response body from PUT /api/source. */
export interface SaveSourceResult {
  path: string;
  /** The file's hash after writing — the baseline for the next save. */
  fingerprint: string;
  /** Reload generation after the save. The client adopts this so the poll
      does not treat its own save as someone else's edit. */
  generation: number;
  /** Whether the saved file was part of the loaded workspace. */
  reloaded: boolean;
  /** Parse error, when the saved text does not parse. The file is still
      written; the previous workspace keeps being served. */
  error: string | null;
  diagnostics: DslDiagnostic[];
  views: ViewInfo[];
}

/** Body of a 409 from PUT /api/source: someone else changed the file. */
export interface SaveConflict {
  code: "conflict";
  path: string;
  /** Hash of what is actually on disk now. */
  fingerprint: string | null;
  /** The on-disk text, so a diff needs no second round trip. */
  content: string | null;
}

/** Response body from POST /api/check. */
export interface CheckResult {
  /** False when any diagnostic is an error; warnings still parse. */
  ok: boolean;
  diagnostics: DslDiagnostic[];
  /** Workspace name from the buffer, or null when it did not parse. */
  name: string | null;
  /** Views the buffer would produce — lets the editor preview a view
      appearing or disappearing before anything is saved. */
  views: ViewInfo[];
}

// ---------------------------------------------------------------------------
// Workspace model (GET /api/workspace). Only the fields used by the element
// tree are declared strictly; the full dataclass asdict payload carries more.
// ---------------------------------------------------------------------------

export interface Person {
  id: string;
  name: string;
  description: string;
}

export interface Component {
  id: string;
  name: string;
  technology: string;
}

export interface Container {
  id: string;
  name: string;
  technology: string;
  components: Component[];
}

export interface SoftwareSystem {
  id: string;
  name: string;
  description: string;
  containers: Container[];
}

export interface Relationship {
  id: string;
  source_id: string;
  destination_id: string;
  description: string;
}

export interface WorkspaceModel {
  people: Person[];
  software_systems: SoftwareSystem[];
  relationships: Relationship[];
}

export interface DocSection {
  content: string;
  format: string;
  title: string;
  filename: string;
  order: number;
  /** Its folder from the served one, which its images start from; empty
      when it was not read from a file there. */
  folder: string;
}

export interface DocDecision {
  id: string;
  title: string;
  date: string;
  status: string;
  content: string;
  format: string;
  filename: string;
  folder: string;
}

export interface WorkspaceDocumentation {
  sections: DocSection[];
  decisions: DocDecision[];
}

/** A proposed rewrite of one file, from the assistant (PP-301). Shown as a
    diff against `original`, the text it was proposed against; applying it
    is an ordinary edit to the editor's buffer, never a save. */
export interface AssistantProposal {
  id: string;
  path: string;
  content: string;
  summary: string;
  original: string;
  /** What c4studio's checks found in the proposed file, such as a CALM
      relationship naming a missing node (PP-325). Absent from older servers. */
  findings?: string[];
}

/** Response body from POST /api/assistant/chat.

    `filesSent` is derived server-side from what was actually sent this
    time, so the window can name the files rather than describe them. This
    is the one endpoint whose request leaves the machine. */
export interface AssistantChatReply {
  conversationId: string;
  text: string;
  proposal: AssistantProposal | null;
  /** Something the model proposed that could not be offered, said plainly. */
  note: string;
  refused: boolean;
  refusalReason: string;
  model: string;
  usage: { inputTokens: number; outputTokens: number; cacheReadTokens: number };
  filesSent: string[];
}

/** Body for POST /api/assistant/chat. */
export interface AssistantChatRequest {
  conversation_id: string | null;
  message: string;
  /** Unsaved editor buffers, sent in place of the files on disk. */
  buffers: { path: string; content: string }[];
  view: string | null;
  editor_path: string | null;
}

/** One starter workspace from GET /api/templates. */
export interface TemplateInfo {
  name: string;
  summary: string;
  /** Its language. A name is in the list once for each. */
  format: TemplateFormat;
  /** What a new file of that language ends in. */
  suffix: string;
}

export type TemplateFormat = "dsl" | "calm";

/** One entry from GET /api/files.

    `kind` says what the file is, not merely whether it is offered: a
    `workspace` can be loaded on its own, a `fragment` only exists to be
    `!include`-ed and can only be edited. Fragments used to be hidden,
    which made them unreachable from the UI despite being valid edit
    targets. */
export interface SourceEntry {
  path: string;
  /** `data`: JSON that is not a workspace (lint configuration, schemas):
      editable, never loaded. */
  kind: SourceKind;
  /** A workspace's format; empty for a fragment or data. */
  format?: "" | "dsl" | "structurizr-json" | "calm";
}

/** What a listed source file is (see `c4studio.sources.classify`). */
export type SourceKind = "workspace" | "fragment" | "data";

/** Response body from GET /api/file — one source file, loaded or not. */
export interface SingleFile {
  path: string;
  content: string;
  fingerprint: string | null;
  editable: boolean;
}

/** One DSL file from GET /api/source. */
export interface SourceFile {
  path: string;
  content: string;
  /** Content hash, sent back on save so an edit made elsewhere in the
      meantime is a conflict rather than a silent overwrite. Absent from
      servers older than PP-124. */
  fingerprint?: string | null;
  /** False when the file is not valid UTF-8: it is shown with the bad
      bytes replaced, but writing it back would destroy them, so the
      editor must stay read-only for it. */
  editable?: boolean;
}

/** Where an element is defined, from GET /api/source. */
export interface SourceLocation {
  path: string;
  line: number;
}

/** The rule that set one of an element's colours (PP-231). */
export interface GStyleOrigin {
  tag: string;
  /** From a theme rather than the workspace's own styles. */
  theme: boolean;
}

/** Body for POST /api/style (PP-231): one of `tag` and `element`. */
export interface StyleEditRequest {
  kind: "element" | "relationship";
  property: string;
  /** `null` removes the property from the rule. */
  value: string | null;
  tag?: string;
  element?: string;
}

/** One icon the picker offers, from GET /api/icons (PP-233). */
export interface LibraryIcon {
  /** Relative to the root, as the API's other paths are. */
  path: string;
  /** What a person would call it: "Lambda", "database (solid)". */
  name: string;
  /** The first folder under icons/, or "" for loose files. */
  pack: string;
  /** A style already names it. */
  used: boolean;
  /** Drawn in `currentColor`, so the diagram paints it in the text colour (PP-246). */
  tint: boolean;
}

/** Response from GET /api/icons: `icons/` beside the workspace. */
export interface IconLibrary {
  folder: string;
  exists: boolean;
  truncated: boolean;
  icons: LibraryIcon[];
}

/** One icon a pack c4studio ships, from GET /api/icons/bundled (PP-239). */
export interface BundledIcon {
  /** The file name without `.svg`: "database", "server-2". */
  name: string;
  category: string;
  /** Space-separated, for search. */
  tags: string;
}

/** A pack c4studio ships: Tabler, MIT. */
export interface BundledPack {
  name: string;
  version: string;
  /** Where a picked icon is copied, beside the workspace file. */
  folder: string;
  icons: BundledIcon[];
}

/** One image the logo picker lists, from GET /api/logos (PP-238). */
export interface LogoImage {
  /** Relative to the root, as the API's other paths are. */
  path: string;
  /** Bytes: past `LogoLibrary.maxBytes` it is listed but not usable. */
  size: number;
  /** In brand/ or named like a logo. */
  suggested: boolean;
}

/** Response from GET /api/logos. */
export interface LogoLibrary {
  /** The workspace file's folder, root-relative. */
  folder: string;
  /** Where a file picked from the machine is copied. */
  brandFolder: string;
  maxBytes: number;
  truncated: boolean;
  /** The `Workspace:Icon` rule's icon: a root-relative path, or a URL. */
  current: string | null;
  /** A theme sets the logo; no rule in the workspace does. */
  fromTheme: boolean;
  /** A `branding { logo }` no longer drawn, while nothing else is. */
  branding: string | null;
  images: LogoImage[];
}

/** Response from POST /api/logos/copy. */
export interface LogoCopy {
  path: string;
  /** The workspace already holds this file: it is used where it is. */
  existing: boolean;
  written: boolean;
}

/** Response from POST /api/style: each changed file's new text. */
export interface StyleEditPlan {
  files: { path: string; content: string }[];
  tag: string;
  newTag: boolean;
}

/** Where a style rule is written, from GET /api/source (PP-230). A
    theme's rules come from a URL and never appear. */
export interface StyleLocation {
  kind: "element" | "relationship";
  tag: string;
  path: string;
  line: number;
}

/** Response body from GET /api/source. */
export interface SourceResult {
  files: SourceFile[];
  locations: Record<string, SourceLocation>;
  /** Every style rule in source order; a tag may appear more than once. */
  styles: StyleLocation[];
}

export interface Workspace {
  name: string;
  description: string;
  /** The `Workspace:Icon` style's icon, for the top bar (PP-237). */
  icon?: string | null;
  model: WorkspaceModel;
  documentation: WorkspaceDocumentation;
}
