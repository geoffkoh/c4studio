import { useEffect, useMemo, useRef, useState, type KeyboardEvent, type ReactNode } from "react";
import { useReactFlow, type Edge, type Node, type Viewport } from "reactflow";

import { noteLine, type WorkspaceLogo } from "@c4studio/diagram-core";

import { listLogos } from "../api";
import { panToReveal } from "../keepInView";
import type { GraphData, ImpactResult, LogoLibrary, StyleEditRequest, StyleLocation } from "../types";
import { ElementDetails, KIND_LABELS } from "./ElementDetails";
import { IconPicker, type IconPickRequest } from "./IconPicker";
import { LogoPicker } from "./LogoPicker";
import { StyleEditor, type StylePreview, type StyleTarget } from "./StyleEditor";

interface DiagramDetailsProps {
  /** React Flow's nodes and edges: what is selected lives on these. */
  nodes: Node[];
  edges: Edge[];
  /** The payload they were built from: what the server knows about each. */
  payload: GraphData | null;
  onSelectNode: (id: string) => void;
  onShowDefinition?: (elementId: string) => void;
  /** Open a CALM node's `detailed-architecture` (PP-293): a file beside
      the architecture, loaded in its place. Absent: shown as text only. */
  onOpenDetail?: (reference: string) => void;
  /** Where each style rule is written, and the way to it (PP-230). */
  styleLocations?: StyleLocation[];
  onShowStyle?: (kind: StyleLocation["kind"], tag: string) => void;
  /** Recolouring from the card (PP-231); absent in Viewer mode, where the
      server refuses DSL writes, so nothing offers them. */
  styleEditing?: {
    onEdit: (edit: StyleEditRequest) => Promise<string>;
    onPreview: (preview: StylePreview) => void;
    /** Offer "only this element"; false for CALM, which has no tags. */
    elementScope?: boolean;
  };
  /** The workspace's logo (PP-238), shown with nothing selected. */
  workspace?: {
    /** The diagram's title, beside the logo in the picker's preview. */
    title: string;
    /** Paint a logo on the title before it is written; `null` ends it. */
    onPreview: (logo: WorkspaceLogo | null) => void;
    /** Bumped to open the picker from outside: a click on the title's logo. */
    pickRequest: number;
    /** The picker closed: `true` when a logo was written. */
    onPickClosed?: (used: boolean) => void;
  };
  /** The impact overlay (PP-193); absent where it is not offered. */
  impact?: {
    shown: ImpactResult | null;
    failed: boolean;
    onShow: (elementId: string) => void;
    onClear: () => void;
  };
  onClose: () => void;
}

/**
 * The Diagrams page's details card (PP-205): whatever is selected, shown
 * through the same `ElementDetails` as the Explorer's panel.
 *
 * It follows the selection rather than opening on it — selecting is also
 * how a drag starts, and arranging is what this page is mostly for — so
 * with nothing (or several things) selected it stays open and says so,
 * instead of flickering shut between clicks.
 */
