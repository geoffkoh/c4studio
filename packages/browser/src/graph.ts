/** A view as boxes and lines: `graph/view_graph.py` and `graph/react_flow.py`. */
import {
  deploymentNodes, elementIndex, lineage, pair, parentIds, replicated, sorted, Unsupported,
  type DeploymentNode, type Element, type Perspective, type Props, type Relationship, type Style, type View, type Workspace,
} from "./model";
import {
  applyStyle, badgeLook, badgeStyles, ELEMENT_MARKS, ELEMENT_STYLE, HEX, LABEL_ID, overSign, PROTECTED, readSettings,
  RELATIONSHIP_MARKS, RELATIONSHIP_STYLE, tagsShown, VIEW_SETTINGS,
} from "./notation";

import { cueRows, highlight } from "./key";

type Data = Record<string, any>;
interface Node { id: string; data: Data; parentId?: string }
interface Edge { id: string; source: string; target: string; data: Data; previousIds?: string[] }
interface Graph { nodes: Node[]; edges: Edge[]; legend: Data[]; notes: Data[] }

const COLOURS: Record<string, string> = {
  person: "#0d47a1", "person-external": "#546e7a", system: "#1976d2", "system-external": "#90a4ae", container: "#43a047",
  component: "#fb8c00", custom: "#7b1fa2", boundary: "#90a4ae", group: "#78909c", infrastructure: "#607d8b",
  "container-instance": "#43a047", "system-instance": "#1976d2",
};
const IMPLICIT: Record<string, string> = {
  person: "Person", "person-external": "Person", system: "Software System", "system-external": "Software System",
  container: "Container", component: "Component", infrastructure: "Infrastructure Node",
  "container-instance": "Container Instance", "system-instance": "Software System Instance",
};
const INSTANCE_BASE: Record<string, string> = { "container-instance": "Container", "system-instance": "Software System" };
const KIND_NAMES: Record<string, string> = {
  ...IMPLICIT, custom: "Custom Element", "person-external": "Person (external)", "system-external": "Software System (external)",
};
const LEGEND = "c4studio.legend";
const BOUNDARY = { kind: "element", label: "Boundary", colour: COLOURS.boundary, shape: "Boundary", border: "Dashed" };
const GROUP_END = "group:";

const has = (o: object) => Object.keys(o).length > 0;
const unique = <T>(items: T[]) => [...new Set(items)];
/** One text for equal values, whatever order their keys were set in. */
const canon = (v: any): string => JSON.stringify(v, (_, x) =>
  x && typeof x === "object" && !Array.isArray(x) ? Object.fromEntries(Object.entries(x).sort(([a], [b]) => (a < b ? -1 : 1))) : x) ?? "";

const isExternal = (e: Element) => e.external || e.tags.some((t) => t.toLowerCase().includes("external"));
const kindOf = (e: Element): string => {
  if (e.type === "person") return isExternal(e) ? "person-external" : "person";
  if (e.type === "system") return isExternal(e) ? "system-external" : "system";
  return e.type;
};
const makeNode = (e: Element, kind: string, parentId?: string): Node => ({
  id: e.id,
  data: { label: e.name, kind, technology: e.technology ?? "", description: e.description, tags: [...e.tags] },
  ...(parentId === undefined ? {} : { parentId }),
});

class Counter {
  private counts = new Map<string, number>();
  id(src: string, dst: string): string {
    const n = this.counts.get(pair(src, dst)) ?? 0;
    this.counts.set(pair(src, dst), n + 1);
    return `${src}__${dst}__${n}`;
  }
}

/** Everything about one workspace that each of its views needs. */
class Builder {
  readonly parents: Map<string, string>;
  readonly elements: ReturnType<typeof elementIndex>;
  readonly elementStyles: Style[];
  readonly lineStyles: Style[];
  constructor(readonly ws: Workspace) {
    this.parents = parentIds(ws);
    this.elements = elementIndex(ws);
    this.elementStyles = [...ws.theme.elements, ...ws.styles.elements];
    this.lineStyles = [...ws.theme.relationships, ...ws.styles.relationships];
  }

  // --- which elements a view shows -------------------------------------

  private peers(scope: string, allowed: Set<string>, atScope: boolean): Set<string> {
    const found = new Set<string>();
    for (const r of this.ws.relationships)
      for (const [inner, outer] of [[r.source, r.target], [r.target, r.source]]) {
        if (!lineage(inner, this.parents).includes(scope) || (!atScope && inner === scope)) continue;
        const line = lineage(outer, this.parents);
        if (line.includes(scope)) continue;
        const lifted = line.find((a) => allowed.has(a));
        if (lifted !== undefined) found.add(lifted);
      }
    return found;
  }

