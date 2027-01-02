/** The model both languages are read into: c4studio's `models/`, drawing parts only. */
export type Props = Record<string, string>;
export interface Perspective { name: string; description: string; value: string; url?: string }
export type Kind = "person" | "system" | "container" | "component" | "custom" | "deployment" | "infrastructure";

export interface Element {
  type: Kind; id: string; name: string; description: string; technology?: string;
  tags: string[]; properties: Props; perspectives: Perspective[]; group: string; external: boolean;
}
export interface Container extends Element { components: Element[] }
export interface System extends Element { containers: Container[] }
export interface Instance {
  type: "instance"; id: string; of: string; tags: string[]; properties: Props; perspectives: Perspective[];
}
export interface DeploymentNode extends Element {
  environment: string; infrastructure: Element[]; systems: Instance[]; containers: Instance[]; children: DeploymentNode[];
}
export interface Relationship {
  id: string; source: string; target: string; description: string; technology: string;
  tags: string[]; properties: Props; perspectives: Perspective[]; linked: boolean;
}
export interface Style {
  tag: string; background?: string; color?: string; stroke?: string; strokeWidth?: number; shape?: string;
  border?: string; icon?: string; iconSource?: string; iconPosition?: string; opacity?: number; fontSize?: number; width?: number; height?: number;
  metadata?: boolean; description?: boolean; dark?: boolean; properties: Props;
  thickness?: number; dashed?: boolean; style?: string; routing?: string;
}
export interface Styles { elements: Style[]; relationships: Style[] }
export type ViewType =
  | "systemLandscape" | "systemContext" | "container" | "component" | "dynamic" | "deployment"
  | "custom" | "image" | "filtered";
export interface Step { id: string; order: string; description: string }
export interface View {
  type: ViewType; key: string; scope: string; title: string; description: string; environment: string;
  includeAll: boolean; included: string[]; excluded: string[]; excludedRelationships: string[];
  excludedPairs: string[]; properties: Props; steps: Step[];
  layout?: { direction: string; rank: number; node: number };
  base: string; filterExclude: boolean; filterTags: string[];
}
export interface Workspace {
  name: string; description: string; properties: Props; viewProperties: Props; enterprise?: string;
  people: Element[]; systems: System[]; custom: Element[]; deployment: DeploymentNode[];
  relationships: Relationship[]; views: View[]; styles: Styles; theme: Styles; warnings: string[];
}
/** Files a workspace names, by the path it names them with: a page has no folder to read. `null` is one that cannot be had. */
export type Files = Record<string, string | null>;

/** Valid, but not something this reader does. Never drawn wrongly instead. */
export class Unsupported extends Error {}
/** A file the source names that has not been given. */
export class MissingFile extends Unsupported {
  constructor(readonly path: string, readonly what: "theme" | "included file" | "C4 mapping") { super(`the ${what} '${path}' was not given to the page`); }
}
/** A mistake in the source. */
export class SourceError extends Error {
  constructor(message: string, readonly line?: number) {
    super(line === undefined ? message : `line ${line}: ${message}`);
  }
}

export const newWorkspace = (name: string, description: string): Workspace => ({
  name, description, properties: {}, viewProperties: {}, people: [], systems: [], custom: [], deployment: [],
  relationships: [], views: [], styles: { elements: [], relationships: [] },
  theme: { elements: [], relationships: [] }, warnings: [],
});
export const newView = (type: ViewType, key: string, given: Partial<View> = {}): View => ({
  type, key, scope: "", title: "", description: "", environment: "", includeAll: false, included: [], excluded: [],
  excludedRelationships: [], excludedPairs: [], properties: {}, steps: [], base: "", filterExclude: false,
  filterTags: [], ...given,
});

export const VIEW_ORDER: ViewType[] = [
  "systemLandscape", "systemContext", "container", "component", "dynamic", "deployment", "custom", "image", "filtered",
];
export const pair = (a: string, b: string): string => JSON.stringify([a, b]);
export const sorted = (items: Iterable<string>): string[] => [...items].sort();

