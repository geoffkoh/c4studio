/**
 * What `model.js` holds (`src/c4studio/publish/sitedata.py`), and the
 * lookups the drawer, the lens and search need over it.
 *
 * Paths in the model are relative to the site's top folder; `SiteIndex`
 * turns them into links from the page the viewer is running on.
 */

export interface ElementData {
  name: string;
  kind: string;
  kindLabel: string;
  description?: string;
  technology?: string;
  tags?: string[];
  properties?: Record<string, string>;
  parent?: string;
  instanceOf?: string;
  environment?: string;
  page?: string;
  zoom?: string[];
  drawnIn?: string[];
  /** The badges it has, such as `ASM-008`. */
  badges?: string[];
  related?: { section: string; title: string; page: string }[];
}

export interface RelationshipData {
  id?: string;
  source: string;
  target: string;
  description?: string;
  technology?: string;
  tags?: string[];
  properties?: Record<string, string>;
  badges?: string[];
  derived?: boolean;
}

export interface ViewData {
  title: string;
  type: string;
  description?: string;
  page: string;
  nodes?: string[];
}

export interface PageData {
  path: string;
  title: string;
  subtitle?: string;
  section?: string;
  kind?: string;
}

export interface CapabilityData {
  key: string;
  name: string;
  id?: string;
  description?: string;
  level: number;
  parent?: string;
  page: string;
  elements?: string[];
  footprint?: string[];
}

export interface CapabilityMapData {
  title: string;
  page: string;
  capabilities: CapabilityData[];
}

export interface RecordData {
  id?: string;
  title: string;
  type?: string;
  status?: string;
  description?: string;
  properties?: Record<string, string>;
  /** The elements it names, and those that have its badge. */
  elements?: string[];
  /** The relationships that have its badge. */
  lines?: { source: string; target: string }[];
  page: string;
}

export interface RecordsData {
  title: string;
  page: string;
  items: RecordData[];
}

export interface DataConcept {
  section?: string;
  name: string;
  description?: string;
  classification?: string;
  owners?: string[];
  page?: string;
}

export interface DataFlow {
  section?: string;
  source: string;
  target: string;
  data?: string[];
  description?: string;
  technology?: string;
}

export interface SiteData {
  version: number;
  template?: string;
  workspace: { name: string; description?: string };
  sections: { title: string; kind: string }[];
  elements: Record<string, ElementData>;
  relationships: RelationshipData[];
  views: Record<string, ViewData>;
  pages: PageData[];
  capabilityMaps?: CapabilityMapData[];
  records?: RecordsData[];
  dataConcepts?: DataConcept[];
  dataFlows?: DataFlow[];
}

/** How many capability colours a theme defines (`--c4-cap-1` …). */
export const CAPABILITY_COLOURS = 8;

/** A capability with the map it belongs to. */
export interface Capability extends CapabilityData {
  map: CapabilityMapData;
}

/** A claim, as the lens and the drawer read it: the capability, and the
    element inside the box that made it when that is not the box itself. */
export interface Claim {
  capability: Capability;
  via?: string;
}

export class SiteIndex {
  readonly data: SiteData;
  /** The site's top folder. */
  readonly root: URL;
  /** This page's path from the top folder, such as `views/context.html`. */
  readonly path: string;
  readonly page: PageData | undefined;

  private readonly children = new Map<string, string[]>();
  private readonly capabilities = new Map<string, Capability>();
  private readonly claimsBy = new Map<string, Capability[]>();
  private readonly roots: Capability[] = [];
  private readonly recordStatus = new Map<string, string>();
  private readonly recordsById = new Map<string, RecordData>();

  constructor(data: SiteData, root: URL, here: URL) {
    this.data = data;
    this.root = root;
    const page = new URL(here.href);
    page.hash = "";
    page.search = "";
    this.path = page.href.startsWith(root.href)
      ? decodeURI(page.href.slice(root.href.length)) || "index.html"
      : "";
    this.page = data.pages.find((p) => p.path === this.path);

    for (const [id, element] of Object.entries(data.elements)) {
      if (!element.parent) continue;
      const siblings = this.children.get(element.parent) ?? [];
      siblings.push(id);
      this.children.set(element.parent, siblings);
    }
    for (const map of data.capabilityMaps ?? []) {
      for (const entry of map.capabilities) {
        const capability: Capability = { ...entry, map };
        this.capabilities.set(entry.key, capability);
        if (entry.level === 1 && map === data.capabilityMaps?.[0]) this.roots.push(capability);
        for (const element of entry.elements ?? []) {
          const claimed = this.claimsBy.get(element) ?? [];
          claimed.push(capability);
          this.claimsBy.set(element, claimed);
        }
      }
    }
    for (const records of data.records ?? []) {
      for (const item of records.items) {
        const id = item.id?.toLowerCase();
        if (id && !this.recordsById.has(id)) this.recordsById.set(id, item);
        if (item.status) this.recordStatus.set(item.page, item.status);
      }
    }
  }

  // --- links -----------------------------------------------------------------