  private defaults(view: View): Set<string> {
    const { ws } = this, { scope } = view;
    const people = ws.people.map((p) => p.id);
    const others = [...people, ...ws.systems.map((s) => s.id).filter((id) => id !== scope)];
    if (view.type === "systemLandscape") return new Set([...people, ...ws.systems.map((s) => s.id)]);
    if (view.type === "systemContext")
      return scope ? this.peers(scope, new Set(others), true).add(scope) : new Set(others);
    if (view.type === "container") {
      const own = ws.systems.filter((s) => s.id === scope).flatMap((s) => s.containers.map((c) => c.id));
      return new Set([...own, ...(scope ? this.peers(scope, new Set(others), false) : others)]);
    }
    if (view.type === "component") {
      const own: string[] = [], allowed = [...people], system = this.parents.get(scope) ?? "";
      for (const s of ws.systems) {
        if (s.id !== system) allowed.push(s.id);
        for (const c of s.containers) c.id === scope ? own.push(...c.components.map((x) => x.id)) : allowed.push(c.id);
      }
      return new Set([...own, ...(scope ? this.peers(scope, new Set(allowed), false) : allowed)]);
    }
    return new Set(ws.custom.map((c) => c.id));
  }

  // --- a static view ---------------------------------------------------

  private staticGraph(view: View): Graph {
    const { ws, parents } = this;
    const visible = new Set(view.included);
    if (view.includeAll || !visible.size) for (const id of this.defaults(view)) visible.add(id);
    for (const id of view.excluded) visible.delete(id);
    if (view.type === "custom") for (const id of [...visible]) if (this.elements.get(id)?.element.type !== "custom") visible.delete(id);

    let nodes: Node[] = [];
    let enterprise: string | undefined;
    if (view.type === "systemLandscape" && ws.enterprise !== undefined) {
      enterprise = "__enterprise__";
      nodes.push({ id: enterprise, data: { label: ws.enterprise, kind: "boundary", technology: "", description: "", tags: [], boundaryLabel: "Enterprise" } });
    }
    const candidates: Element[] = view.type === "container" ? ws.systems : view.type === "component" ? ws.systems.flatMap((s) => s.containers) : [];
    const scope = candidates.find((e) => e.id === view.scope);
    if (scope) {
      visible.delete(scope.id);
      const box = makeNode(scope, "boundary");
      box.data.boundaryLabel = view.type === "component" ? "Container" : "Software System";
      nodes.push(box);
    }
    const inside = (id: string) => (scope && parents.get(id) === scope.id ? scope.id : undefined);
    const within = (kind: string) => (kind.endsWith("-external") ? undefined : enterprise);
    const draw = (e: Element, parent: string | undefined, children: number) => {
      if (!visible.has(e.id)) return;
      const box = makeNode(e, kindOf(e), parent);
      if (children) box.data.expandable = true;
      nodes.push(box);
    };
    for (const p of ws.people) draw(p, within(kindOf(p)), 0);
    for (const s of ws.systems) {
      draw(s, within(kindOf(s)), s.containers.length);
      for (const c of s.containers) {
        draw(c, inside(c.id), c.components.length);
        for (const x of c.components) draw(x, inside(x.id), 0);
      }
    }
    for (const c of ws.custom) draw(c, undefined, 0);
    nodes = this.inGroups(nodes);
    this.styleNodes(nodes);
    return withLegend(nodes, this.staticEdges(visible, new Set(view.excludedRelationships), nodes));
  }

  private inGroups(nodes: Node[]): Node[] {
    const result: Node[] = [], made = new Set<string>();
    for (const node of nodes) {
      const path = node.data.kind === "boundary" ? "" : (this.elements.get(node.id)?.element.group ?? "");
      if (!path) { result.push(node); continue; }
      let parent = node.parentId, prefix = "";
      for (const segment of path.split("/")) {
        prefix = prefix ? `${prefix}/${segment}` : segment;
        const id = `__group__${parent ?? ""}__${segment}`;
        if (!made.has(id)) {
          made.add(id);
          result.push({
            id, ...(parent === undefined ? {} : { parentId: parent }),
            data: { label: segment, kind: "boundary", technology: "", description: "", tags: [], boundaryLabel: "Group", groupPath: prefix },
          });
        }
        parent = id;
      }
      node.parentId = parent;
      result.push(node);
    }
    return result;
  }

