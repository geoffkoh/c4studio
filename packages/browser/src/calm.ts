/** FINOS CALM to the model: `languages/calm/` (`reader.py`, `mapping.py`, `project.py`, `views.py`). */
import {
  applyImplied, newView, newWorkspace, pair, replicated, MissingFile, SourceError, VIEW_ORDER,
  type Container, type DeploymentNode, type Element, type Files, type Kind, type Perspective, type Props, type System,
  type View, type ViewType, type Workspace,
} from "./model";
import { readTheme } from "./styles";

type Json = Record<string, any>;
interface Node { id: string; type: string; name: string; description: string; interfaces: Json[]; controls: Json; metadata: unknown; details: Json }
interface Rel {
  id: string; kind: string; description: string; protocol: string; controls: Json; metadata: unknown;
  source: string; target: string; parent: string; nodes: string[]; interfaces: string[];
}
interface Flow { id: string; name: string; description: string; steps: { rel: string; order: number; description: string; back: boolean }[] }

const isObject = (v: unknown): v is Json => typeof v === "object" && v !== null && !Array.isArray(v);
const object = (v: unknown): Json => (isObject(v) ? v : {});

// --- reading and checking ---------------------------------------------------

const KINDS = ["interacts", "connects", "deployed-in", "composed-of", "options"];

function read(source: string): { nodes: Node[]; rels: Rel[]; flows: Flow[]; raw: Json } {
  let raw: unknown;
  try { raw = JSON.parse(source); } catch (e) { throw new SourceError(`not valid JSON: ${(e as Error).message}`); }
  if (!isObject(raw)) throw new SourceError("a CALM architecture is a JSON object");
  const errors: string[] = [], fail = (at: string, what: string) => void errors.push(`${at}: ${what}`);
  const text = (o: Json, key: string, at: string): string => {
    if (typeof o[key] === "string") return o[key];
    fail(at, key in o ? `\`${key}\` must be a string` : `missing required \`${key}\``);
    return "";
  };
  const optional = <T>(o: Json, key: string, at: string, fits: (v: unknown) => v is T, otherwise: T): T => {
    if (o[key] == null) return otherwise;
    if (fits(o[key])) return o[key];
    fail(`${at}.${key}`, "is of the wrong type");
    return otherwise;
  };
  const isText = (v: unknown): v is string => typeof v === "string", isList = (v: unknown): v is any[] => Array.isArray(v);
  const items = (key: string) => optional(raw as Json, key, "", isList, []).map((item, i): [Json, string] => {
    if (!isObject(item)) fail(`${key}[${i}]`, "must be an object");
    return [object(item), `${key}[${i}]`];
  });
  const seen = new Set<string>(), once = (kind: string, id: string, at: string) => {
    if (seen.has(`${kind} ${id}`)) fail(at, `duplicate ${kind} id '${id}'`);
    seen.add(`${kind} ${id}`);
  };
  optional(raw, "controls", "", isObject, {});
  optional(raw, "adrs", "", isList, []);

  const nodes = items("nodes").map(([n, at]): Node => {
    const id = text(n, "unique-id", at);
    once("node", id, at);
    return {
      id, type: text(n, "node-type", at), name: text(n, "name", at), description: text(n, "description", at),
      interfaces: optional(n, "interfaces", at, isList, []).filter(isObject), controls: optional(n, "controls", at, isObject, {}),
      metadata: n.metadata, details: optional(n, "details", at, isObject, {}),
    };
  });
  const known = new Set(nodes.map((n) => n.id));
  const reference = (o: Json, key: string, at: string): string => {
    const id = text(o, key, at);
    if (typeof o[key] === "string" && !known.has(id)) fail(`${at}.${key}`, `unknown node '${id}'`);
    return id;
  };
  const rels = items("relationships").map(([r, at]): Rel => {
    const id = text(r, "unique-id", at), typed = object(r["relationship-type"]), names = Object.keys(typed), kind = names[0];
    once("relationship", id, at);
    const made: Rel = {
      id, kind, description: optional(r, "description", at, isText, ""), protocol: optional(r, "protocol", at, isText, ""),
      controls: optional(r, "controls", at, isObject, {}), metadata: r.metadata, source: "", target: "", parent: "", nodes: [], interfaces: [],
    };
    if (names.length !== 1 || !KINDS.includes(kind)) { fail(at, `\`relationship-type\` must hold one of ${KINDS.join(", ")}`); return made; }
    const body = typed[kind], where = `${at}.relationship-type.${kind}`;
    if (kind === "options") return made;
    if (!isObject(body)) { fail(where, "must be an object"); return made; }
    if (kind === "connects") {
      const end = (key: string) => {
        if (!isObject(body[key])) { fail(where, `missing required \`${key}\``); return ""; }
        made.interfaces.push(...optional(body[key], "interfaces", `${where}.${key}`, isList, []).filter(isText));
        return reference(body[key], "node", `${where}.${key}`);
      };
      made.source = end("source");
      made.target = end("destination");
      return made;
    }
    made.parent = reference(body, kind === "interacts" ? "actor" : "container", where);
    if (!Array.isArray(body.nodes) || !body.nodes.length) fail(where, "`nodes` must be a non-empty array of node ids");
    else for (const n of body.nodes) known.has(n) ? made.nodes.push(n) : fail(`${where}.nodes`, `unknown node '${n}'`);
    if (kind !== "interacts" && made.nodes.includes(made.parent)) fail(where, `'${made.parent}' cannot be ${kind} itself`);
    return made;
  });
  const related = new Set(rels.map((r) => r.id));
  const flows = items("flows").map(([f, at]): Flow => {
    const id = text(f, "unique-id", at);
    once("flow", id, at);
    if (!("transitions" in f)) fail(at, "missing required `transitions`");
    return {
      id, name: text(f, "name", at), description: text(f, "description", at),
      steps: optional(f, "transitions", at, isList, []).map((t, i) => {
        const where = `${at}.transitions[${i}]`, step = object(t), rel = text(step, "relationship-unique-id", where);
        if (rel && !related.has(rel)) fail(where, `unknown relationship '${rel}'`);
        if (!Number.isInteger(step["sequence-number"])) fail(where, "`sequence-number` must be an integer");
        const direction = step.direction ?? "source-to-destination";
        if (!["source-to-destination", "destination-to-source"].includes(direction)) fail(where, `unknown direction '${direction}'`);
        return { rel, order: step["sequence-number"], description: optional(step, "description", where, isText, ""), back: direction === "destination-to-source" };
      }),
    };
  });
  if (errors.length) throw new SourceError(errors.slice(0, 5).join("; "));
  return { nodes, rels, flows, raw };
}