export function DiagramDetails({
  nodes,
  edges,
  payload,
  onSelectNode,
  onShowDefinition,
  onOpenDetail,
  styleLocations,
  onShowStyle,
  styleEditing,
  workspace,
  impact,
  onClose,
}: DiagramDetailsProps) {
  // The icon picker takes the card over while it is open (PP-233).
  const [picking, setPicking] = useState<IconPickRequest | null>(null);
  // As does the logo picker (PP-238), opened over whatever was selected.
  const [pickingLogo, setPickingLogo] = useState<{ ownerId: string | null } | null>(null);
  const [logoStatus, setLogoStatus] = useState<{ text: string; error: boolean } | null>(null);

  const editorFor = (target: StyleTarget) =>
    styleEditing ? (
      <StyleEditor
        // A fresh editor per selection, so a scope chosen for one element
        // never carries over to the next.
        key={target.kind === "element" ? target.node.id : target.edge.id}
        target={target}
        payload={payload}
        locations={styleLocations ?? []}
        onEdit={styleEditing.onEdit}
        onPreview={styleEditing.onPreview}
        elementScope={styleEditing.elementScope ?? true}
        onPickIcon={setPicking}
      />
    ) : undefined;

  // Elements only: boundaries and the title/legend chrome are layout,
  // not things with details of their own.
  const selectedNodes = nodes.filter((n) => n.selected && n.type === "element");
  const selectedEdges = edges.filter((e) => e.selected);
  const count = selectedNodes.length + selectedEdges.length;

  const byId = useMemo(
    () => new Map((payload?.nodes ?? []).map((n) => [n.id, n])),
    [payload],
  );
  const edgeById = useMemo(
    () => new Map((payload?.edges ?? []).map((e) => [e.id, e])),
    [payload],
  );
  const label = (id: string) => byId.get(id)?.data.label ?? id;

  // A new selection ends the picking, with the canvas put back.
  const selectedId = count === 1 ? (selectedNodes[0] ?? selectedEdges[0]).id : null;
  useEffect(() => {
    if (picking && picking.ownerId !== selectedId) {
      picking.onPreview(null);
      setPicking(null);
    }
  }, [picking, selectedId]);

  // The icon browser widens the card over the canvas, and the box it
  // previews on can end up under it: pan the box into the part left
  // uncovered, and back on close unless the canvas was moved in between
  // (PP-249). Only the viewport moves; nothing is saved.
  const flow = useReactFlow();
  const card = useRef<HTMLElement>(null);
  const browsingFor = picking !== null && picking.ownerId === selectedId ? picking.ownerId : null;
  useEffect(() => {
    if (browsingFor === null) return;
    let restore: (() => void) | null = null;
    // A frame on, the card has its browsing width.
    const frame = requestAnimationFrame(() => {
      const aside = card.current;
      const canvas = aside?.closest(".react-flow");
      const node = flow.getNode(browsingFor);
      if (!aside || !canvas || !node?.width || !node.height) return;
      const before = flow.getViewport();
      const area = canvas.getBoundingClientRect();
      const cover = aside.getBoundingClientRect();
      const at = node.positionAbsolute ?? node.position;
      const left = at.x * before.zoom + before.x;
      const top = at.y * before.zoom + before.y;
      const pan = panToReveal(
        { left, top, right: left + node.width * before.zoom, bottom: top + node.height * before.zoom },
        { left: 0, top: 0, right: cover.left - area.left, bottom: area.height },
      );
      if (!pan) return;
      const after: Viewport = { x: before.x + pan.dx, y: before.y + pan.dy, zoom: before.zoom };
      const duration = motion();
      flow.setViewport(after, { duration });
      restore = () => {
        const now = flow.getViewport();
        const untouched = Math.abs(now.x - after.x) < 1 && Math.abs(now.y - after.y) < 1 && now.zoom === after.zoom;
        if (untouched) flow.setViewport(before, { duration: motion() });
      };
    });
    return () => {
      cancelAnimationFrame(frame);
      restore?.();
    };
  }, [browsingFor, flow]);

  // Read by the request effect: only a new request opens the picker, not
  // a later change of selection.
  const selectedRef = useRef(selectedId);
  selectedRef.current = selectedId;

  const onLogoPreview = workspace?.onPreview;
  const onLogoClosed = workspace?.onPickClosed;
  useEffect(() => {
    if (pickingLogo && pickingLogo.ownerId !== selectedId) {
      onLogoPreview?.(null);
      setPickingLogo(null);
      onLogoClosed?.(false);
    }
  }, [pickingLogo, selectedId, onLogoPreview, onLogoClosed]);

  // A click on the title's logo asks for the picker over the selection.
  const pickRequest = workspace?.pickRequest ?? 0;
  useEffect(() => {
    if (pickRequest > 0) setPickingLogo({ ownerId: selectedRef.current });
  }, [pickRequest]);

  const onEdit = styleEditing?.onEdit;
  const setLogo = (value: string | null, done: string) => {
    if (!onEdit) return Promise.resolve(false);
    setLogoStatus({ text: "Saving…", error: false });
    return onEdit({ kind: "element", property: "icon", value, tag: WORKSPACE_ICON_TAG })
      .then((outcome) => {
        setLogoStatus({ text: `${done}. ${outcome}`, error: false });
        return true;
      })
      .catch((err: unknown) => {
        onLogoPreview?.(null);
        setLogoStatus({ text: err instanceof Error ? err.message : "Could not save", error: true });
        return false;
      });
  };

  const onKeyDown = (event: KeyboardEvent) => {
    if (event.key === "Escape") onClose();
  };

  let body;
  if (count === 1 && selectedNodes.length === 1) {
    const node = byId.get(selectedNodes[0].id);
    const id = selectedNodes[0].id;
    body = node ? (
      <ElementDetails
        name={node.data.label}
        kind={KIND_LABELS[node.data.kind] ?? node.data.kind}
        technology={node.data.technology}
        description={node.data.description}
        tags={node.data.tags}
        badges={{ texts: node.data.marks?.badges ?? [], colours: node.data.notation?.badgesColor }}
        properties={node.data.properties}
        relationships={(payload?.edges ?? [])
          .filter((e) => e.source === id || e.target === id)
          .map((e) => {
            const outgoing = e.source === id;
            const peer = outgoing ? e.target : e.source;
            return {
              key: e.id,
              outgoing,
              peer: label(peer),
              onPeer: () => onSelectNode(peer),
              description: e.relationship?.description ?? e.label,
              properties: e.relationship?.properties,
            };
          })}
        onShowDefinition={onShowDefinition ? () => onShowDefinition(id) : undefined}
        onClose={onClose}
        lead={
          <DetailSection
            reference={node.data.properties?.[DETAIL_PROPERTY]}
            onOpen={onOpenDetail}
          />
        }
      >
        <StyleSection
          kind="element"
          tags={node.data.matchedStyles ?? []}
          locations={styleLocations}
          onShow={onShowStyle}
          editor={editorFor({ kind: "element", node })}
        />
        {impact ? <ImpactSection id={id} {...impact} /> : null}
      </ElementDetails>
    ) : null;
  } else if (count === 1) {
    const edge = edgeById.get(selectedEdges[0].id);
    const rel = edge?.relationship;
    // A line merged by collapsing a group lists what it stands for: the
    // same entries as the legend's key (PP-229).
    const note =
      edge?.note !== undefined
        ? payload?.notes?.find((candidate) => candidate.marker === edge.note)
        : undefined;
    body = edge ? (
      <ElementDetails
        name={`${label(edge.source)} → ${label(edge.target)}`}
        kind="Relationship"
        technology={rel?.technology}
        description={rel ? rel.description : edge.label}
        badges={{ texts: edge.marks?.badges ?? [], colours: edge.notation?.badgesColor }}
        properties={rel?.properties}
        onClose={onClose}
      >
        <StyleSection
          kind="relationship"
          tags={edge.matchedStyles ?? []}
          locations={styleLocations}
          onShow={onShowStyle}
          editor={editorFor({ kind: "relationship", edge })}
        />
        {rel ? null : note ? (
          <ul className="details__merged" aria-label="Relationships this line stands for">
            {note.relationships.map((relationship, index) => (
              <li key={index}>{noteLine(relationship)}</li>
            ))}
          </ul>
        ) : (
          <p className="details__note">
            Drawn for relationships between elements inside these two, so it
            has no details of its own.
          </p>
        )}
      </ElementDetails>
    ) : null;
  }

  const logoOpen = pickingLogo !== null && pickingLogo.ownerId === selectedId;
  const covered = (picking !== null && picking.ownerId === selectedId) || logoOpen;

  return (
    <aside
      ref={card}
      className="diagram-details"
      aria-label="Details"
      onKeyDown={onKeyDown}
      // Its own scrolling and clicks must not reach the canvas.
      onWheel={(event) => event.stopPropagation()}
    >
      {picking && picking.ownerId === selectedId ? (
        <IconPicker request={picking} onClose={() => setPicking(null)} />
      ) : null}
      {workspace && logoOpen ? (
        <LogoPicker
          request={{
            ownerId: pickingLogo.ownerId,
            title: workspace.title,
            current: payload?.workspaceIcon,
            onPreview: workspace.onPreview,
            onUse: (path) => {
              void setLogo(path, "Logo set").then((ok) => workspace.onPickClosed?.(ok));
            },
          }}
          onClose={() => setPickingLogo(null)}
          onCancel={() => workspace.onPickClosed?.(false)}
        />
      ) : null}
      {/* Hidden, not unmounted, while picking: the editor keeps its scope
          and shows how the edit went once the picker closes. */}
      <div style={{ display: covered ? "none" : "contents" }}>
        {logoStatus?.error && body ? (
          <p className="style-editor__status style-editor__status--error" role="status">
            {logoStatus.text}
          </p>
        ) : null}
        {body ?? (
          <>
            <button className="details__close" title="Close" onClick={onClose}>
              ×
            </button>
            <p className="details__note">
              {count > 1
                ? `${count} selected. Select one element or relationship to see its details.`
                : "Select an element or a relationship to see its details, or see the workspace's below."}
            </p>
            {workspace ? (
              <WorkspaceSection
                logo={payload?.workspaceIcon}
                status={logoStatus}
                onPick={onEdit ? () => setPickingLogo({ ownerId: selectedId }) : undefined}
                onSet={onEdit ? setLogo : undefined}
                onShowRule={onShowStyle ? () => onShowStyle("element", WORKSPACE_ICON_TAG) : undefined}
              />
            ) : null}
          </>
        )}
      </div>
    </aside>
  );
}