  private staticEdges(visible: Set<string>, excluded: Set<string>, nodes: Node[]): Edge[] {
    const groups = new Map<string, string>(), above = new Map<string, string>();
    for (const n of nodes) {
      if (n.parentId) above.set(n.id, n.parentId);
      if (typeof n.data.groupPath === "string" && !groups.has(n.data.groupPath)) groups.set(n.data.groupPath, n.id);
    }
    const end = (id: string): string | undefined => {
      if (!id.startsWith(GROUP_END)) return lineage(id, this.parents).find((a) => visible.has(a));
      for (let path = id.slice(GROUP_END.length); ; path = path.slice(0, path.lastIndexOf("/"))) {
        if (groups.has(path)) return groups.get(path);
        if (!path.includes("/")) return undefined;
      }
    };
    const inside = (id: string, box: string) => {
      for (let at: string | undefined = id; at !== undefined; at = above.get(at)) if (at === box) return true;
      return false;
    };
    const edges: Edge[] = [], pairs = new Set<string>(), direct = new Set<string>(), count = new Counter();
    for (const rel of this.ws.relationships) {
      if (rel.linked || (rel.id && excluded.has(rel.id))) continue;
      const src = end(rel.source), dst = end(rel.target);
      if (src === undefined || dst === undefined || src === dst) continue;
      const grouped = [rel.source, rel.target].some((e) => e.startsWith(GROUP_END));
      if (grouped && (inside(src, dst) || inside(dst, src))) continue;
      const lifted = src !== rel.source || dst !== rel.target;
      if (lifted ? pairs.has(pair(src, dst)) : direct.has(JSON.stringify([src, dst, rel.description]))) continue;
      if (!lifted) direct.add(JSON.stringify([src, dst, rel.description]));
      pairs.add(pair(src, dst));
      const [label, technology] = this.edgeText(rel);
      edges.push({
        id: rel.id || count.id(src, dst), source: src, target: dst,
        data: { label, technology, ...this.edgePaint(rel), ...(lifted ? {} : edgeFacts(rel)) },
      });
    }
    return edges;
  }

  // --- dynamic and deployment views ------------------------------------

  private dynamicGraph(view: View): Graph {
    const byId = new Map(this.ws.relationships.filter((r) => r.id).map((r) => [r.id, r]));
    const byPair = new Map<string, Relationship>();
    for (const r of this.ws.relationships) if (!byPair.has(pair(r.source, r.target))) byPair.set(pair(r.source, r.target), r);
    const nodes: Node[] = [], edges: Edge[] = [], seen = new Set<string>(), count = new Counter();
    const add = (id: string): boolean => {
      if (seen.has(id)) return true;
      const e = this.elements.get(id)?.element;
      if (!e || !["person", "system", "container", "component", "custom"].includes(e.type)) return false;
      seen.add(id);
      nodes.push(makeNode(e, kindOf(e)));
      return true;
    };
    const ends = (id: string): [string, string] | undefined => {
      for (let at = id.indexOf("__"); at !== -1; at = id.indexOf("__", at + 1))
        if (this.elements.has(id.slice(0, at)) && this.elements.has(id.slice(at + 2))) return [id.slice(0, at), id.slice(at + 2)];
      return undefined;
    };
    const number = (s: string) => (/^\d+$/.test(s) ? Number(s) : undefined);
    const steps = [...view.steps].sort((a, b) => (number(a.order) ?? 0) - (number(b.order) ?? 0));
    steps.forEach((step, i) => {
      const known = byId.get(step.id);
      const found = known ? ([known.source, known.target] as const) : ends(step.id);
      if (!found || !add(found[0]) || !add(found[1])) return;
      const [src, dst] = found, order = number(step.order) ?? i + 1, rel = byPair.get(pair(src, dst));
      let description = step.description || (rel?.description ?? ""), technology = "";
      if (rel) {
        const [text, tech] = this.edgeText(rel);
        technology = tech;
        if (!text) description = "";
      }
      edges.push({
        id: `step-${count.id(src, dst)}`, previousIds: [`step-${order}-${src}__${dst}`], source: src, target: dst,
        data: {
          label: description ? `${order}. ${description}` : String(order), technology, order,
          ...(rel ? { ...this.edgePaint(rel), ...edgeFacts(rel) } : {}),
        },
      });
    });
    this.styleNodes(nodes);
    return withLegend(nodes, edges);
  }

