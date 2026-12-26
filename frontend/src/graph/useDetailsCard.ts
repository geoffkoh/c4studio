import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { Node } from "reactflow";

import type { WorkspaceLogo } from "@c4studio/diagram-core";
import type { GraphPaneProps } from "../components/GraphPane";
import type { StylePreview } from "../components/StyleEditor";
import type { GraphData, ViewInfo } from "../types";
import { TITLE_NODE_ID } from "./flow";
import {
  DETAILS_HINT_STORAGE_KEY,
  DETAILS_STORAGE_KEY,
  storedDetailsOpen,
} from "./settings";
import type { SetEdges, SetNodes } from "./types";

type Details = GraphPaneProps["details"];

/** The details card: whether it is open, and what it previews on the canvas. */
export function useDetailsCard({
  view,
  details,
  payload,
  nodes,
  setNodes,
  setEdges,
}: {
  view: ViewInfo | null;
  details: Details;
  payload: GraphData | null;
  nodes: Node[];
  setNodes: SetNodes;
  setEdges: SetEdges;
}) {
  const [detailsOpen, setDetailsOpen] = useState<boolean>(storedDetailsOpen);
  const [detailsHint, setDetailsHint] = useState(false);

  const handleDetailsToggle = useCallback(() => {
    setDetailsOpen((open) => {
      const next = !open;
      window.localStorage.setItem(DETAILS_STORAGE_KEY, next ? "open" : "closed");
      return next;
    });
    setDetailsHint(false);
  }, []);

  /** Select one node on the canvas, as clicking it would. */
  const selectOnly = useCallback(
    (id: string) => {
      setNodes((current) => current.map((n) => ({ ...n, selected: n.id === id })));
      setEdges((current) => current.map((e) => ({ ...e, selected: false })));
    },
    [setNodes, setEdges],
  );

  /** A node's properties badge (PP-207): select it, and show the card. */
  const handleShowDetails = useCallback(
    (id: string) => {
      selectOnly(id);
      setDetailsOpen(true);
      window.localStorage.setItem(DETAILS_STORAGE_KEY, "open");
      setDetailsHint(false);
    },
    [selectOnly],
  );
  // Only where there is a card to show.
  const showDetails = details ? handleShowDetails : undefined;

  /** A colour being picked in the card, painted before it is written
      (PP-231). The reload that follows the edit replaces it with what the
      DSL now says; an edit left unsaved in the editor keeps it until then.
      A box's preview is held apart from the nodes, one per property, and
      laid over them as they are drawn: written into the nodes, the next
      frame of an expand tween or any rebuild of them wiped it. A line's
      preview is held the same way (PP-253): written into the edges, a
      reload that landed while the picker was open replaced it. */
  const [boxPreviews, setBoxPreviews] = useState<ReadonlyMap<string, StylePreview>>(new Map());
  const [linePreviews, setLinePreviews] = useState<ReadonlyMap<string, StylePreview>>(
    new Map(),
  );
  useEffect(() => {
    setBoxPreviews(new Map());
    setLinePreviews(new Map());
  }, [payload]);
  const handleStylePreview = useCallback((preview: StylePreview) => {
    // `null` ends a preview: each box or line gets back what the payload drew.
    const update = (was: ReadonlyMap<string, StylePreview>) => {
      const next = new Map(was);
      if (preview.value === null) next.delete(preview.property);
      else next.set(preview.property, preview);
      return next;
    };
    if (preview.kind === "element") setBoxPreviews(update);
    else setLinePreviews(update);
  }, []);
  /** A logo being picked (PP-238), painted on the title before it is
      written; `null` puts back what the payload drew. Held apart from the
      nodes and laid over the title as they are drawn, so a rebuild of the
      nodes while picking cannot wipe it (PP-252). */
  const [logoPreview, setLogoPreview] = useState<WorkspaceLogo | null>(null);
  const handleLogoPreview = useCallback((logo: WorkspaceLogo | null) => setLogoPreview(logo), []);
  // A logo written arrives as a new payload logo, which ends the preview;
  // a reload that leaves the logo as it was does not.
  const payloadLogo = payload?.workspaceIcon;
  useEffect(() => setLogoPreview(null), [payloadLogo, view?.key]);
  // A click on the title's logo opens the picker in the card; a card that
  // was closed opens for it and closes again after (PP-238).
  const [logoPickRequest, setLogoPickRequest] = useState(0);
  const logoOpenedCard = useRef(false);
  const handleTitleLogo = useCallback(() => {
    if (!detailsOpen) {
      logoOpenedCard.current = true;
      setDetailsOpen(true);
    }
    setDetailsHint(false);
    setLogoPickRequest((n) => n + 1);
  }, [detailsOpen]);
  const handleLogoPickClosed = useCallback(() => {
    if (logoOpenedCard.current) setDetailsOpen(false);
    logoOpenedCard.current = false;
  }, []);

  const onEditStyle = details?.onEditStyle;
  const elementScope = details?.elementStyleEditable ?? true;
  const styleEditing = useMemo(
    () =>
      onEditStyle
        ? { onEdit: onEditStyle, onPreview: handleStylePreview, elementScope }
        : undefined,
    [onEditStyle, handleStylePreview, elementScope],
  );

  const titleText = nodes.find((n) => n.id === TITLE_NODE_ID)?.data.title ?? "";
  const workspaceDetails = useMemo(
    () => ({
      title: titleText,
      onPreview: handleLogoPreview,
      pickRequest: logoPickRequest,
      onPickClosed: handleLogoPickClosed,
    }),
    [titleText, handleLogoPreview, logoPickRequest, handleLogoPickClosed],
  );

  return {
    detailsOpen,
    detailsHint,
    setDetailsHint,
    handleDetailsToggle,
    selectOnly,
    showDetails,
    boxPreviews,
    linePreviews,
    logoPreview,
    handleTitleLogo,
    styleEditing,
    workspaceDetails,
  };
}

/** Saying once how the card is opened, to someone who has not found it. */
export function useDetailsHint(
  details: Details,
  detailsOpen: boolean,
  selectedCount: number,
  detailsHint: boolean,
  setDetailsHint: (shown: boolean) => void,
) {
  // The card opens on request, not on click, so it has to be findable:
  // the first time one element is selected with it closed, say how —
  // once, ever (PP-205).
  useEffect(() => {
    if (!details || detailsOpen || selectedCount !== 1) return;
    if (window.localStorage.getItem(DETAILS_HINT_STORAGE_KEY) === "shown") return;
    window.localStorage.setItem(DETAILS_HINT_STORAGE_KEY, "shown");
    setDetailsHint(true);
  }, [details, detailsOpen, selectedCount]);

  useEffect(() => {
    if (!detailsHint) return;
    const timer = window.setTimeout(() => setDetailsHint(false), 6000);
    return () => window.clearTimeout(timer);
  }, [detailsHint]);
}
