/**
 * Playback for a dynamic view (plan decision 10): step through the
 * numbered interactions one at a time, each step's text as a caption.
 * Steps already taken stay drawn, the current one is lit and moving, later
 * ones are faint.
 */

import { ICONS, button, h, icon } from "./dom";

export interface Step {
  order: string;
  lines: SVGGElement[];
  labels: SVGGElement[];
  ends: string[];
}

const INTERVAL = 1800;

/** Dynamic views number steps `1`, `2`, `2.1`…; sort them as people read
    them. */
const byOrder = (a: string, b: string): number => a.localeCompare(b, undefined, { numeric: true });

export class Player {
  readonly element: HTMLElement;
  private readonly steps: Step[];
  private index = -1;
  private timer = 0;
  private readonly playButton: HTMLButtonElement;
  private readonly counter: HTMLElement;
  private readonly caption: HTMLElement;

  constructor(
    edges: { order?: string; line: SVGGElement; label?: SVGGElement; source: string; target: string }[],
    private readonly nodes: Map<string, SVGGElement>,
    private readonly stage: HTMLElement,
  ) {
    const byStep = new Map<string, Step>();
    for (const edge of edges) {
      if (!edge.order) continue;
      const step = byStep.get(edge.order) ?? { order: edge.order, lines: [], labels: [], ends: [] };
      step.lines.push(edge.line);
      if (edge.label) step.labels.push(edge.label);
      step.ends.push(edge.source, edge.target);
      byStep.set(edge.order, step);
    }
    this.steps = [...byStep.values()].sort((a, b) => byOrder(a.order, b.order));

    this.playButton = button("Play the steps", ICONS.play, () => this.toggle(), "c4v-button c4v-play");
    this.counter = h("span", { class: "c4v-step", "aria-live": "polite" });
    this.caption = h("span", { class: "c4v-caption" });
    this.element = h(
      "div",
      { class: "c4v-player", role: "group", "aria-label": "Steps" },
      button("Show every step", ICONS.first, () => this.go(-1)),
      button("Previous step", ICONS.previous, () => this.go(Math.max(0, this.index - 1))),
      this.playButton,
      button("Next step", ICONS.next, () => this.go(Math.min(this.steps.length - 1, this.index + 1))),
      this.counter,
      this.caption,
    );
    this.render();
  }

  /** Whether the view has numbered steps to play. */
  applies(): boolean {
    return this.steps.length > 0;
  }

  toggle(): void {
    if (this.timer) {
      this.stop();
      return;
    }
    if (this.index >= this.steps.length - 1) this.index = -1;
    this.go(this.index + 1);
    this.timer = window.setInterval(() => {
      if (this.index >= this.steps.length - 1) {
        this.stop();
        return;
      }
      this.go(this.index + 1, true);
    }, INTERVAL);
    this.render();
  }

  stop(): void {
    window.clearInterval(this.timer);
    this.timer = 0;
    this.render();
  }

  /** Show step `index`; -1 shows every step at once, as drawn. */
  go(index: number, playing = false): void {
    if (!playing) this.stop();
    this.index = index;
    this.render();
  }

  private render(): void {
    const index = this.index;
    const active = index >= 0;
    this.stage.classList.toggle("c4v-stepping", active);
    const touched = new Set<string>();
    this.steps.forEach((step, i) => {
      const state = !active ? "" : i < index ? "c4v-past" : i === index ? "c4v-now" : "c4v-future";
      for (const el of [...step.lines, ...step.labels]) {
        el.classList.remove("c4v-past", "c4v-now", "c4v-future");
        if (state) el.classList.add(state);
      }
      if (i <= index) step.ends.forEach((id) => touched.add(id));
    });
    for (const [id, node] of this.nodes) {
      node.classList.toggle("c4v-future", active && node.classList.contains("c4-node") && !touched.has(id));
    }
    const playing = this.timer !== 0;
    this.playButton.replaceChildren(icon([...(playing ? ICONS.pause : ICONS.play)]));
    this.playButton.setAttribute("aria-label", playing ? "Pause" : "Play the steps");
    this.playButton.title = playing ? "Pause" : "Play the steps";
    this.playButton.setAttribute("aria-pressed", String(playing));
    if (!active) {
      this.counter.textContent = `${this.steps.length} steps`;
      this.caption.textContent = "";
      return;
    }
    const step = this.steps[index];
    this.counter.textContent = `Step ${index + 1} of ${this.steps.length}`;
    this.caption.textContent = step.labels.map(labelText).filter(Boolean).join(" · ");
  }
}

/** A line label's text: its wrapped lines joined back with spaces. */
export function labelText(label: SVGGElement): string {
  return [...label.querySelectorAll("text")]
    .map((t) => t.textContent?.trim() ?? "")
    .filter(Boolean)
    .join(" ");
}