export function parentIds(ws: Workspace): Map<string, string> {
  const parents = new Map<string, string>();
  for (const s of ws.systems) for (const c of s.containers) {
    parents.set(c.id, s.id);
    for (const comp of c.components) parents.set(comp.id, c.id);
  }
  return parents;
}
export function lineage(id: string, parents: Map<string, string>): string[] {
  const chain = [id];
  for (let up = parents.get(id); up !== undefined && !chain.includes(up); up = parents.get(up)) chain.push(up);
  return chain;
}
export function deploymentNodes(ws: Workspace): DeploymentNode[] {
  const all: DeploymentNode[] = [];
  const visit = (n: DeploymentNode) => { all.push(n); n.children.forEach(visit); };
  ws.deployment.forEach(visit);
  return all;
}
/** Every element but instances, as `Workspace.find_element` sees them; the first of an id wins. */
export function elementIndex(ws: Workspace): Map<string, { element: Element; parent: string }> {
  const index = new Map<string, { element: Element; parent: string }>();
  const add = (element: Element, parent = "") => { if (!index.has(element.id)) index.set(element.id, { element, parent }); };
  ws.people.forEach((p) => add(p));
  ws.custom.forEach((c) => add(c));
  for (const s of ws.systems) {
    add(s);
    for (const c of s.containers) { add(c, s.id); c.components.forEach((x) => add(x, c.id)); }
  }
  const visit = (n: DeploymentNode, parent: string) => {
    add(n, parent);
    n.infrastructure.forEach((i) => add(i, n.id));
    n.children.forEach((c) => visit(c, n.id));
  };
  ws.deployment.forEach((n) => visit(n, ""));
  return index;
}

/** `!impliedRelationships true`, which CALM always has. */
export function applyImplied(ws: Workspace): void {
  const parents = parentIds(ws);
  const existing = new Set(ws.relationships.map((r) => pair(r.source, r.target)));
  const taken = new Set(ws.relationships.map((r) => r.id).filter(Boolean));
  let next = 1;
  const implied: Relationship[] = [];
  for (const rel of ws.relationships) {
    const from = lineage(rel.source, parents), to = lineage(rel.target, parents);
    for (const src of from) for (const dst of to) {
      if (src === rel.source && dst === rel.target) continue;
      if (src === dst || to.includes(src) || from.includes(dst) || existing.has(pair(src, dst))) continue;
      if (!rel.id) {
        while (taken.has(String(next))) next++;
        rel.id = String(next++);
        taken.add(rel.id);
      }
      implied.push({ ...rel, id: "", source: src, target: dst, tags: [...rel.tags], properties: {}, perspectives: [], linked: true });
      existing.add(pair(src, dst));
    }
  }
  ws.relationships.push(...implied);
}

/** Model relationships copied onto each pair of instances in an environment. */
export function replicated(ws: Workspace, environment: string, only?: Set<string>): { source: string; target: string; rel: Relationship }[] {
  const byElement = new Map<string, string[]>(), refs = new Set<string>();
  const visit = (n: DeploymentNode) => {
    if (environment && n.environment && n.environment !== environment) return;
    for (const i of [...n.systems, ...n.containers]) {
      if (only && !only.has(i.id)) continue;
      refs.add(i.id);
      byElement.set(i.of, [...(byElement.get(i.of) ?? []), i.id]);
    }
    n.children.forEach(visit);
  };
  ws.deployment.forEach(visit);
  const parents = parentIds(ws);
  const lift = (id: string) => lineage(id, parents).find((a) => byElement.has(a));
  const found: { source: string; target: string; rel: Relationship }[] = [];
  for (const rel of ws.relationships) {
    if (refs.has(rel.source) || refs.has(rel.target)) continue;
    const src = lift(rel.source), dst = lift(rel.target);
    if (src === undefined || dst === undefined || src === dst) continue;
    for (const a of byElement.get(src)!) for (const b of byElement.get(dst)!) found.push({ source: a, target: b, rel });
  }
  return found;
}
