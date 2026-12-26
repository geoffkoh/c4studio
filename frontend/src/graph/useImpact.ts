import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { impactPerspectives } from "../impact";
import type { ImpactResult, Workspace } from "../types";

/**
 * What a change to one element involves, shown over the diagram (PP-193).
 *
 * `setPerspective` clears the model's perspective when an impact is shown;
 * `loadImpact` is absent where the server does not offer it.
 */
export function useImpact(
  workspace: Workspace | null,
  loadImpact: ((elementId: string) => Promise<ImpactResult>) | undefined,
  setPerspective: (name: string | null) => void,
) {
  // The impact overlay (PP-193): one element's change, painted as a
  // perspective of its own. Shown instead of a model perspective, never
  // beside one — two overlays fading by different rules would leave
  // "faded" meaning nothing in particular.
  const [impact, setImpact] = useState<ImpactResult | null>(null);
  const impactMap = useMemo(
    () => (impact ? impactPerspectives(impact) : null),
    [impact],
  );

  // A failure leaves whatever was shown; the card says it could not.
  const [impactFailed, setImpactFailed] = useState(false);
  const handleShowImpact = useCallback(
    (elementId: string) => {
      if (!loadImpact) return;
      setImpactFailed(false);
      loadImpact(elementId)
        .then((result) => {
          setPerspective(null);
          setImpact(result);
        })
        .catch(() => setImpactFailed(true));
    },
    [loadImpact],
  );
  const handleClearImpact = useCallback(() => setImpact(null), []);

  // The answer is the model's: a reload can change it, or remove the
  // element altogether, which ends the overlay rather than leaving it
  // describing something that is gone.
  const impactIdRef = useRef<string | null>(null);
  impactIdRef.current = impact?.element.id ?? null;
  useEffect(() => {
    const id = impactIdRef.current;
    if (!id || !loadImpact) return;
    let cancelled = false;
    loadImpact(id)
      .then((result) => {
        if (!cancelled) setImpact(result);
      })
      .catch(() => {
        if (!cancelled) setImpact(null);
      });
    return () => {
      cancelled = true;
    };
  }, [workspace, loadImpact]);

  return {
    impact,
    setImpact,
    impactMap,
    impactFailed,
    handleShowImpact,
    handleClearImpact,
  };
}