  /** A link to a page of the site, or `undefined` for anything that is
      not a plain relative path (the model only ever holds those). */
  url(path: string | undefined): string | undefined {
    if (!path || /^[a-z][a-z0-9+.-]*:/i.test(path) || path.startsWith("/")) return undefined;
    return new URL(path, this.root).href;
  }

  // --- elements --------------------------------------------------------------

  /** The element a box stands for: an instance's element, or itself. */
  target(id: string): string {
    return this.data.elements[id]?.instanceOf ?? id;
  }

  element(id: string): ElementData | undefined {
    return this.data.elements[id];
  }

  name(id: string): string {
    return this.data.elements[id]?.name ?? id;
  }

  /** Everything inside `id`, depth first. */
  descendants(id: string): string[] {
    const found: string[] = [];
    const walk = (parent: string) => {
      for (const child of this.children.get(parent) ?? []) {
        found.push(child);
        walk(child);
      }
    };
    walk(id);
    return found;
  }

  /** What an element uses and is used by, as the model declares it;
      relationships the model implies from others are left out. */
  outgoing(id: string): RelationshipData[] {
    return this.data.relationships.filter((r) => r.source === id && !r.derived);
  }

  incoming(id: string): RelationshipData[] {
    return this.data.relationships.filter((r) => r.target === id && !r.derived);
  }

  /** The relationship a line stands for, when one does. */
  relationship(id: string, source: string, target: string): RelationshipData | undefined {
    const rels = this.data.relationships;
    return (
      rels.find((r) => r.id === id) ??
      rels.find((r) => r.source === source && r.target === target && !r.derived) ??
      rels.find((r) => r.source === source && r.target === target)
    );
  }

  // --- capabilities ----------------------------------------------------------

  hasCapabilities(): boolean {
    return this.roots.length > 0;
  }

  capability(key: string): Capability | undefined {
    return this.capabilities.get(key);
  }

  /** The level-1 capabilities of the first map, in its order: what the
      lens colours by. */
  rootCapabilities(): Capability[] {
    return this.roots;
  }

  /** `key`'s level-1 ancestor, or itself. */
  rootOf(key: string): Capability | undefined {
    let node = this.capabilities.get(key);
    while (node?.parent) node = this.capabilities.get(node.parent);
    return node;
  }

  /** Names from the top of the map down to `key`. */
  pathOf(key: string): string[] {
    const names: string[] = [];
    let node = this.capabilities.get(key);
    while (node) {
      names.unshift(node.name);
      node = node.parent ? this.capabilities.get(node.parent) : undefined;
    }
    return names;
  }

  /** Whether `key` is `ancestor` or under it. */
  within(key: string, ancestor: string): boolean {
    let node = this.capabilities.get(key);
    while (node) {
      if (node.key === ancestor) return true;
      node = node.parent ? this.capabilities.get(node.parent) : undefined;
    }
    return false;
  }

  /** The colour slot, 1 to `CAPABILITY_COLOURS`, of a level-1 capability. */
  colour(rootKey: string): number {
    const at = this.roots.findIndex((r) => r.key === rootKey);
    return (Math.max(at, 0) % CAPABILITY_COLOURS) + 1;
  }

  /** What an element claims itself, in every map. */
  claims(id: string): Capability[] {
    return this.claimsBy.get(this.target(id)) ?? [];
  }

  /** What a box realises: its element's claims and those of everything
      inside it, each once, the box's own first. */
  realises(id: string): Claim[] {
    const element = this.target(id);
    const found: Claim[] = [];
    const seen = new Set<string>();
    for (const capability of this.claims(element)) {
      seen.add(capability.key);
      found.push({ capability });
    }
    for (const inner of this.descendants(element)) {
      for (const capability of this.claims(inner)) {
        if (seen.has(capability.key)) continue;
        seen.add(capability.key);
        found.push({ capability, via: inner });
      }
    }
    return found;
  }

  // --- records and data ------------------------------------------------------

  /** The record a badge stands for, by its text, letter case aside. */
  record(badge: string): RecordData | undefined {
    return this.recordsById.get(badge.toLowerCase());
  }

  /** A record's status, by its page. */
  status(page: string): string | undefined {
    return this.recordStatus.get(page);
  }

  /** The kind of the section that wrote `page`. */
  kindOf(page: string): string | undefined {
    return this.data.pages.find((p) => p.path === page)?.kind;
  }

  owns(id: string): DataConcept[] {
    const element = this.target(id);
    return (this.data.dataConcepts ?? []).filter((c) => c.owners?.includes(element));
  }

  concept(name: string): DataConcept | undefined {
    return (this.data.dataConcepts ?? []).find((c) => c.name === name);
  }

  flows(id: string, direction: "out" | "in"): DataFlow[] {
    const element = this.target(id);
    return (this.data.dataFlows ?? []).filter((f) =>
      direction === "out" ? f.source === element : f.target === element,
    );
  }

  flowsBetween(source: string, target: string): DataFlow[] {
    const inside = (outer: string) => new Set([outer, ...this.descendants(outer)]);
    const from = inside(this.target(source));
    const to = inside(this.target(target));
    return (this.data.dataFlows ?? []).filter((f) => from.has(f.source) && to.has(f.target));
  }
}