/** The style upstream takes the workspace logo from (PP-237). */
const WORKSPACE_ICON_TAG = "Workspace:Icon";

function baseName(path: string): string {
  return path.slice(path.lastIndexOf("/") + 1);
}

/**
 * The workspace's own row (PP-238), where the card says what a selection
 * would show: its logo, the way to change it, and an undoable ×.
 *
 * Here rather than in the top bar, which has no room to spare, and only
 * with nothing selected, so it never pushes an element's details down.
 */
function WorkspaceSection({
  logo,
  status,
  onPick,
  onSet,
  onShowRule,
}: {
  logo?: WorkspaceLogo;
  status: { text: string; error: boolean } | null;
  /** Absent in Viewer, which cannot write the rule. */
  onPick?: () => void;
  onSet?: (value: string | null, done: string) => Promise<boolean>;
  onShowRule?: () => void;
}) {
  const [library, setLibrary] = useState<LogoLibrary | null>(null);
  // What × removed, for Undo; cleared by any other edit.
  const [removed, setRemoved] = useState<string | null>(null);
  const drawn = logo?.src;
  useEffect(() => {
    let live = true;
    // Re-read after each edit: the reload brings a new logo.
    listLogos()
      .then((result) => live && setLibrary(result))
      .catch(() => live && setLibrary(null));
    return () => {
      live = false;
    };
  }, [drawn]);

  const current = library?.current ?? null;
  const name = current ? (current.startsWith("data:") ? "embedded image" : baseName(current)) : null;
  const remove = () => {
    if (!onSet || current === null) return;
    void onSet(null, "Logo removed").then((ok) => ok && setRemoved(current));
  };
  const undo = () => {
    if (!onSet || removed === null) return;
    void onSet(removed, "Logo put back").then((ok) => ok && setRemoved(null));
  };

  let label;
  if (logo) {
    label = (
      <>
        <span className="details__logo-thumb">
          <img src={logo.src} alt="" />
        </span>
        <span className="details__logo-name">
          {name ?? "Logo"}
          {library?.fromTheme ? <span className="details__logo-tag"> · theme</span> : null}
        </span>
      </>
    );
  } else {
    label = <span className="details__logo-name details__logo-name--none">No logo</span>;
  }

  return (
    <section aria-label="Workspace">
      <h4 className="details__heading">Workspace</h4>
      <div className="details__logo" role="group" aria-label="Logo">
        {onPick ? (
          <button
            className="details__logo-pick"
            title={logo ? "Change the workspace logo" : "Choose a workspace logo"}
            onClick={onPick}
          >
            {label}
            <span className="details__logo-action">{logo ? "Change…" : "Choose…"}</span>
          </button>
        ) : (
          <span className="details__logo-pick details__logo-pick--static">{label}</span>
        )}
        {onSet && current !== null ? (
          <button className="details__logo-remove" title="Remove the logo" aria-label="Remove the logo" onClick={remove}>
            ×
          </button>
        ) : null}
      </div>
      {library?.branding && onSet ? (
        <p className="details__logo-offer">
          The <code>branding</code> logo is no longer drawn.{" "}
          <button
            className="details__inline"
            onClick={() => void onSet(library.branding as string, "Logo set from branding")}
          >
            Use it
          </button>
        </p>
      ) : null}
      {status ? (
        <p
          className={"style-editor__status" + (status.error ? " style-editor__status--error" : "")}
          role="status"
        >
          {status.text}
          {removed !== null && current === null && !status.error ? (
            <>
              {" "}
              <button className="details__inline" onClick={undo}>
                Undo
              </button>
            </>
          ) : null}
          {!status.error && onShowRule && current !== null ? (
            <>
              {" "}
              <button className="details__inline" onClick={onShowRule}>
                rule ↗
              </button>
            </>
          ) : null}
        </p>
      ) : null}
    </section>
  );
}

