import { useEffect, useState } from "react";
import type { Edge, Node } from "reactflow";

import type { GPerspective } from "../types";

// Upstream's `structurizr.perspective.interval` default: 60s.
const PERSPECTIVE_REFRESH_MS = 60_000;

/** The values a perspective's URLs give, read again while it is shown. */
export function useLiveValues(
  activePerspective: string | null,
  loadPerspectiveValues: ((name: string) => Promise<Record<string, string>>) | undefined,
  nodes: Node[],
  edges: Edge[],
) {
  // Live values for the shown perspective, keyed by the URL they came
  // from. Empty unless the server was started with
  // `--dynamic-perspectives` and something on screen declares one.
  const [liveValues, setLiveValues] = useState<Record<string, string>>({});

  // Poll while a perspective with URLs is shown. One request covers the
  // whole workspace, and the interval is upstream's default.
  useEffect(() => {
    if (activePerspective === null || !loadPerspectiveValues) return;
    const hasUrl =
      nodes.some((node) =>
        node.data.perspectives?.some(
          (p: GPerspective) => p.name === activePerspective && p.url,
        ),
      ) ||
      edges.some((edge) =>
        (edge.data as { perspectives?: GPerspective[] } | undefined)
          ?.perspectives?.some((p) => p.name === activePerspective && p.url),
      );
    if (!hasUrl) return;

    let cancelled = false;
    const read = () => {
      loadPerspectiveValues(activePerspective)
        .then((values) => {
          if (!cancelled) setLiveValues(values);
        })
        // A refresh that fails leaves the previous values on screen; the
        // next tick tries again. The server already turns an unreachable
        // host into a value, so this is the route itself being gone.
        .catch(() => undefined);
    };
    read();
    const timer = window.setInterval(read, PERSPECTIVE_REFRESH_MS);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, [activePerspective, loadPerspectiveValues, nodes, edges]);

  // Values belong to the perspective they were read for.
  useEffect(() => {
    setLiveValues({});
  }, [activePerspective]);

  return liveValues;
}