  private deploymentGraph(view: View): Graph {
    const { ws } = this, { scope, environment } = view;
    const systems = new Map(ws.systems.map((s) => [s.id, s as Element]));
    const containers = new Map(ws.systems.flatMap((s) => s.containers.map((c) => [c.id, c as Element] as const)));
    const ours = (id: string) => !scope || this.parents.get(id) === scope;
    const included = new Set(view.included), excluded = new Set(view.excluded);
    const explicit = included.size > 0 && !view.includeAll;
    const selected = (id: string, chain: string[]) =>
      !excluded.has(id) && !chain.some((c) => excluded.has(c)) &&
      (!explicit || included.has(id) || chain.some((c) => included.has(c)));
    const relevant = (n: DeploymentNode, above: string[]): boolean => {
      const chain = [...above, n.id];
      return n.infrastructure.some((i) => selected(i.id, chain)) ||
        n.containers.some((i) => ours(i.of) && selected(i.id, chain)) ||
        n.systems.some((i) => i.of !== scope && selected(i.id, chain)) ||
        n.children.some((c) => relevant(c, chain));
    };
    const nodes: Node[] = [], instances = new Set<string>(), leaves = new Set<string>();
    const leaf = (id: string, parentId: string, kind: string, e: Element | undefined, tags: string[], fallback = "") => {
      nodes.push({ id, parentId, data: { label: e?.name ?? fallback, kind, technology: e?.technology ?? "", description: e?.description ?? "", tags } });
      leaves.add(id);
    };
    const emit = (n: DeploymentNode, parent: string | undefined, above: string[]) => {
      if ((environment && n.environment && n.environment !== environment) || !relevant(n, above)) return;
      const chain = [...above, n.id], box = makeNode(n, "boundary", parent);
      box.data.boundaryLabel = "Deployment Node";
      nodes.push(box);
      for (const i of n.infrastructure) if (selected(i.id, chain)) leaf(i.id, n.id, "infrastructure", i, [...i.tags]);
      for (const [list, kind, of, fits] of [
        [n.systems, "system-instance", systems, (id: string) => id !== scope],
        [n.containers, "container-instance", containers, ours],
      ] as const)
        for (const i of list) if (fits(i.of) && selected(i.id, chain)) {
          const e = of.get(i.of);
          leaf(i.id, n.id, kind, e, [...(e?.tags ?? []), ...i.tags], i.of);
          instances.add(i.id);
        }
      n.children.forEach((c) => emit(c, n.id, chain));
    };
    ws.deployment.forEach((n) => emit(n, undefined, []));
    for (const c of ws.custom) if (included.has(c.id) && !excluded.has(c.id)) { nodes.push(makeNode(c, "custom")); leaves.add(c.id); }

    const edges: Edge[] = [], seen = new Set<string>(), count = new Counter();
    const add = (src: string, dst: string, rel: Relationship) => {
      if (src === dst || seen.has(pair(src, dst))) return;
      seen.add(pair(src, dst));
      const [label, technology] = this.edgeText(rel);
      edges.push({ id: count.id(src, dst), source: src, target: dst, data: { label, technology, ...this.edgePaint(rel), ...edgeFacts(rel) } });
    };
    const without = new Set(view.excludedRelationships), pairs = new Set(view.excludedPairs);
    for (const r of ws.relationships)
      if (!(r.id && without.has(r.id)) && leaves.has(r.source) && leaves.has(r.target)) add(r.source, r.target, r);
    for (const { source, target, rel } of replicated(ws, environment, instances))
      if (!pairs.has(pair(source, target))) add(source, target, rel);
    this.styleNodes(nodes);
    return withLegend(nodes, edges);
  }

  private base(view: View): View | undefined {
    return this.ws.views.find((v) => v.key === view.base && v.type !== "filtered");
  }

  private filteredGraph(view: View): Graph {
    const base = this.base(view);
    if (!base) return withLegend([], []);
    const data = this.build(base), wanted = new Set(view.filterTags);
    const matches = (d: Data) => ["Element", IMPLICIT[d.kind], ...d.tags].some((t) => wanted.has(t));
    let kept = data.nodes.filter((n) => n.data.kind === "boundary" || matches(n.data) !== view.filterExclude);
    for (;;) {
      const occupied = new Set(kept.map((n) => n.parentId));
      const next = kept.filter((n) => n.data.kind !== "boundary" || occupied.has(n.id));
      if (next.length === kept.length) break;
      kept = next;
    }
    const ids = new Set(kept.map((n) => n.id));
    return withLegend(kept, data.edges.filter((e) => ids.has(e.source) && ids.has(e.target)));
  }

  // --- styles ----------------------------------------------------------

  private styleNodes(nodes: Node[]): void {
    const themed = this.ws.theme.elements.length, byTag = new Map<string, [number, Style][]>();
    if (!this.elementStyles.length) return;
    this.elementStyles.forEach((s, i) => { if (!s.dark) byTag.set(s.tag, [...(byTag.get(s.tag) ?? []), [i, s]]); });
    for (const { data } of nodes) {
      if (data.kind === "boundary") { styleBoundary(data, byTag, themed); continue; }
      const implicit = IMPLICIT[data.kind], base = INSTANCE_BASE[data.kind];
      const ordered = ["Element", ...(base ? [base, implicit] : implicit ? [implicit] : []), ...data.tags];
      const matched: string[] = [], origins: Data = {}, size: Data = {};
      let position: string | undefined, tint = "", showMetadata = true, showDescription = true;
      for (const [index, s] of ordered.flatMap((t) => byTag.get(t) ?? [])) {
        if (!matched.includes(s.tag)) matched.push(s.tag);
        for (const field of ["background", "color", "stroke", "icon", "iconPosition"] as const)
          if (s[field]) origins[field] = { tag: s.tag, theme: index < themed };
        if (s.tag !== "Element") data.styleTag = s.tag;
        if (s.properties[LEGEND]) data.styleLabel = s.properties[LEGEND];
        if (HEX.test(s.properties["c4studio.badge"] ?? "")) data.badgeColor = s.properties["c4studio.badge"];
        tint = (s.properties["c4studio.iconTint"] ?? "").trim() || tint;
        if (s.background) data.background = s.background;
        if (s.color) data.textColor = s.color;
        if (s.shape) data.shape = s.shape;
        if (s.width && s.width > 0) size.width = s.width;
        if (s.height && s.height > 0) size.height = s.height;
        if (s.fontSize && s.fontSize > 0) data.styleFontSize = s.fontSize;
        if (s.icon) {
          data.icon = s.icon;
          if (s.iconSource) data.iconSource = s.iconSource; else delete data.iconSource;
        }
        position = s.iconPosition ?? position;
        if (s.border) data.border = s.border;
        if (s.stroke) data.stroke = s.stroke;
        if (s.strokeWidth !== undefined) data.strokeWidth = s.strokeWidth;
        if (s.opacity !== undefined) data.opacity = s.opacity;
        applyStyle(data, ELEMENT_STYLE, s.properties, { strokeWidth: s.strokeWidth });
        showMetadata = s.metadata ?? showMetadata;
        showDescription = s.description ?? showDescription;
      }
      if (matched.length) data.matchedStyles = matched;
      if (has(size)) data.styleSize = size;
      if (has(origins)) data.styleOrigins = origins;
      const colour = tint.toLowerCase() === "true" ? data.textColor || "#ffffff" : HEX.test(tint) ? tint : "";
      if (colour && data.icon) data.iconTint = colour;
      if (data.icon && position && position !== "Top") data.iconPosition = position;
      if (!showMetadata) { data.showMetadata = false; data.technology = ""; }
      if (!showDescription) data.description = "";
    }
  }