function dependentsText(count: number): string {
  if (count === 0) return "Nothing depends on it";
  return `${count} ${count === 1 ? "depends" : "depend"} on it`;
}

/**
 * The style rules that paint the selection (PP-230), in resolution order:
 * where they overlap, the last wins. A rule written in this workspace's
 * files opens the editor at it; one with no file came from a theme, and
 * says so rather than offering a jump that would land nowhere.
 */
function StyleSection({
  kind,
  tags,
  locations,
  onShow,
  editor,
}: {
  kind: StyleLocation["kind"];
  tags: string[];
  locations?: StyleLocation[];
  onShow?: (kind: StyleLocation["kind"], tag: string) => void;
  /** The colour pickers (PP-231), behind a toggle: most selections are
      for arranging, and the card is short of room beside the editor. */
  editor?: ReactNode;
}) {
  const [editing, setEditing] = useState(storedEditing);
  if (tags.length === 0 && !editor) return null;
  const toggle = () => {
    setEditing(!editing);
    try {
      sessionStorage.setItem(STYLE_EDIT_KEY, editing ? "" : "1");
    } catch {
      // Storage refused (private window): the toggle still works.
    }
  };
  const written = new Set(
    (locations ?? []).filter((rule) => rule.kind === kind).map((rule) => rule.tag),
  );
  return (
    <>
      <h4 className="details__heading details__heading--split">
        Styled by
        {editor ? (
          <button className="details__toggle" aria-expanded={editing} onClick={toggle}>
            {editing ? "Done" : "Edit style"}
          </button>
        ) : null}
      </h4>
      {tags.length === 0 ? <p className="details__note">No styles: the built-in look.</p> : null}
      <div className="details__tags" aria-label="Styles that paint this">
        {tags.map((tag) =>
          written.has(tag) && onShow ? (
            <button
              key={tag}
              className="details__tag details__tag--link"
              title={`Open the “${tag}” style in the source`}
              onClick={() => onShow(kind, tag)}
            >
              {tag} ↗
            </button>
          ) : (
            <span
              key={tag}
              className="details__tag"
              title={
                written.has(tag)
                  ? undefined
                  : "From a theme: not written in this workspace's files"
              }
            >
              {tag}
              {written.has(tag) ? "" : " · theme"}
            </span>
          ),
        )}
      </div>
      {editor && editing ? editor : null}
    </>
  );
}

