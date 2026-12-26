import { useEffect, useMemo, useState } from "react";
import type { Edge } from "reactflow";

import type { ViewInfo } from "../types";

/** Stepping through a dynamic view, by hand or playing. */
export function useStepPlayer(view: ViewInfo | null, edges: Edge[]) {
  // Dynamic-view animation: null shows every step; otherwise steps beyond
  // the current one are dimmed and the current one is highlighted.
  const [animStep, setAnimStep] = useState<number | null>(null);
  const [playing, setPlaying] = useState(false);

  useEffect(() => {
    setAnimStep(null);
    setPlaying(false);
  }, [view?.key]);

  const isDynamic = view?.type === "dynamic";
  const maxStep = useMemo(
    () =>
      edges.reduce((max, edge) => {
        const order = (edge.data as { order?: number } | undefined)?.order;
        return order !== undefined && order > max ? order : max;
      }, 0),
    [edges],
  );

  useEffect(() => {
    if (!playing) return;
    const timer = window.setInterval(() => {
      setAnimStep((step) => {
        const next = (step ?? 0) + 1;
        if (next >= maxStep) setPlaying(false);
        return Math.min(next, maxStep);
      });
    }, 1400);
    return () => window.clearInterval(timer);
  }, [playing, maxStep]);

  return { animStep, setAnimStep, playing, setPlaying, isDynamic, maxStep };
}
