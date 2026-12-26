import { Panel } from "reactflow";

import type { useStepPlayer } from "../graph/useStepPlayer";

/** The controls that step through a dynamic view; nothing on any other. */
export function StepPlayer({ player }: { player: ReturnType<typeof useStepPlayer> }) {
  const { animStep, setAnimStep, playing, setPlaying, isDynamic, maxStep } = player;
  if (!isDynamic || maxStep <= 0) return null;
  return (
    <Panel position="bottom-center" className="anim-controls">
      <button
        className="anim-controls__button"
        onClick={() => {
          setPlaying(false);
          setAnimStep(null);
        }}
        disabled={animStep === null}
      >
        All
      </button>
      <button
        className="anim-controls__button"
        onClick={() => {
          setPlaying(false);
          setAnimStep((step) => Math.max(1, (step ?? 1) - 1));
        }}
        disabled={animStep === null || animStep <= 1}
      >
        ◀
      </button>
      <span className="anim-controls__step">
        {animStep === null ? "All steps" : `Step ${animStep}/${maxStep}`}
      </span>
      <button
        className="anim-controls__button"
        onClick={() => {
          setPlaying(false);
          setAnimStep((step) => Math.min(maxStep, (step ?? 0) + 1));
        }}
        disabled={animStep !== null && animStep >= maxStep}
      >
        ▶
      </button>
      <button
        className="anim-controls__button"
        onClick={() => {
          if (playing) {
            setPlaying(false);
          } else {
            setAnimStep((step) =>
              step === null || step >= maxStep ? 1 : step,
            );
            setPlaying(true);
          }
        }}
      >
        {playing ? "Pause" : "Play"}
      </button>
    </Panel>
  );
}