  private linesFor(rel: Relationship): Style[] {
    return unique(["Relationship", ...rel.tags]).flatMap((t) => this.lineStyles.filter((s) => s.tag === t));
  }
  private edgeText(rel: Relationship): [string, string] {
    let description = true, metadata = true;
    for (const s of this.linesFor(rel)) { description = s.description ?? description; metadata = s.metadata ?? metadata; }
    return [description ? rel.description : "", metadata ? rel.technology : ""];
  }
  private edgePaint(rel: Relationship): Data {
    const paint: Data = {}, matched: string[] = [], applied: string[] = [], origins: Data = {};
    let routing: string | undefined;
    for (const s of this.linesFor(rel)) {
      if (s.dark) continue;
      if (!applied.includes(s.tag)) applied.push(s.tag);
      if (s.color) origins.color = s.tag;
      if (s.style || s.dashed !== undefined) origins.style = s.tag;
      if (s.tag !== "Relationship" && !matched.includes(s.tag)) matched.push(s.tag);
      if (s.properties[LEGEND]) paint.styleLabel = s.properties[LEGEND];
      if (s.color) paint.color = s.color;
      if (s.thickness !== undefined) paint.thickness = s.thickness;
      if (s.opacity !== undefined) paint.opacity = s.opacity;
      if (s.fontSize && s.fontSize > 0) paint.styleFontSize = s.fontSize;
      if (s.width && s.width > 0) paint.styleWidth = s.width;
      if (s.style) paint.lineStyle = s.style.toLowerCase();
      else if (s.dashed !== undefined) paint.lineStyle = s.dashed ? "dashed" : "solid";
      applyStyle(paint, RELATIONSHIP_STYLE, s.properties, { thickness: s.thickness });
      routing = s.routing ?? routing;
    }
    if (routing === "Orthogonal") paint.styleRouting = "orthogonal";
    if (matched.length) paint.styleTag = matched.join(", ");
    if (applied.length) paint.matchedStyles = applied;
    if (has(origins)) paint.styleOrigins = origins;
    return paint;
  }

  // --- what elements say of themselves ---------------------------------

  private attach(view: View, data: Graph): void {
    const { ws } = this;
    const perspectives = new Map<string, Perspective[]>(), properties = new Map<string, Props>();
    const own = (e: { id: string; properties: Props }) =>
      (e.properties[LABEL_ID] ?? "").trim().toLowerCase() === "true" ? { ...e.properties, [LABEL_ID]: e.id } : e.properties;
    for (const { element } of this.elements.values()) { perspectives.set(element.id, element.perspectives); properties.set(element.id, own(element)); }
    for (const n of deploymentNodes(ws)) for (const i of [...n.systems, ...n.containers]) {
      perspectives.set(i.id, [...i.perspectives, ...(perspectives.get(i.of) ?? [])]);
      properties.set(i.id, { ...(properties.get(i.of) ?? {}), ...own(i) });
    }
    for (const node of data.nodes) {
      const entries = perspectiveEntries(perspectives.get(node.id) ?? []);
      delete node.data.perspectives;
      if (entries.length) node.data.perspectives = entries;
      for (const entry of entries) {
        const s = perspectiveStyle(this.elementStyles, entry);
        if (s?.background) entry.background = s.background;
        if (s?.color) entry.textColor = s.color;
        if (s?.stroke) entry.stroke = s.stroke;
      }
    }
    for (const edge of data.edges) for (const entry of edge.data.perspectives ?? []) {
      const s = perspectiveStyle(this.lineStyles, entry);
      if (s?.color) entry.color = s.color;
    }

    const guarded = readSettings(PROTECTED, ws.properties).protectedTags ?? [];
    for (const node of data.nodes) {
      const found = readSettings(ELEMENT_MARKS, properties.get(node.id) ?? {});
      const asked = found.tags ?? [];
      delete found.tags;
      if (node.data.kind !== "boundary") found.tags = tagsShown(asked, node.data.tags, guarded);
      const marks = Object.fromEntries(Object.entries(found).filter(([k, v]) => k === "glyph" || (Array.isArray(v) ? v.length : v)));
      if (has(marks)) node.data.marks = marks;
      if (node.data.kind === "boundary" && node.data.marks?.badges) {
        let look: Data = {};
        for (const tag of ["Element", node.data.boundaryLabel])
          for (const s of this.elementStyles) if (s.tag === tag && !s.dark) look = badgeLook(look, badgeStyles(s.properties));
        const notation = badgeLook(look, node.data.notation ?? {});
        if (has(notation)) node.data.notation = notation;
      }
    }
    keyReferences(data);

    const settings = readSettings(VIEW_SETTINGS, { ...ws.properties, ...view.properties });
    const hidden = settings.hiddenGlyphs ?? [];
    settleMarks(data, hidden);
    if (settings.legendMode === "cues") data.legend = cueRows(this.elementStyles, this.lineStyles, data, hidden, canon);
    if ("highlight" in settings) highlight(ws, data, settings.highlight);

    for (const node of data.nodes) if (node.data.kind === "boundary") {
      const raw = node.id.startsWith("__group__")
        ? view.properties[`c4studio.autolayout.${node.data.label}`]
        : this.elements.get(node.id)?.element.properties["c4studio.autolayout"];
      const hint = (raw ?? "").trim().toLowerCase();
      if (["tb", "bt", "lr", "rl"].includes(hint)) node.data.rankDirection = hint.toUpperCase();
    }
  }