// --- metadata as properties --------------------------------------------------

const merged = (m: unknown): Json => (Array.isArray(m) ? Object.assign({}, ...m.filter(isObject)) : { ...object(m) });
const key = (part: string) => part.replaceAll("%", "%25").replaceAll(".", "%2E");
const scalar = (v: unknown) => (v == null ? "" : String(v));
function flatten(prefix: string, value: unknown): Props {
  const out: Props = {};
  const walk = (at: string, v: unknown): void => {
    if (isObject(v)) for (const [k, x] of Object.entries(v)) walk(at ? `${at}.${key(k)}` : key(k), x);
    else if (Array.isArray(v)) {
      if (v.every((x) => typeof x !== "object" || x === null)) out[at] = v.map(scalar).join(", ");
      else v.forEach((x, i) => walk(`${at}.${i}`, x));
    } else if (at) out[at] = scalar(v);
  };
  walk(prefix, value);
  return out;
}
const facts = (m: unknown) => flatten("", merged(m));
const asWritten = (m: Json): Props =>
  Object.assign({}, ...Object.entries(m).map(([k, v]) => (v !== null && typeof v === "object" ? flatten(k, v) : { [k]: scalar(v) })));
const OWN = "c4studio.";
const own = (m: unknown): Props => Object.fromEntries(Object.entries(asWritten(merged(m))).filter(([k]) => k.startsWith(OWN)));
const ownTags = (m: unknown) => (own(m)["c4studio.tags"] ?? "").split(",").map((t) => t.trim()).filter(Boolean);
const ownGroup = (m: unknown) => (own(m)["c4studio.group"] ?? "").split("/").map((t) => t.trim()).filter(Boolean);
const technology = (m: unknown) => facts(m).technology ?? "";
const metadataProperties = (m: unknown): Props => ({
  ...flatten("calm.metadata", facts(Object.fromEntries(Object.entries(merged(m)).filter(([k]) => k !== "c4studio" && !k.startsWith(OWN))))),
  ...own(m),
});
const requirements = (control: unknown): Json[] => {
  const found = object(control).requirements;
  return Array.isArray(found) ? found.filter(isObject) : [];
};
function controlProperties(controls: Json): Props {
  const props: Props = {};
  for (const [id, control] of Object.entries(controls)) {
    const base = `calm.control.${key(id)}`, needs = requirements(control);
    if (typeof object(control).description === "string") props[`${base}.description`] = control.description;
    needs.forEach((r, i) => {
      const at = needs.length === 1 ? base : `${base}.${i}`;
      for (const k of ["requirement-url", "config-url"]) if (typeof r[k] === "string") props[`${at}.${k}`] = r[k];
      Object.assign(props, flatten(`${at}.config`, r.config || {}));
    });
  }
  return props;
}
const perspectives = (controls: Json): Perspective[] => Object.entries(controls).map(([name, c]) => ({
  name, description: object(c).description ?? "",
  value: requirements(c).map((r) => r["requirement-url"]).filter((u) => typeof u === "string").join(" "),
}));

