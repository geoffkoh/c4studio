/**
 * The drawer: everything the site knows about the box or line clicked,
 * which a diagram has no room for. One per page, beside the content.
 *
 * Built from the model alone, so it says the same about an element on
 * every page that draws it.
 */

import { ICONS, button, h } from "./dom";
import type { Capability, RecordData, RelationshipData, SiteIndex } from "./model";

/** What the drawer can show besides an element: a line. */
export interface LineSubject {
  id: string;
  source: string;
  target: string;
  /** The text on the line, for a line no relationship stands for. */
  label: string;
}

export interface DrawerHost {
  /** Show an element, selecting the box that draws it, or the one it is
      inside, when the current diagram has one. Returns whether it did. */
  reveal(id: string): boolean;
  /** Clear the selection when the drawer closes. */
  closed(): void;
}

export class Drawer {
  readonly element: HTMLElement;
  private readonly body: HTMLElement;
  private readonly heading: HTMLElement;
  private host: DrawerHost | undefined;
  private opener: Element | null = null;

  constructor(private readonly site: SiteIndex) {
    this.heading = h("div", { class: "c4v-drawer-heading" });
    this.body = h("div", { class: "c4v-drawer-body" });
    this.element = h(
      "aside",
      { class: "c4v-drawer", "aria-label": "Details", "aria-hidden": "true", tabindex: "-1" },
      h(
        "div",
        { class: "c4v-drawer-head" },
        this.heading,
        button("Close details", ICONS.close, () => this.close(), "c4v-button c4v-close"),
      ),
      this.body,
    );
    // Escape closes it from anywhere, unless something nearer (search, a
    // panel, the diagram) has already handled the key.
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && !event.defaultPrevented && this.isOpen()) {
        event.preventDefault();
        this.close();
      }
    });
    document.body.appendChild(this.element);
  }

  isOpen(): boolean {
    return this.element.classList.contains("c4v-open");
  }

  close(): void {
    if (!this.isOpen()) return;
    this.element.classList.remove("c4v-open");
    this.element.setAttribute("aria-hidden", "true");
    document.documentElement.classList.remove("c4v-drawer-open");
    const host = this.host;
    this.host = undefined;
    host?.closed();
    if (this.opener instanceof HTMLElement || this.opener instanceof SVGElement) {
      this.opener.focus({ preventScroll: true });
    }
  }

  private open(host: DrawerHost, heading: Node[], body: Node[]): void {
    // Moving within the drawer keeps the element that first opened it.
    const within = this.element.contains(document.activeElement);
    if (!within) this.opener = document.activeElement;
    this.host = host;
    this.heading.replaceChildren(...heading);
    this.body.replaceChildren(...body);
    if (within) this.element.focus({ preventScroll: true });
    this.body.scrollTop = 0;
    this.element.classList.add("c4v-open");
    this.element.setAttribute("aria-hidden", "false");
    document.documentElement.classList.add("c4v-drawer-open");
  }

  // --- an element ------------------------------------------------------------

  showElement(id: string, host: DrawerHost): void {
    const site = this.site;
    const targetId = site.target(id);
    const element = site.element(targetId);
    if (!element) {
      this.open(host, [h("h2", {}, id)], [h("p", { class: "c4v-muted" }, "Not in the model.")]);
      return;
    }
    const instance = targetId !== id ? site.element(id) : undefined;
    const heading = [
      h("div", { class: "c4v-kind" }, element.kindLabel, instance?.environment ? ` · ${instance.environment}` : ""),
      h("h2", {}, element.name),
      element.technology ? h("div", { class: "c4v-tech" }, element.technology) : null,
    ].filter((n): n is NonNullable<typeof n> => n !== null);

    const body: Node[] = [];
    if (element.description) body.push(h("p", { class: "c4v-description" }, element.description));

    const actions: Node[] = [];
    const page = site.url(element.page);
    if (page && site.path !== element.page) actions.push(this.action("Open element page", page));
    for (const path of element.zoom ?? []) {
      if (path === site.path) continue;
      const view = Object.values(site.data.views).find((v) => v.page === path);
      const url = site.url(path);
      if (url) actions.push(this.action(`Zoom in: ${view?.title ?? path}`, url));
    }
    if (actions.length) body.push(h("div", { class: "c4v-actions" }, actions));

    body.push(...this.capabilities(id));
    body.push(...this.relationships(targetId));
    body.push(...this.data(targetId));
    body.push(...this.related(element.related ?? []));
    // One with a record is listed with the records above.
    body.push(...this.badges((element.badges ?? []).filter((b) => !site.record(b))));

    const properties = Object.entries(element.properties ?? {});
    if (properties.length) {
      body.push(
        this.section("Properties", this.table(properties)),
      );
    }
    if (element.tags?.length) {
      body.push(
        this.section("Tags", h("div", { class: "c4v-chips" }, element.tags.map((t) => h("span", { class: "c4v-chip" }, t)))),
      );
    }
    const drawn = element.drawnIn ?? [];
    if (drawn.length) {
      body.push(
        this.section(
          "Drawn in",
          h(
            "ul",
            { class: "c4v-list" },
            drawn.map((path) => {
              const view = Object.values(site.data.views).find((v) => v.page === path);
              const title = view?.title ?? path;
              return h("li", {}, path === site.path ? h("span", { class: "c4v-current" }, title, " (this page)") : this.link(title, path));
            }),
          ),
        ),
      );
    }
    this.open(host, heading, body);
  }

  private capabilities(id: string): Node[] {
    const site = this.site;
    const claims = site.realises(id);
    if (!claims.length) return [];
    const byMap = new Map<string, { title: string; items: Node[] }>();
    for (const { capability, via } of claims) {
      const group = byMap.get(capability.map.title) ?? { title: capability.map.title, items: [] };
      group.items.push(h("li", {}, this.capabilityPath(capability), via ? h("span", { class: "c4v-muted" }, ` through ${site.name(via)}`) : null));
      byMap.set(capability.map.title, group);
    }
    return [...byMap.values()].map((group) => this.section(group.title, h("ul", { class: "c4v-list c4v-capabilities" }, group.items)));
  }

  /** A capability as its path from the top of the map, the last step a
      link to its page, with its level-1 colour. */
  private capabilityPath(capability: Capability): Node {
    const site = this.site;
    const root = site.rootOf(capability.key);
    const names = site.pathOf(capability.key);
    const swatch = h("span", {
      class: "c4v-swatch",
      style: root && capability.map === site.data.capabilityMaps?.[0] ? `background: var(--c4-cap-${site.colour(root.key)})` : undefined,
      "aria-hidden": "true",
    });
    return h(
      "span",
      { class: "c4v-path" },
      swatch,
      names.slice(0, -1).map((name) => h("span", { class: "c4v-crumb" }, name)),
      this.link(names[names.length - 1] ?? capability.name, capability.page),
    );
  }

  private relationships(id: string): Node[] {
    const site = this.site;
    const out: Node[] = [];
    const line = (rel: RelationshipData, other: string) =>
      h(
        "li",
        {},
        this.elementRef(other),
        rel.description ? h("div", { class: "c4v-muted" }, rel.description, rel.technology ? ` · ${rel.technology}` : "") : null,
      );
    const uses = site.outgoing(id);
    const usedBy = site.incoming(id);
    if (uses.length) out.push(this.section("Uses", h("ul", { class: "c4v-list" }, uses.map((r) => line(r, r.target)))));
    if (usedBy.length) out.push(this.section("Used by", h("ul", { class: "c4v-list" }, usedBy.map((r) => line(r, r.source)))));
    return out;
  }

  private data(id: string): Node[] {
    const site = this.site;
    const items: Node[] = [];
    for (const concept of site.owns(id)) {
      items.push(
        h(
          "li",
          {},
          h("span", { class: "c4v-verb" }, "owns"),
          concept.page ? this.link(concept.name, concept.page) : concept.name,
          concept.classification ? h("span", { class: "c4v-chip" }, concept.classification) : null,
        ),
      );
    }
    for (const flow of site.flows(id, "out")) {
      items.push(h("li", {}, h("span", { class: "c4v-verb" }, "sends"), this.concepts(flow.data ?? []), " to ", this.elementRef(flow.target)));
    }
    for (const flow of site.flows(id, "in")) {
      items.push(h("li", {}, h("span", { class: "c4v-verb" }, "receives"), this.concepts(flow.data ?? []), " from ", this.elementRef(flow.source)));
    }
    return items.length ? [this.section("Data", h("ul", { class: "c4v-list" }, items))] : [];
  }

  private concepts(names: string[]): Node {
    const parts: (Node | string)[] = [];
    names.forEach((name, i) => {
      if (i) parts.push(", ");
      const concept = this.site.concept(name);
      parts.push(concept?.page ? this.link(name, concept.page) : name);
    });
    return h("span", {}, parts);
  }

  private related(related: { section: string; title: string; page: string }[]): Node[] {
    const site = this.site;
    const groups = new Map<string, Node[]>();
    for (const item of related) {
      const kind = site.kindOf(item.page);
      if (kind === "capability-map" || kind === "data-lineage") continue; // shown above
      const status = site.status(item.page);
      const items = groups.get(item.section) ?? [];
      items.push(h("li", {}, this.link(item.title, item.page), status ? h("span", { class: "c4v-status" }, status) : null));
      groups.set(item.section, items);
    }
    return [...groups].map(([title, items]) => this.section(title, h("ul", { class: "c4v-list" }, items)));
  }

  // --- badges ----------------------------------------------------------------

  /** What the badges clicked stand for: one record, or each in turn. */
  showRecords(badges: string[], host: DrawerHost): void {
    const records = badges.map((badge) => ({ badge, record: this.site.record(badge) }));
    const [only] = records;
    if (records.length === 1 && only) {
      const { badge, record } = only;
      this.open(host, this.recordHeading(badge, record), this.recordBody(record));
      return;
    }
    this.open(
      host,
      [h("div", { class: "c4v-kind" }, "Badges"), h("h2", {}, badges.join(", "))],
      records.map(({ badge, record }) =>
        h("section", { class: "c4v-record" }, this.recordHeading(badge, record), this.recordBody(record)),
      ),
    );
  }

  private recordHeading(badge: string, record: RecordData | undefined): Node[] {
    return [
      h("div", { class: "c4v-kind" }, [badge, record?.type?.replace(/[-_]+/g, " ")].filter(Boolean).join(" · ")),
      h("h2", {}, record?.title ?? badge),
      ...(record?.status ? [h("span", { class: "c4v-status" }, record.status)] : []),
    ];
  }

  private recordBody(record: RecordData | undefined): Node[] {
    if (!record) return [h("p", { class: "c4v-muted" }, "No record explains this badge.")];
    const body: Node[] = [];
    if (record.description) body.push(h("p", { class: "c4v-description" }, record.description));
    const page = this.site.url(record.page);
    if (page) body.push(h("div", { class: "c4v-actions" }, this.action("Open record", page)));
    const properties = Object.entries(record.properties ?? {});
    if (properties.length) body.push(this.section("Details", this.table(properties)));
    const used = [
      ...(record.elements ?? []).map((id) => h("li", {}, this.elementRef(id))),
      ...(record.lines ?? []).map((l) => h("li", {}, this.elementRef(l.source), " → ", this.elementRef(l.target))),
    ];
    if (used.length) body.push(this.section("Where it applies", h("ul", { class: "c4v-list" }, used)));
    return body;
  }

  /** Badges as a list: each with its record's title, when it has one. */
  private badges(badges: string[]): Node[] {
    if (!badges.length) return [];
    const items = badges.map((badge) => {
      const record = this.site.record(badge);
      return h(
        "li",
        {},
        h("span", { class: "c4v-verb" }, badge),
        record ? this.link(record.title, record.page) : null,
        record?.status ? h("span", { class: "c4v-status" }, record.status) : null,
      );
    });
    return [this.section("Badges", h("ul", { class: "c4v-list" }, items))];
  }

  // --- a line ----------------------------------------------------------------

  showLine(line: LineSubject, host: DrawerHost): void {
    const site = this.site;
    const rel = site.relationship(line.id, line.source, line.target);
    const heading = [
      h("div", { class: "c4v-kind" }, "Relationship"),
      h("h2", {}, site.name(site.target(line.source)), " → ", site.name(site.target(line.target))),
      rel?.technology ? h("div", { class: "c4v-tech" }, rel.technology) : null,
    ].filter((n): n is NonNullable<typeof n> => n !== null);
    const body: Node[] = [];
    const description = rel?.description || line.label;
    if (description) body.push(h("p", { class: "c4v-description" }, description));
    body.push(
      this.section(
        "Between",
        h(
          "ul",
          { class: "c4v-list" },
          h("li", {}, h("span", { class: "c4v-verb" }, "from"), this.elementRef(line.source)),
          h("li", {}, h("span", { class: "c4v-verb" }, "to"), this.elementRef(line.target)),
        ),
      ),
    );
    body.push(...this.badges(rel?.badges ?? []));
    const flows = site.flowsBetween(line.source, line.target);
    const carried = [...new Set(flows.flatMap((f) => f.data ?? []))];
    if (carried.length) body.push(this.section("Data carried", h("p", {}, this.concepts(carried))));
    const properties = Object.entries(rel?.properties ?? {});
    if (properties.length) {
      body.push(
        this.section("Properties", this.table(properties)),
      );
    }
    if (rel?.tags?.length) {
      body.push(this.section("Tags", h("div", { class: "c4v-chips" }, rel.tags.map((t) => h("span", { class: "c4v-chip" }, t)))));
    }
    this.open(host, heading, body);
  }

  // --- pieces ----------------------------------------------------------------

  private section(title: string, ...content: Node[]): HTMLElement {
    return h("section", { class: "c4v-section" }, h("h3", {}, title), content);
  }

  private table(rows: [string, string][]): Node {
    return h(
      "table",
      { class: "c4v-properties" },
      h("tbody", {}, rows.map(([key, value]) => h("tr", {}, h("th", { scope: "row" }, key), h("td", {}, this.value(value))))),
    );
  }

  private link(text: string, path: string): Node {
    const url = this.site.url(path);
    return url ? h("a", { href: url }, text) : document.createTextNode(text);
  }

  private action(text: string, url: string): Node {
    const link = h("a", { href: url, class: "c4v-action" }, text);
    link.prepend(h("span", { class: "c4v-action-icon", "aria-hidden": "true" }, "↗"));
    return link;
  }

  /** An element named in the drawer: a button that selects it when this
      diagram draws it, else a link to its page, else its name. */
  private elementRef(id: string): Node {
    const site = this.site;
    const target = site.target(id);
    const name = site.name(target);
    const ref = h("button", { type: "button", class: "c4v-ref" }, name);
    ref.addEventListener("click", () => {
      if (this.host?.reveal(id) || this.host?.reveal(target)) return;
      const url = site.url(site.element(target)?.page);
      if (url) window.location.href = url;
    });
    return ref;
  }

  /** A property value: a web link stays a link, anything else is text. */
  private value(value: string): Node {
    if (/^https?:\/\/[^\s"<>]+$/.test(value)) {
      return h("a", { href: value, rel: "noopener noreferrer", target: "_blank" }, value);
    }
    return document.createTextNode(value);
  }
}