  build(view: View): Graph {
    if (view.type === "image") throw new Unsupported("an image view is not drawn");
    const data = view.type === "deployment" ? this.deploymentGraph(view)
      : view.type === "dynamic" ? this.dynamicGraph(view)
      : view.type === "filtered" ? this.filteredGraph(view) : this.staticGraph(view);
    this.attach(view, data);
    return data;
  }

  // --- what the renderer is given --------------------------------------

  payload(view: View): Data {
    const { ws } = this, data = this.build(view);
    const nodes = data.nodes.map((n) => {
      const d: Data = { ...n.data, color: n.data.background || (COLOURS[n.data.kind] ?? null) };
      if (IMPLICIT[d.kind]) d.kindTag = IMPLICIT[d.kind];
      const shown = shownProperties(this.elements.get(n.id)?.element.properties ?? {});
      if (has(shown)) d.properties = shown;
      return { id: n.id, data: d, ...(n.parentId === undefined ? {} : { parentId: n.parentId }) };
    });
    const edges = data.edges.map((e) => {
      const edge: Data = { id: e.id, source: e.source, target: e.target, label: e.data.label };
      if (e.previousIds) edge.previousIds = e.previousIds;
      for (const field of ["order", "color", "lineStyle", "thickness", "opacity", "styleRouting", "styleFontSize", "styleWidth", "notation", "marks", "perspectives", "matchedStyles", "styleOrigins", "note", "muted"])
        if (field in e.data) edge[field] = e.data[field];
      let rels = ws.relationships.filter((r) => !r.linked && r.source === e.source && r.target === e.target);
      if (rels.length > 1) rels = rels.filter((r) => r.description === e.data.label);
      if (rels.length === 1)
        edge.relationship = { description: rels[0].description, technology: rels[0].technology, properties: shownProperties(rels[0].properties) };
      return edge;
    });
    const layout = view.layout ?? (view.type === "filtered" ? this.base(view)?.layout : undefined);
    const engine = (view.properties[ENGINE] ?? (view.type === "filtered" ? this.base(view)?.properties[ENGINE] : undefined) ?? ws.properties[ENGINE] ?? "").trim().toLowerCase();
    let icon = "";
    for (const s of this.elementStyles) if (s.tag === "Workspace:Icon" && s.icon && !s.dark) icon = s.icon;
    return {
      nodes, edges, legend: data.legend, notes: data.notes, styleTagCounts: this.tagCounts(),
      perspectives: sorted(new Set([...this.allPerspectives()].map((p) => p.name.trim()))),
      ...(icon ? { workspaceIcon: { src: icon } } : {}),
      rankDirection: layout?.direction ?? "TB", rankSeparation: layout?.rank ?? 90, nodeSeparation: layout?.node ?? 60,
      layoutEngine: engine === "dagre" ? "dagre" : "elk",
    };
  }

  private *allPerspectives(): Iterable<Perspective> {
    for (const { element } of this.elements.values()) yield* element.perspectives;
    for (const n of deploymentNodes(this.ws)) for (const i of [...n.systems, ...n.containers]) yield* i.perspectives;
    for (const r of this.ws.relationships) yield* r.perspectives;
  }