// --- which C4 kind each node type is --------------------------------------------

type C4 = "person" | "software-system" | "container" | "component" | "deployment-node" | "enterprise-boundary" | "hidden";
interface Entry { kind: C4; external: boolean }
const entry = (kind: C4, external = false): Entry => ({ kind, external });
const DEFAULT: [string, Entry][] = [
  ["actor", entry("person")], ["system", entry("software-system")], ["service", entry("container")], ["database", entry("container")],
  ["webclient", entry("container")], ["data-asset", entry("container")], ["ldap", entry("container")],
  ["ecosystem", entry("enterprise-boundary")], ["network", entry("deployment-node")],
];
const IS_DEFAULT = /^https:\/\/calm\.finos\.org\/standards\/c4\/1\.[01]\/calm-default\.c4-mapping\.json$/;

function mapping(name: unknown, files: Files, seen: string[] = []): Map<string, Entry> {
  if (name === undefined || (typeof name === "string" && IS_DEFAULT.test(name))) return new Map(DEFAULT);
  if (typeof name !== "string" || !name) throw new SourceError("c4studio.calm.mappingFile must be the path of a file");
  if (seen.includes(name)) throw new SourceError(`the C4 mapping '${name}' extends itself`);
  const text = files[name];
  if (text == null) throw new MissingFile(name, "C4 mapping");
  let data: Json;
  try { data = object(JSON.parse(text)); } catch { throw new SourceError(`the C4 mapping '${name}' is not valid JSON`); }
  const types = data.extends === undefined ? new Map<string, Entry>() : mapping(data.extends, files, [...seen, name]);
  for (const [type, e] of Object.entries(object(data["node-types"]))) types.set(type, isObject(e) ? entry(e.kind, e.external === true) : entry(e));
  return types;
}

// --- the model -------------------------------------------------------------------

const IMPLICIT = "calm:architecture";
const LEVEL: Record<string, number> = { "software-system": 1, container: 2, component: 3 };
const AT_LEVEL: C4[] = ["hidden", "software-system", "container", "component"];
const KIND: Record<string, Kind> = { person: "person", "software-system": "system", container: "container", component: "component" };
interface Placed { node: Node; kind: C4; parent?: string; external: boolean; group: string[]; composedIn?: string }

