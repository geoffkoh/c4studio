/**
 * Search the site: elements, capabilities and pages, from the model, with
 * no index to build and nothing to fetch. `/` or ⌘/Ctrl + K opens it.
 * An element this page draws is selected in place; anything else opens
 * its page.
 */

import type { DiagramViewer } from "./diagram";
import { ICONS, h, icon, isMac } from "./dom";
import type { SiteIndex } from "./model";

interface Entry {
  label: string;
  detail: string;
  text: string;
  kind: "Element" | "Capability" | "Page";
  path?: string;
  element?: string;
}

const LIMIT = 30;

export class Search {
  private readonly entries: Entry[];
  private backdrop: HTMLElement | undefined;
  private input: HTMLInputElement | undefined;
  private list: HTMLElement | undefined;
  private results: Entry[] = [];
  private active = 0;
  private opener: Element | null = null;

  constructor(
    private readonly site: SiteIndex,
    private readonly diagrams: DiagramViewer[],
  ) {
    this.entries = this.build();
    this.addTrigger();
    document.addEventListener("keydown", (event) => {
      const typing = (event.target as Element).closest?.("input, textarea, select, [contenteditable]");
      if ((event.key === "/" && !typing) || ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k")) {
        event.preventDefault();
        this.open();
      }
    });
  }

  private build(): Entry[] {
    const site = this.site;
    const entries: Entry[] = [];
    const drawnHere = (id: string) => this.diagrams.some((d) => d.has(id));
    for (const [id, element] of Object.entries(site.data.elements)) {
      if (element.instanceOf) continue;
      if (!element.page && !drawnHere(id) && !element.drawnIn?.length) continue;
      entries.push({
        label: element.name,
        detail: [element.kindLabel, element.technology].filter(Boolean).join(" · "),
        text: [element.description, ...(element.tags ?? [])].filter(Boolean).join(" ").toLowerCase(),
        kind: "Element",
        path: element.page ?? element.drawnIn?.[0],
        element: id,
      });
    }
    for (const map of site.data.capabilityMaps ?? []) {
      for (const capability of map.capabilities) {
        entries.push({
          label: capability.name,
          detail: site.pathOf(capability.key).slice(0, -1).join(" › ") || map.title,
          text: (capability.description ?? "").toLowerCase(),
          kind: "Capability",
          path: capability.page,
        });
      }
    }
    const elementPages = new Set(Object.values(site.data.elements).map((e) => e.page));
    const capabilityPages = new Set(entries.filter((e) => e.kind === "Capability").map((e) => e.path));
    for (const page of site.data.pages) {
      if (elementPages.has(page.path) || capabilityPages.has(page.path)) continue;
      entries.push({
        label: page.title,
        detail: [page.section, page.subtitle].filter(Boolean).join(" · "),
        text: "",
        kind: "Page",
        path: page.path,
      });
    }
    return entries;
  }

  /** A search button in the site's header or navigation, or floating. */
  private addTrigger(): void {
    const shortcut = isMac() ? "⌘K" : "Ctrl K";
    const trigger = h(
      "button",
      { type: "button", class: "c4v-search-trigger", "aria-label": "Search the site", title: `Search (/ or ${shortcut})` },
      icon([...ICONS.search]),
      h("span", { class: "c4v-search-label" }, "Search"),
      h("kbd", {}, "/"),
    );
    trigger.addEventListener("click", () => this.open());
    const header = document.querySelector(".c4v-app-search, .site-header .site-title, nav > h1");
    if (header) header.after(trigger);
    else {
      trigger.classList.add("c4v-floating");
      document.body.appendChild(trigger);
    }
  }