  private tagCounts(): Data {
    const element: Record<string, number> = {}, relationship: Record<string, number> = {};
    const count = (into: Record<string, number>, tags: string[]) => unique(tags).forEach((t) => (into[t] = (into[t] ?? 0) + 1));
    const KIND: Record<string, string[]> = {
      person: ["Person"], system: ["Software System"], container: ["Container"], component: ["Component"], custom: [],
      deployment: ["Deployment Node"], infrastructure: ["Infrastructure Node"],
    };
    for (const { element: e } of this.elements.values()) count(element, ["Element", ...KIND[e.type], ...e.tags]);
    for (const n of deploymentNodes(this.ws)) {
      n.systems.forEach((i) => count(element, ["Element", "Software System Instance", ...i.tags]));
      n.containers.forEach((i) => count(element, ["Element", "Container Instance", ...i.tags]));
    }
    this.ws.relationships.forEach((r) => count(relationship, ["Relationship", ...r.tags]));
    return { element, relationship };
  }
}

const ENGINE = "c4studio.layout.engine";

const shownProperties = (p: Props): Props => Object.fromEntries(Object.entries(p).filter(([k]) => !k.startsWith("c4studio.")));

function perspectiveEntries(list: Perspective[]): Data[] {
  const seen = new Set<string>(), entries: Data[] = [];
  for (const p of list) {
    const name = p.name.trim();
    if (seen.has(name)) continue;
    seen.add(name);
    entries.push({ name, description: p.description, value: p.value, ...(p.url ? { url: p.url } : {}) });
  }
  return entries;
}
function perspectiveStyle(styles: Style[], entry: Data): Style | undefined {
  const base = `Perspective:${entry.name}`, last = (tag: string) => styles.filter((s) => s.tag === tag && !s.dark).pop();
  return last(`${base}[value==${entry.value}]`) ?? last(base);
}
function edgeFacts(rel: Relationship): Data {
  const perspectives = perspectiveEntries(rel.perspectives), marks = readSettings(RELATIONSHIP_MARKS, rel.properties);
  const facts = () => Object.fromEntries(Object.entries(shownProperties(rel.properties))
    .map(([k, v]) => [k.replace(/^calm\.metadata\./, ""), v, k] as const)
    .filter(([, , k]) => k !== "calm.relationship-id" && k !== "calm.relationship-type"));
  return {
    ...(rel.tags.length ? { tags: [...rel.tags] } : {}), ...(perspectives.length ? { perspectives } : {}),
    ...(has(marks) ? { marks } : {}), ...("ref" in marks ? { refFacts: facts() } : {}),
  };
}
function keyReferences(data: Graph): void {
  const names = new Map(data.nodes.map((n) => [n.id, n.data.label])), listed = new Map<number, Data[]>();
  for (const e of data.edges) {
    const facts = e.data.refFacts ?? {};
    delete e.data.refFacts;
    const number = e.data.marks?.ref;
    if (number === undefined) continue;
    const entry = {
      source: names.get(e.source) ?? e.source, target: names.get(e.target) ?? e.target, description: e.data.label,
      technology: e.data.technology, ...(has(facts) ? { properties: facts } : {}),
    };
    const entries = listed.get(number) ?? [];
    listed.set(number, entries);
    if (!entries.some((x) => canon(x) === canon(entry))) entries.push(entry);
  }
  data.notes = [...[...listed.keys()].sort((a, b) => a - b).map((n) => ({ marker: n, reference: true, relationships: listed.get(n) })), ...data.notes];
}
function settleMarks(data: Graph, hidden: string[]): void {
  for (const { data: facts } of [...data.nodes, ...data.edges]) {
    const styled = facts.notation?.glyph, words = facts.notation?.type;
    if (facts.notation) { delete facts.notation.glyph; delete facts.notation.type; if (!has(facts.notation)) delete facts.notation; }
    const marks = facts.marks ?? {}, own = marks.glyph;
    delete marks.glyph;
    const sign = own === undefined ? (styled ?? {}) : overSign(styled, own);
    const shown = Object.fromEntries(Object.entries(sign).filter(([, name]) => !hidden.includes(name as string)));
    if (has(shown)) marks.glyph = shown;
    if (words) marks.type ??= words;
    if (has(marks)) facts.marks = marks; else delete facts.marks;
  }
}