export function readCalm(source: string, files: Files = {}, fileName = "Architecture"): Workspace {
  const doc = read(source), metadata = merged(doc.raw.metadata), said = facts(doc.raw.metadata);
  const ws = newWorkspace(said.name || fileName, said.description ?? "");
  const warn = (message: string) => void ws.warnings.push(message);
  const types = mapping(metadata["c4studio.calm.mappingFile"], files);
  const nodes = new Map(doc.nodes.map((n) => [n.id, n])), parents = new Map<string, string>(), hostOf = new Map<string, string>();

  const ancestors = (id: string): string[] => {
    const chain: string[] = [];
    for (let up = parents.get(id); up !== undefined && up !== id && !chain.includes(up); up = parents.get(up)) chain.push(up);
    return chain;
  };
  for (const rel of doc.rels) {
    if (rel.kind !== "composed-of" && rel.kind !== "deployed-in") continue;
    const table = rel.kind === "composed-of" ? parents : hostOf;
    for (const child of rel.nodes) {
      if (table.has(child)) warn(`'${child}' is already ${rel.kind} '${table.get(child)}'; the first one is used`);
      else if (table === parents && [rel.parent, ...ancestors(rel.parent)].includes(child)) warn(`'${child}' already holds '${rel.parent}'`);
      else table.set(child, rel.parent);
    }
  }

  // Each node's C4 kind and parent, as FINOS's own projection decides.
  const mapped = (id: string) => types.get(nodes.get(id)!.type)?.kind, placed = new Map<string, Placed>();
  const place = (id: string): Placed => {
    const done = placed.get(id);
    if (done) return done;
    const node = nodes.get(id)!, chain = ancestors(id), given = types.get(node.type);
    const at = chain.findIndex((a) => !["enterprise-boundary", "deployment-node", "hidden", "person"].includes(mapped(a) ?? ""));
    const between = (at < 0 ? chain : chain.slice(0, at)).reverse().filter((a) => mapped(a) === "enterprise-boundary");
    const e: Placed = {
      node, kind: given?.kind ?? "software-system", external: given?.external ?? false, parent: at < 0 ? undefined : chain[at],
      group: [...between.map((a) => nodes.get(a)!.name), ...ownGroup(node.metadata)],
    };
    placed.set(id, e);
    const parent = e.parent === undefined ? undefined : place(e.parent), above = parent ? (LEVEL[parent.kind] ?? 0) : 0;
    const level = LEVEL[e.kind], below = AT_LEVEL[Math.min(above + 1, 3)];
    if (!given) { if (above > 0) e.kind = below; }
    else if (level !== undefined && parent && level <= above) e.kind = below;
    if (e.kind === "person") e.parent = undefined;
    if (parent?.kind === "component" && e.kind in LEVEL) { e.kind = "component"; e.composedIn = e.parent; e.parent = parent.parent; }
    if (e.kind === "component" && (e.parent === undefined || place(e.parent).kind !== "container")) e.kind = "container";
    if (e.kind === "container" && e.parent !== undefined && place(e.parent).kind !== "software-system") e.parent = undefined;
    return e;
  };
  doc.nodes.forEach((n) => place(n.id));
  const all = [...placed.values()], orphans = all.filter((e) => e.kind === "container" && e.parent === undefined);
  orphans.forEach((e) => (e.parent = IMPLICIT));
  if (all.some((e) => e.kind === "enterprise-boundary"))
    for (const e of all) if (e.kind in KIND && !ancestors(e.node.id).some((a) => mapped(a) === "enterprise-boundary")) e.external = true;

  const element = (e: Placed, type: Kind, id = e.node.id): Element => {
    const { node } = e, technical = type !== "person" && type !== "system", deployed = type === "deployment" || type === "infrastructure";
    const properties: Props = { "calm.node-type": node.type, ...metadataProperties(node.metadata) };
    for (const { "unique-id": iid, ...rest } of node.interfaces) if (typeof iid === "string") Object.assign(properties, flatten(`calm.interface.${key(iid)}`, rest));
    Object.assign(properties, controlProperties(node.controls));
    for (const k of ["detailed-architecture", "required-pattern"]) if (typeof node.details[k] === "string") properties[`calm.${k}`] = node.details[k];
    if (e.composedIn) properties["calm.composed-in"] = e.composedIn;
    return {
      type, id, name: node.name, description: node.description, properties, perspectives: perspectives(node.controls),
      ...(technical ? { technology: technology(node.metadata) || (deployed ? node.type : "") } : {}),
      tags: [`CALM:${node.type}`, ...Object.keys(node.controls).map((c) => `CALM:control:${c}`),
        ...(e.external && (e.kind === "container" || e.kind === "component") ? ["External"] : []), ...ownTags(node.metadata)],
      group: (type === "infrastructure" ? [] : type === "deployment" ? ownGroup(node.metadata) : e.group).join("/"),
      external: e.external && !technical,
    };
  };
  const systems = new Map<string, System>(), containers = new Map<string, Container>();
  if (orphans.length) {
    const made: System = {
      type: "system", id: IMPLICIT, name: ws.name, description: "The containers that no software system in the architecture holds",
      tags: ["CALM:implicit-system"], properties: {}, perspectives: [], group: "", external: false, containers: [],
    };
    systems.set(IMPLICIT, made);
    ws.systems.push(made);
  }
  for (const level of ["person", "software-system", "container", "component"]) for (const e of all) {
    if (e.kind !== level) continue;
    const made = element(e, KIND[level]);
    if (level === "person") ws.people.push(made);
    else if (level === "software-system") {
      const s: System = { ...made, containers: [] };
      if (!systems.has(s.id)) systems.set(s.id, s);
      ws.systems.push(s);
    } else if (level === "container") {
      const c: Container = { ...made, components: [] };
      containers.set(c.id, c);
      systems.get(e.parent!)!.containers.push(c);
    } else containers.get(e.parent!)!.components.push(made);
  }

  // `deployed-in` as one deployment environment.
  const network = all.filter((e) => e.kind === "deployment-node").map((e) => e.node.id), hosting = new Set(hostOf.values());
  const infrastructure = new Set(network.filter((i) => hostOf.has(i) && !hosting.has(i)));
  const hosts = new Set([...hosting, ...network].filter((i) => !infrastructure.has(i)));
  const environment = hosting.size || network.length ? said.environment || "Default" : undefined;
  const deployed = new Map<string, string[]>(), boxes = new Map<string, DeploymentNode>();
  const deploy = (id: string, drawn: string) => void deployed.set(id, [...(deployed.get(id) ?? []), drawn]);
  for (const { id } of doc.nodes) if (hosts.has(id)) {
    const e = placed.get(id)!;
    boxes.set(id, {
      ...element(e, "deployment", e.kind === "deployment-node" ? id : `deploy:${id}`), environment: environment!,
      infrastructure: [], systems: [], containers: [], children: [],
    });
  }
  for (const [id, box] of boxes) {
    if (placed.get(id)!.kind === "deployment-node") deploy(id, box.id);
    (boxes.get(hostOf.get(id) ?? "")?.children ?? ws.deployment).push(box);
  }
  for (const [child, host] of hostOf) {
    if (boxes.has(child)) continue;
    const e = placed.get(child)!, box = boxes.get(host)!, id = `${child}@${host}`;
    const instance = { type: "instance" as const, id, of: child, tags: [], properties: {}, perspectives: [] };
    if (infrastructure.has(child)) { box.infrastructure.push(element(e, "infrastructure")); deployed.set(child, [child]); }
    else if (e.kind === "container") { box.containers.push(instance); deploy(child, id); }
    else if (e.kind === "software-system") { box.systems.push(instance); deploy(child, id); }
    else warn(`'${child}' is a ${e.kind}, which cannot be deployed`);
  }

  // Relationships.
  const made = new Map<string, string[]>();
  const end = (id: string) => {
    const e = placed.get(id)!;
    return e.kind === "enterprise-boundary" ? `group:${[...e.group, e.node.name].join("/")}` : id;
  };
  for (const rel of doc.rels) {
    if (rel.kind === "options") { warn(`'${rel.id}' is an \`options\`, which belongs in a pattern`); continue; }
    if (rel.kind !== "connects" && rel.kind !== "interacts") continue;
    const pairs = rel.kind === "connects" ? [[rel.source, rel.target]] : rel.nodes.map((n) => [rel.parent, n]), ids: string[] = [];
    for (const [source, target] of pairs) {
      const base = pairs.length === 1 ? rel.id : `${rel.id}/${target}`, kinds = [source, target].map((i) => placed.get(i)!.kind);
      const nowhere = [source, target].some((i) => {
        const { kind } = placed.get(i)!;
        return kind === "hidden" || (kind === "enterprise-boundary" && ![...placed.keys()].some((x) => ancestors(x).includes(i)));
      });
      let ends = [[end(source), end(target)]], names = [base];
      if (!nowhere && kinds.includes("deployment-node")) {
        ends = (deployed.get(source) ?? []).flatMap((s) => (deployed.get(target) ?? []).map((t) => [s, t]));
        names = ends.map(([s, t]) => (ends.length === 1 ? base : `${base}@${s}>${t}`));
      }
      if (nowhere || !ends.length) { warn(`'${rel.id}' is not drawn`); continue; }
      ends.forEach(([s, t], i) => ws.relationships.push({
        id: names[i], source: s, target: t, description: rel.description, technology: rel.protocol || technology(rel.metadata), linked: false,
        tags: [...Object.keys(rel.controls).map((c) => `CALM:control:${c}`), ...ownTags(rel.metadata)], perspectives: perspectives(rel.controls),
        properties: {
          "calm.relationship-id": rel.id, "calm.relationship-type": rel.kind,
          ...(rel.interfaces.length ? { "calm.interfaces": rel.interfaces.join(", ") } : {}),
          ...metadataProperties(rel.metadata), ...controlProperties(rel.controls),
        },
      }));
      ids.push(...names);
    }
    made.set(rel.id, ids);
  }
  const { [OWN_VIEWS]: ownViews, ...settings } = metadata;
  Object.assign(ws.properties, asWritten(settings), controlProperties(object(doc.raw.controls)));
  applyImplied(ws);
  checkIds(ws);

  // Views: the standard set, then the architecture's own.
  const families = viewFamilies(metadata["c4studio.calm.viewFamilies"]), keys = new Set<string>();
  const add = (type: ViewType, base: string, title: string, given: Partial<View> = {}) => {
    let name = slug(base);
    for (let n = 2; keys.has(name); n++) name = `${slug(base)}-${n}`;
    keys.add(name);
    const view = newView(type, name, { title, includeAll: type !== "dynamic", ...given });
    ws.views.push(view);
    return view;
  };
  const inner = ws.systems.filter((s) => !s.external), short = (id: string) => (id === IMPLICIT ? "architecture" : id);
  if (families.has("landscape") && (ws.people.length || ws.systems.length)) add("systemLandscape", "landscape", "System Landscape");
  if (families.has("context") && ws.systems.length > 1) for (const s of inner) add("systemContext", `context-${short(s.id)}`, `${s.name} - System Context`, { scope: s.id });
  if (families.has("containers")) for (const s of inner) if (s.containers.length) add("container", `containers-${short(s.id)}`, `${s.name} - Containers`, { scope: s.id });
  if (families.has("components")) for (const c of inner.flatMap((s) => s.containers)) if (c.components.length >= 2) add("component", `components-${c.id}`, `${c.name} - Components`, { scope: c.id });
  if (families.has("deployment") && environment !== undefined) add("deployment", "deployment", `Deployment - ${environment}`, { environment });
  if (families.has("flows")) {
    const byId = new Map(ws.relationships.filter((r) => r.id).map((r) => [r.id, r]));
    const drawn = new Set([...ws.people, ...ws.systems, ...ws.systems.flatMap((s) => [...s.containers, ...s.containers.flatMap((c) => c.components)])].map((e) => e.id));
    for (const flow of doc.flows) {
      const view = add("dynamic", `flow-${flow.id.replace(/^flow-/, "")}`, flow.name, { description: flow.description });
      for (const step of flow.steps) {
        const rels = (made.get(step.rel) ?? []).map((id) => byId.get(id)!);
        if (!rels.length || !rels.every((r) => drawn.has(r.source) && drawn.has(r.target))) { warn(`a step of '${flow.name}' is left out`); continue; }
        for (const r of rels) view.steps.push({ id: step.back ? `${r.target}__${r.source}` : r.id, order: String(step.order), description: step.description });
      }
    }
  }
  if (ownViews !== undefined) addOwnViews(ws, ownViews, environment, made, warn);
  ws.views.sort((a, b) => VIEW_ORDER.indexOf(a.type) - VIEW_ORDER.indexOf(b.type));

  const theme = metadata["c4studio.calm.theme"];
  for (const name of Array.isArray(theme) ? theme : theme === undefined ? [] : [theme]) {
    // Never fetched, even by a host that would: Python does not either.
    readTheme(name, /^https?:/.test(name) ? { [name]: null } : files, ws.theme, warn);
  }
  return ws;
}