  open(): void {
    if (this.backdrop) return;
    this.opener = document.activeElement;
    this.input = h("input", {
      type: "search",
      class: "c4v-search-input",
      placeholder: "Search elements, capabilities and pages",
      "aria-label": "Search",
      role: "combobox",
      "aria-expanded": "true",
      "aria-controls": "c4v-search-results",
      "aria-autocomplete": "list",
      autocomplete: "off",
      spellcheck: "false",
    });
    this.list = h("ul", { class: "c4v-search-results", id: "c4v-search-results", role: "listbox" });
    const dialog = h(
      "div",
      { class: "c4v-search", role: "dialog", "aria-modal": "true", "aria-label": "Search the site" },
      h("div", { class: "c4v-search-field" }, icon([...ICONS.search]), this.input),
      this.list,
    );
    this.backdrop = h("div", { class: "c4v-search-backdrop" }, dialog);
    this.backdrop.addEventListener("mousedown", (event) => {
      if (event.target === this.backdrop) this.close();
    });
    this.input.addEventListener("input", () => this.update());
    this.input.addEventListener("keydown", (event) => this.onKey(event));
    document.body.appendChild(this.backdrop);
    this.input.focus();
    this.update();
  }

  close(): void {
    this.backdrop?.remove();
    this.backdrop = undefined;
    if (this.opener instanceof HTMLElement) this.opener.focus({ preventScroll: true });
  }

  private onKey(event: KeyboardEvent): void {
    if (event.key === "Escape") {
      event.preventDefault();
      this.close();
    } else if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      const step = event.key === "ArrowDown" ? 1 : -1;
      this.active = (this.active + step + this.results.length) % Math.max(this.results.length, 1);
      this.render();
    } else if (event.key === "Enter") {
      event.preventDefault();
      const entry = this.results[this.active];
      if (entry) this.choose(entry);
    }
  }

  private update(): void {
    const query = (this.input?.value ?? "").trim().toLowerCase();
    if (!query) {
      this.results = this.entries.filter((e) => e.kind === "Page").slice(0, LIMIT);
    } else {
      const words = query.split(/\s+/);
      const scored: [number, Entry][] = [];
      for (const entry of this.entries) {
        const label = entry.label.toLowerCase();
        let score = 0;
        for (const word of words) {
          if (label.startsWith(word)) score += 4;
          else if (label.includes(` ${word}`)) score += 3;
          else if (label.includes(word)) score += 2;
          else if (entry.detail.toLowerCase().includes(word) || entry.text.includes(word)) score += 1;
          else {
            score = 0;
            break;
          }
        }
        if (score) scored.push([score + (entry.element && this.drawnHere(entry.element) ? 0.5 : 0), entry]);
      }
      scored.sort((a, b) => b[0] - a[0] || a[1].label.localeCompare(b[1].label));
      this.results = scored.slice(0, LIMIT).map(([, e]) => e);
    }
    this.active = 0;
    this.render();
  }

  private drawnHere(id: string): boolean {
    return this.diagrams.some((d) => d.has(id));
  }

  private render(): void {
    const list = this.list;
    if (!list || !this.input) return;
    list.replaceChildren(
      ...this.results.map((entry, i) => {
        const here = entry.element && this.drawnHere(entry.element);
        const item = h(
          "li",
          {
            role: "option",
            id: `c4v-result-${i}`,
            class: "c4v-result",
            "aria-selected": String(i === this.active),
          },
          h("span", { class: "c4v-result-kind" }, here ? "In this diagram" : entry.kind),
          h("span", { class: "c4v-result-label" }, entry.label),
          entry.detail ? h("span", { class: "c4v-result-detail" }, entry.detail) : null,
        );
        item.addEventListener("mousedown", (event) => {
          event.preventDefault();
          this.choose(entry);
        });
        return item;
      }),
    );
    if (!this.results.length) list.appendChild(h("li", { class: "c4v-result c4v-empty" }, "Nothing matches."));
    this.input.setAttribute("aria-activedescendant", this.results.length ? `c4v-result-${this.active}` : "");
    list.querySelector('[aria-selected="true"]')?.scrollIntoView({ block: "nearest" });
  }

  private choose(entry: Entry): void {
    if (entry.element) {
      const diagram = this.diagrams.find((d) => d.has(entry.element!));
      if (diagram) {
        this.close();
        diagram.reveal(entry.element);
        diagram.stage.scrollIntoView({ block: "nearest", behavior: "smooth" });
        return;
      }
    }
    const url = this.site.url(entry.path);
    if (!url) return;
    this.close();
    const target = new URL(url);
    if (entry.element && !this.site.element(entry.element)?.page) target.hash = `select=${encodeURIComponent(entry.element)}`;
    window.location.href = target.href;
  }
}