/** Whether the pickers were left open, this browser session. */
const STYLE_EDIT_KEY = "c4studio.styleEdit";

function storedEditing(): boolean {
  try {
    return sessionStorage.getItem(STYLE_EDIT_KEY) === "1";
  } catch {
    return false;
  }
}

/**
 * The card's way into the impact overlay, and its answer in numbers.
 *
 * The overlay shows what the view on screen draws; the counts are the
 * whole model's, so an element whose dependents live on other views
 * still says how many there are — and which views draw it.
 */
function ImpactSection({
  id,
  shown,
  failed,
  onShow,
  onClear,
}: { id: string } & NonNullable<DiagramDetailsProps["impact"]>) {
  const active = shown?.element.id === id;
  return (
    <>
      <h4 className="details__heading">Impact</h4>
      {active ? (
        <p className="details__impact" aria-label="Impact summary">
          {dependentsText(shown.dependents.length)} · it depends on{" "}
          {shown.dependencies.length} · drawn in {shown.views.length}{" "}
          {shown.views.length === 1 ? "view" : "views"}
        </p>
      ) : null}
      {failed ? <p className="details__note">Could not work out the impact.</p> : null}
      <button
        className="details__definition"
        aria-pressed={active}
        onClick={() => (active ? onClear() : onShow(id))}
      >
        {active ? "Hide impact" : "Show impact"}
      </button>
    </>
  );
}

/** Where the projection keeps a CALM node's `detailed-architecture`. */
const DETAIL_PROPERTY = "calm.detailed-architecture";

/**
 * A CALM node's detailed architecture (PP-293). A file beside the
 * architecture opens in its place; a URL is a plain link, never fetched
 * by the Studio, which reads only files under the folder it serves.
 */
function DetailSection({
  reference,
  onOpen,
}: {
  reference: string | undefined;
  onOpen?: (reference: string) => void;
}) {
  if (!reference) return null;
  const isUrl = /^[a-z][a-z0-9+.-]*:/i.test(reference);
  const safeUrl = /^https?:\/\//i.test(reference);
  return (
    <>
      <h4 className="details__heading">Detailed architecture</h4>
      {isUrl ? (
        safeUrl ? (
          <a
            className="details__definition"
            href={reference}
            target="_blank"
            rel="noopener noreferrer"
          >
            {reference}
          </a>
        ) : (
          <p className="details__note">{reference}</p>
        )
      ) : onOpen ? (
        <button
          className="details__definition"
          title={`Open ${reference} in place of this architecture`}
          onClick={() => onOpen(reference)}
        >
          Open {reference.split("/").pop()}
        </button>
      ) : (
        <p className="details__note">{reference}</p>
      )}
    </>
  );
}

/** A pan's duration: none for someone who asked for less motion. */
function motion(): number {
  return window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ? 0 : 200;
}