/** An id the projection made up must not be one the document uses. */
function checkIds(ws: Workspace): void {
  const ids = [...ws.people, ...ws.systems, ...ws.systems.flatMap((s) => [...s.containers, ...s.containers.flatMap((c) => c.components)])].map((e) => e.id);
  const visit = (n: DeploymentNode) => { ids.push(n.id, ...[...n.infrastructure, ...n.containers, ...n.systems].map((i) => i.id)); n.children.forEach(visit); };
  ws.deployment.forEach(visit);
  ids.push(...ws.relationships.map((r) => r.id).filter(Boolean));
  const twice = ids.find((id, i) => ids.indexOf(id) !== i);
  if (twice !== undefined) throw new SourceError(`the id '${twice}' is used twice once CALM is drawn as C4`);
}

// --- views an architecture defines ---------------------------------------------------

const OWN_VIEWS = "c4studio.calm.views";
const FAMILIES = ["landscape", "context", "containers", "components", "deployment", "flows"];
const slug = (s: string) => s.replace(/[^A-Za-z0-9_-]+/g, "-").replace(/^-+|-+$/g, "") || "view";
const viewFamilies = (v: unknown): Set<string> => {
  const names = typeof v === "string" ? v.split(",").map((n) => n.trim()) : Array.isArray(v) && v.every((n) => typeof n === "string") ? v : FAMILIES;
  return new Set(names.filter((n) => FAMILIES.includes(n)));
};
const TYPES: Record<string, ViewType> = {
  landscape: "systemLandscape", context: "systemContext", containers: "container", components: "component", deployment: "deployment",
};
const ALIASES: Record<string, string> = { systemlandscape: "landscape", systemcontext: "context", container: "containers", component: "components" };
interface Match { tags: string[]; group: string; level: number; still: string[]; deployed: string[] }