function styleBoundary(data: Data, byTag: Map<string, [number, Style][]>, themed: number): void {
  let tags: string[];
  if (data.boundaryLabel === "Group") {
    const named = unique([data.label, data.groupPath ?? ""]).filter(Boolean).map((n) => `Group:${n}`);
    const wild = [...byTag.keys()].filter((r) => r.startsWith("Group:") && r.endsWith("*") && named.some((t) => t.startsWith(r.slice(0, -1))) && !named.includes(r));
    tags = ["Group", ...wild.sort((a, b) => a.length - b.length || (a < b ? -1 : 1)), ...named];
  } else tags = data.boundaryLabel === "Deployment Node" ? data.tags : [...data.tags, "Boundary", `Boundary:${data.boundaryLabel.replaceAll(" ", "")}`];
  let drawn: Data = {}, label = "";
  const matched: string[] = [], origins: Data = {};
  for (const tag of tags) for (const [index, s] of byTag.get(tag) ?? []) {
    const before = canon(drawn);
    const given = { background: s.background, textColor: s.color, stroke: s.stroke, border: s.border, strokeWidth: s.strokeWidth, opacity: s.opacity };
    Object.assign(drawn, Object.fromEntries(Object.entries(given).filter(([, v]) => v !== undefined && v !== "")));
    applyStyle(drawn, ELEMENT_STYLE, s.properties, { strokeWidth: s.strokeWidth, shape: s.shape });
    delete drawn.shape;
    if (drawn.notation && "shape" in drawn.notation && drawn.notation.shape !== "Node") delete drawn.notation.shape;
    if (drawn.notation && !has(drawn.notation)) delete drawn.notation;
    if (canon(drawn) === before) continue;
    matched.push(tag);
    label = s.properties[LEGEND] || label;
    for (const field of ["background", "color", "stroke"] as const) if (s[field]) origins[field] = { tag, theme: index < themed };
  }
  if (!matched.length) return;
  Object.assign(data, drawn, { matchedStyles: unique(matched), styleTag: matched[matched.length - 1] });
  if (label) data.styleLabel = label;
  if (has(origins)) data.styleOrigins = origins;
}

// --- the key -------------------------------------------------------------

function boundaryRow(d: Data): Data {
  const words = ["badgesColor", "badgesStyle", "boundaryType", "glyph", "type"];
  const notation = Object.fromEntries(Object.entries(d.notation ?? {}).filter(([k]) => !words.includes(k)));
  if (!has(notation) && !d.stroke && !d.background && !d.border && !d.strokeWidth) return BOUNDARY;
  return {
    kind: "element", label: String(d.styleLabel || d.styleTag), colour: d.background ?? "", shape: "Boundary",
    border: d.border || "Solid", stroke: d.stroke || COLOURS.boundary,
    ...("strokeWidth" in d ? { strokeWidth: d.strokeWidth } : {}), ...(has(notation) ? { notation } : {}),
  };
}
function withLegend(nodes: Node[], edges: Edge[]): Graph {
  const rows: Data[] = [], boundaries: Data[] = [], seen = new Set<string>(), captioned = new Map<string, Data>();
  for (const { data: d } of nodes) {
    if (d.kind === "boundary") {
      const row = boundaryRow(d);
      if (!boundaries.some((b) => canon(b) === canon(row))) boundaries.push(row);
      continue;
    }
    const label = d.styleLabel || d.styleTag || KIND_NAMES[d.kind], colour = d.background || COLOURS[d.kind];
    const shape = d.shape || (d.kind.startsWith("person") ? "Person" : "RoundedBox"), border = d.border ?? "";
    const hatch = d.notation?.fillPattern === "hatch";
    const key = canon([label, colour, shape, border, hatch]);
    if (seen.has(key)) continue;
    seen.add(key);
    const row: Data = { kind: "element", label, colour, shape, border, ...(hatch ? { notation: { fillPattern: "hatch" } } : {}) };
    if (d.styleLabel) {
      const look = canon([label, colour, border, hatch]), first = captioned.get(look);
      if (first) { first.shape = "RoundedBox"; continue; }
      captioned.set(look, row);
    }
    rows.push(row);
  }
  const lines: Data[] = [], drawn = new Set<string>(), named = new Map<string, Data>();
  for (const { data: d } of edges) {
    const label = d.styleLabel || d.styleTag || "Relationship";
    const key = canon([label, d.color ?? "", d.lineStyle ?? "", d.thickness, d.notation]);
    if (drawn.has(key)) continue;
    drawn.add(key);
    const row: Data = {
      kind: "relationship", label, ...(d.color ? { colour: d.color } : {}), ...(d.lineStyle ? { lineStyle: d.lineStyle } : {}),
      ...(d.thickness !== undefined ? { thickness: d.thickness } : {}), ...(d.notation ? { notation: d.notation } : {}),
    };
    if (d.styleLabel) {
      const { arrowhead: _, ...rest } = d.notation ?? {};
      const look = canon([label, d.color ?? "", d.thickness, rest]), first = named.get(look);
      if (first) {
        if (first.lineStyle !== row.lineStyle) first.lineStyle = "solid";
        if (first.notation?.arrowhead !== row.notation?.arrowhead) first.notation = { ...rest, arrowhead: "none" };
        continue;
      }
      named.set(look, row);
    }
    lines.push(row);
  }
  return { nodes, edges, legend: [...rows, ...boundaries, ...lines], notes: [] };
}

/** The view's title, its `${name}`s filled from properties. */
export function shownTitle(ws: Workspace, view: View): string {
  return view.title.replace(/\$\{([^${}]+)\}/g, (all, name: string) => {
    const key = name.trim();
    return [view.properties, ws.viewProperties, ws.properties].find((p) => key in p)?.[key] ?? all;
  });
}
export const viewPayload = (ws: Workspace, view: View): Data => new Builder(ws).payload(view);
