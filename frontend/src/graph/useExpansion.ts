import { useCallback, useMemo, useState } from "react";

import type { GraphPaneProps } from "../components/GraphPane";
import type { ViewInfo } from "../types";
import { GROUP_NODE_PREFIX } from "./flow";

/** Which elements are expanded in place, and which groups are collapsed. */
export function useExpansion(
  view: ViewInfo | null,
  saveExpansion: GraphPaneProps["saveExpansion"],
) {
  // Expanded element ids and collapsed group ids, scoped to the view they
  // were toggled in. Before the first graph of a view arrives the state is
  // unknown (`null` from the memos below), which makes loadGraph omit the
  // parameters so the server applies what the layout sidecar has saved;
  // the response echo then seeds this state.
  const [expansion, setExpansion] = useState<{
    key: string;
    ids: string[];
    collapsed: string[];
  }>({ key: "", ids: [], collapsed: [] });
  const expandedIds = useMemo(
    () => (view && expansion.key === view.key ? expansion.ids : null),
    [view, expansion],
  );
  const collapsedIds = useMemo(
    () => (view && expansion.key === view.key ? expansion.collapsed : null),
    [view, expansion],
  );

  const handleToggleExpand = useCallback(
    (id: string, expand: boolean) => {
      if (!view) return;
      const sameView = expansion.key === view.key;
      const ids = sameView ? expansion.ids : [];
      const collapsed = sameView ? expansion.collapsed : [];
      // Group stand-ins share the toggle: "expand" un-collapses the group,
      // "collapse" adds it to the collapsed set.
      const isGroup = id.startsWith(GROUP_NODE_PREFIX);
      const nextIds = isGroup
        ? ids
        : expand
          ? [...ids, id]
          : ids.filter((x) => x !== id);
      const nextCollapsed = isGroup
        ? expand
          ? collapsed.filter((x) => x !== id)
          : [...collapsed, id]
        : collapsed;
      setExpansion({ key: view.key, ids: nextIds, collapsed: nextCollapsed });
      // Fire-and-forget: the refetch sends the lists explicitly, so the UI
      // never waits on persistence (and survives it failing).
      void Promise.resolve(
        saveExpansion(view.key, nextIds, nextCollapsed),
      ).catch(() => undefined);
    },
    [view, expansion, saveExpansion],
  );

  return { setExpansion, expandedIds, collapsedIds, handleToggleExpand };
}