function addOwnViews(ws: Workspace, written: unknown, environment: string | undefined, made: Map<string, string[]>, warn: (m: string) => void): void {
  if (!Array.isArray(written)) return warn(`${OWN_VIEWS} must be a list of views`);
  const nodes = new Map<string, Match>(), seen = new Set<string>();
  const add = (e: Element, level: number) => void nodes.set(e.id, { tags: e.tags, group: e.group, level, still: [e.id], deployed: [] });
  ws.people.forEach((p) => add(p, 1));
  for (const s of ws.systems) { add(s, 1); for (const c of s.containers) { add(c, 2); c.components.forEach((x) => add(x, 3)); } }
  const host = (id: string, e: Element) => {
    if (!nodes.has(id)) nodes.set(id, { tags: e.tags, group: e.group, level: 1, still: [], deployed: [] });
    nodes.get(id)!.deployed.push(e.id);
  };
  const visit = (n: DeploymentNode) => {
    host(n.id.replace(/^deploy:/, ""), n);
    n.infrastructure.forEach((i) => host(i.id, i));
    for (const i of [...n.containers, ...n.systems]) nodes.get(i.of)!.deployed.push(i.id);
    n.children.forEach(visit);
  };
  ws.deployment.forEach(visit);

  for (const given of written) {
    const text = (k: string) => (typeof object(given)[k] === "string" ? given[k].trim() : ""), name = text("key");
    const squashed = text("type").replace(/[- ]/g, "").toLowerCase(), kind = ALIASES[squashed] ?? squashed;
    if (!name || slug(name) !== name || !TYPES[kind]) { warn(`${OWN_VIEWS}: '${name}' needs a key and a type; left out`); continue; }
    const scope = ((): string | undefined => {
      const asked = text("scope");
      if (kind === "landscape") return asked ? undefined : "";
      if (kind === "deployment") return environment !== undefined && (!asked || ws.systems.some((s) => s.id === asked)) ? asked : undefined;
      const could = kind === "context" ? ws.systems.map((s) => s.id) : kind === "containers" ? ws.systems.filter((s) => s.containers.length).map((s) => s.id)
        : ws.systems.flatMap((s) => s.containers.filter((c) => c.components.length).map((c) => c.id));
      return !asked && could.length === 1 ? could[0] : could.includes(asked) ? asked : undefined;
    })();
    if (scope === undefined) { warn(`${OWN_VIEWS}: '${name}' has a scope it cannot be of; left out`); continue; }
    const deepest = ({ landscape: 1, context: 1, containers: 2 } as Record<string, number>)[kind] ?? 3;
    // The lines an `exclude` names, by a relationship's id or a tag. A node's id is the node.
    const without = new Set<string>();
    const lines = (term: string, tag: string | undefined): string[] => nodes.has(term) ? []
      : made.get(term) ?? (tag ? ws.relationships.filter((r) => r.id && r.tags.includes(tag)).map((r) => r.id) : []);
    const select = (k: string): { everything: boolean; ids: string[] } => {
      const raw = given[k] ?? [], terms: string[] = (typeof raw === "string" ? raw.split(",") : Array.isArray(raw) ? raw : []).map((t: unknown) => String(t).trim()).filter(Boolean);
      const ids = terms.filter((t) => t !== "*").flatMap((term) => {
        const at = term.indexOf(":"), by = at < 0 ? "" : term.slice(0, at).trim(), what = term.slice(at + 1).trim();
        const hits = nodes.has(term) ? [nodes.get(term)!] : [...nodes.values()].filter((n) => n.level <= deepest && what &&
          ((by === "tag" && n.tags.includes(what)) || (by === "group" && `${n.group}/`.startsWith(`${what}/`))));
        const found = hits.flatMap((n) => (kind === "deployment" ? n.deployed : n.still));
        const cut = k === "exclude" ? lines(term, by === "tag" ? what : undefined) : [];
        for (const id of cut) without.add(id);
        if (k === "include" && made.has(term) && !nodes.has(term)) warn(`${OWN_VIEWS}: '${term}' is a relationship; one is drawn when both its ends are, so include those`);
        else if (!found.length && !cut.length) warn(`${OWN_VIEWS}: '${term}' matches nothing '${name}' can show`);
        return found;
      });
      return { everything: terms.includes("*"), ids: [...new Set(ids)] };
    };
    const shown = select("include"), hidden = select("exclude"), direction = text("direction").toUpperCase();
    const view = newView(TYPES[kind], name, {
      scope, title: text("title") || name, description: text("description"), environment: kind === "deployment" ? environment : "",
      includeAll: shown.everything || !("include" in given), included: shown.ids, excluded: hidden.ids,
      ...(["TB", "BT", "LR", "RL"].includes(direction) ? { layout: { direction, rank: 100, node: 50 } } : {}),
      properties: Object.fromEntries(Object.entries(object(given.properties)).filter(([, v]) => !isObject(v))
        .map(([k, v]) => [k, Array.isArray(v) ? v.join(", ") : String(v)])),
    });
    view.excludedRelationships = [...without];
    if (kind === "deployment" && without.size) {
      // One line stands for every relationship between two instances, so it goes only when they all do.
      const gone = new Map<string, boolean>();
      for (const { source, target, rel } of replicated(ws, view.environment)) {
        const key = pair(source, target);
        gone.set(key, (gone.get(key) ?? true) && without.has(rel.id));
      }
      view.excludedPairs = [...gone].filter(([, all]) => all).map(([key]) => key);
    }
    if (!view.includeAll && !view.included.length) { warn(`${OWN_VIEWS}: '${name}' has nothing to show; left out`); continue; }
    if (seen.has(name)) { warn(`${OWN_VIEWS}: '${name}' is already used; left out`); continue; }
    seen.add(name);
    const at = ws.views.findIndex((v) => v.key === name);
    if (at >= 0 && ws.views[at].type === view.type) ws.views[at] = view;
    else { if (at >= 0) ws.views.splice(at, 1); ws.views.push(view); }
  }
}
