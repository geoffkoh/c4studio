/** Structurizr DSL to the model: `languages/structurizr/dsl/`, without its files and bulk directives. */
import {
  applyImplied, elementIndex, newView, newWorkspace, pair, replicated, sorted, SourceError, Unsupported, VIEW_ORDER,
  type Container, type DeploymentNode, type Element, type Files, type Instance, type Kind, type Perspective, type Props,
  type Relationship, type Style, type System, type View, type ViewType, type Workspace,
} from "./model";
import { applyConstants, expandIncludes } from "./preprocess";
import { BORDERS, ICON_POSITIONS, LINE_STYLES, readTheme, ROUTINGS, SHAPES, usableIcon } from "./styles";

// --- tokens --------------------------------------------------------------

interface Token { type: string; value: string; line: number; start: number; end: number }

const TOKEN = new RegExp([
  String.raw`(?<COMMENT>\/\/[^\n]*)`, String.raw`(?<BLOCK>\/\*.*?\*\/)`, String.raw`(?<HASH>(?<=^|\n)[ \t]*#[^\n]*)`,
  String.raw`(?<TEXT>"""[ \t]*\r?\n(?:[^\n]*\n)*?[^\n]*"""(?=[ \t]*\r?(?:\n|$)))`,
  String.raw`(?<STRING>"(?:[^"\\\n]|\\.)*")`, String.raw`(?<OPEN>"[^\n]*)`,
  String.raw`(?<URL>[A-Za-z][A-Za-z0-9+.\-]*:\/\/[^\s"]+)`, String.raw`(?<JOIN>\\\r?\n[ \t]*)`, "(?<ARROW>->)", "(?<EQEQ>==)",
  "(?<NEQ>!=)", "(?<EQUALS>=)", String.raw`(?<DOT>\.)`, "(?<COMMA>,)", String.raw`(?<LBRACE>\{)`, String.raw`(?<RBRACE>\})`,
  "(?<BANG>!)", String.raw`(?<WILDCARD>\*)`, String.raw`(?<NEWLINE>\n)`, "(?<COLOR>#[0-9A-Fa-f]{3,8})",
  "(?<IDENT>[A-Za-z_](?:[A-Za-z0-9_]|-(?!>))*)", "(?<NUMBER>[0-9]+)", String.raw`(?<SKIP>[ \t\r]+)`,
].join("|"), "gs");
const JOINED = /\\\r?\n[ \t]*/g;
const SKIPPED = new Set(["COMMENT", "BLOCK", "HASH", "NEWLINE", "SKIP", "JOIN"]);
const unquote = (v: string) =>
  (v.length >= 2 && v[0] === '"' && v.endsWith('"') ? v.slice(1, -1) : v).replaceAll('\\"', '"').replaceAll("\\n", "\n");
const text = (t: Token) => unquote(t.value);
const newlines = (s: string) => s.split("\n").length - 1;

function textBlock(raw: string): string {
  const lines = raw.split("\n").slice(1, -1).map((l) => l.replace(/\r+$/, ""));
  const indent = (l: string) => l.length - l.replace(/^[ \t]+/, "").length;
  const first = indent(lines[0] ?? "");
  return lines.map((l) => l.slice(Math.min(first, indent(l)))).join("\n");
}

function tokenize(source: string): Token[] {
  const tokens: Token[] = [];
  let line = 1, logical = 1;
  for (const m of source.matchAll(TOKEN)) {
    const kind = Object.entries(m.groups!).find(([, v]) => v !== undefined)![0], raw = m[0];
    let type = kind, value = raw;
    if (kind === "TEXT") [type, value] = ["STRING", `"${textBlock(raw)}"`];
    else if (kind === "STRING") value = raw.replace(JOINED, "");
    else if (kind === "OPEN") [type, value] = ["STRING", `${raw.trimEnd()}"`];
    else if (kind === "URL") [type, value] = ["STRING", `"${raw}"`];
    if (!SKIPPED.has(kind)) tokens.push({ type, value, line: logical, start: m.index, end: m.index + raw.length });
    if (raw.includes("\n")) {
      line += newlines(raw);
      const joined = kind === "TEXT" || kind === "JOIN" || (type === "STRING" && newlines(raw) === (raw.match(JOINED)?.length ?? 0));
      if (!joined) logical = line;
    }
  }
  tokens.push({ type: "EOF", value: "", line: logical, start: source.length, end: source.length });
  const out: Token[] = [];
  for (let i = 0; i < tokens.length; i++) {
    const tok = { ...tokens[i] };
    if (tok.type === "IDENT")
      while (tokens[i + 2]?.type === "IDENT" && tokens[i + 1].type === "DOT" && tokens[i + 1].line === tok.line &&
        tokens[i + 2].line === tok.line && tokens[i + 1].start === tok.end && tokens[i + 2].start === tokens[i + 1].end) {
        tok.value += `.${tokens[i + 2].value}`;
        tok.end = tokens[i + 2].end;
        i += 2;
      }
    out.push(tok);
  }
  return out;
}

// --- include and exclude expressions --------------------------------------

type Term =
  | { kind: "all" } | { kind: "ident"; id: string } | { kind: "near"; id: string; into: boolean; outOf: boolean }
  | { kind: "between"; from: string; to: string }
  | { kind: "compare"; subject: string; prop: string; not: boolean; values: string[] };
const COMPARE = /^(element|relationship)(?:\.(\w+))?(==|!=)(.*)$/;
const isExpression = (tokens: Token[]) => tokens.some((t) =>
  ["DOT", "EQEQ", "NEQ", "ARROW", "COMMA"].includes(t.type) || (t.type === "STRING" && (COMPARE.test(text(t)) || text(t).includes("->"))));

function quotedTerm(written: string): Term | undefined {
  const t = written.trim(), m = COMPARE.exec(t);
  if (m) return { kind: "compare", subject: m[1], prop: (m[2] ?? "").toLowerCase(), not: m[3] === "!=", values: m[4].split(",").map((v) => v.trim()).filter(Boolean) };
  const at = t.indexOf("->");
  if (at > 0 && t.slice(0, at).trim() && t.slice(at + 2).trim()) return { kind: "between", from: t.slice(0, at).trim(), to: t.slice(at + 2).trim() };
  return t ? { kind: "ident", id: t } : undefined;
}

function parseTerms(tokens: Token[]): Term[] {
  const terms: Term[] = [], type = (i: number) => tokens[i]?.type ?? "", value = (i: number) => tokens[i]?.value ?? "";
  for (let i = 0; i < tokens.length; ) {
    const compared = ["EQEQ", "NEQ"].includes(type(i + 1));
    if (type(i) === "WILDCARD") {
      if (type(i + 1) === "ARROW" && ["IDENT", "WILDCARD"].includes(type(i + 2))) { terms.push({ kind: "between", from: "*", to: value(i + 2) }); i += 3; }
      else { terms.push({ kind: "all" }); i++; }
    } else if (type(i) === "STRING") {
      const term = quotedTerm(text(tokens[i++]));
      if (term) terms.push(term);
    } else if (type(i) === "ARROW" && type(i + 1) === "IDENT") {
      const both = type(i + 2) === "ARROW";
      terms.push({ kind: "near", id: value(i + 1), into: true, outOf: both });
      i += both ? 3 : 2;
    } else if (type(i) === "IDENT" && compared) {
      let [subject, prop] = [value(i).toLowerCase(), ""];
      const at = subject.indexOf(".");
      if (at > 0 && ["element", "relationship"].includes(subject.slice(0, at))) [subject, prop] = [subject.slice(0, at), subject.slice(at + 1)];
      const not = type(i + 1) === "NEQ", values: string[] = [];
      for (i += 2; ["IDENT", "STRING", "NUMBER", "WILDCARD"].includes(type(i)); ) {
        values.push(text(tokens[i++]));
        if (type(i) !== "COMMA") break;
        i++;
      }
      terms.push({ kind: "compare", subject, prop, not, values });
    } else if (type(i) === "IDENT" && type(i + 1) === "ARROW") {
      if (type(i + 2) === "WILDCARD" || (type(i + 2) === "IDENT" && type(i + 3) !== "ARROW")) { terms.push({ kind: "between", from: value(i), to: value(i + 2) }); i += 3; }
      else { terms.push({ kind: "near", id: value(i), into: false, outOf: true }); i += 2; }
    } else if (type(i) === "IDENT") terms.push({ kind: "ident", id: value(i++) });
    else i++;
  }
  return terms;
}

const TYPE_NAME: Record<Kind, string> = {
  person: "Person", system: "Software System", container: "Container", component: "Component", custom: "Custom",
  deployment: "Deployment Node", infrastructure: "Infrastructure Node",
};

function evaluate(terms: Term[], ws: Workspace, rels: Relationship[], resolve: (id: string) => string) {
  const index = elementIndex(ws), ids = new Set<string>(), found: Relationship[] = [];
  const squash = (s: string) => s.replaceAll(" ", "").toLowerCase();
  for (const t of terms) {
    if (t.kind === "all") for (const id of index.keys()) ids.add(id);
    else if (t.kind === "ident") ids.add(resolve(t.id));
    else if (t.kind === "near") {
      const id = resolve(t.id);
      ids.add(id);
      for (const r of rels) {
        if (t.into && resolve(r.target) === id) ids.add(resolve(r.source));
        if (t.outOf && resolve(r.source) === id) ids.add(resolve(r.target));
      }
    } else if (t.kind === "between")
      found.push(...rels.filter((r) => (t.from === "*" || resolve(r.source) === resolve(t.from)) && (t.to === "*" || resolve(r.target) === resolve(t.to))));
    else if (t.subject === "element") {
      const hit = (id: string) => {
        const { element: e, parent } = index.get(id)!;
        if (t.prop === "type") return t.values.some((v) => squash(v) === squash(TYPE_NAME[e.type]));
        if (t.prop === "tag") return t.values.every((v) => ["Element", TYPE_NAME[e.type], ...e.tags].includes(v));
        return t.prop === "parent" && !!parent && t.values.some((v) => resolve(v) === parent);
      };
      for (const id of index.keys()) if (hit(id) !== t.not) ids.add(id);
    } else if (t.subject === "relationship") {
      const hit = (r: Relationship) => {
        if (t.prop === "" && t.values.includes("*")) return true;
        if (t.prop === "tag") return t.values.every((v) => ["Relationship", ...r.tags].includes(v));
        if (t.prop === "source") return t.values.some((v) => resolve(v) === resolve(r.source));
        return t.prop === "destination" && t.values.some((v) => resolve(v) === resolve(r.target));
      };
      found.push(...rels.filter((r) => hit(r) !== t.not));
    }
  }
  return { ids, rels: found };
}

// --- the parser -----------------------------------------------------------

const ELEMENTS = ["person", "softwaresystem", "container", "component", "deploymentnode", "infrastructurenode",
  "softwaresysteminstance", "containerinstance", "deploymentgroup", "element"];
const CHILDREN: Record<string, string[]> = {
  softwaresystem: ["container"], container: ["component"],
  deploymentnode: ["deploymentnode", "infrastructurenode", "softwaresysteminstance", "containerinstance"],
};
const KIND: Record<string, Kind> = {
  person: "person", softwaresystem: "system", container: "container", component: "component", element: "custom",
  deploymentnode: "deployment", infrastructurenode: "infrastructure",
};
const VIEWS: Record<string, ViewType> = {
  systemlandscape: "systemLandscape", systemcontext: "systemContext", container: "container", component: "component",
  dynamic: "dynamic", deployment: "deployment", custom: "custom",
};
const DIRECTIONS: Record<string, string> = {
  tb: "TB", bt: "BT", lr: "LR", rl: "RL", topbottom: "TB", bottomtop: "BT", leftright: "LR", rightleft: "RL",
};
const list = (s: string) => s.split(",").map((t) => t.trim()).filter(Boolean);
type Body = { id: string; tags: string[]; properties: Props; perspectives: Perspective[]; description?: string; technology?: string };

class Parser {
  private tokens: Token[];
  private at = 0;
  private ws = newWorkspace("", "");
  private ids = new Map<string, string>();
  private taken = new Set<string>();
  private hierarchical = false;
  private implied = false;
  private scopes: string[] = [];
  private envKey = "";
  private environment = "";
  private environments = new Map<string, string>();
  private groups: string[] = [];
  private deploymentGroups = new Set<string>();
  private pending: { view: View; include: boolean; tokens: Token[] }[] = [];
  private ends: { rel: Relationship; scopes: string[]; env: string; line: number }[] = [];
  private aliases = new Map<string, Relationship>();
  private step = 0;
  private parallel: number | undefined;

  constructor(source: string, private files: Files) { this.tokens = tokenize(applyConstants(expandIncludes(source, files), textBlock)); }

  // the token stream
  private peek(ahead = 0): Token { return this.tokens[Math.min(this.at + ahead, this.tokens.length - 1)]; }
  private next(): Token { const t = this.peek(); if (this.at < this.tokens.length) this.at++; return t; }
  private is(...types: string[]): boolean { return types.includes(this.peek().type); }
  private word(): string { return this.is("IDENT") ? this.peek().value.toLowerCase() : ""; }
  private expect(type: string): Token {
    const t = this.next();
    if (t.type !== type) throw new SourceError(`expected ${type}, got '${t.value}'`, t.line);
    return t;
  }
  private string(): string { return this.is("STRING") ? text(this.next()) : ""; }
  private name(): string { return this.is("IDENT") ? this.next().value : this.string(); }
  private sameLine(line: number, ...types: string[]): boolean { return this.is(...types) && this.peek().line === line; }
  private arrowAhead(): boolean {
    let i = 1;
    const line = this.peek().line, here = (t: Token) => t.line === line;
    while (["IDENT", "STRING"].includes(this.peek(i).type) && here(this.peek(i))) i++;
    return this.peek(i).type === "ARROW" && here(this.peek(i));
  }
  private block(item: () => void): void {
    this.expect("LBRACE");
    while (!this.is("RBRACE", "EOF")) {
      const before = this.at;
      item();
      if (this.at === before) this.at++;
    }
    this.expect("RBRACE");
  }
  private skipBlock(): void {
    this.expect("LBRACE");
    for (let depth = 1; depth > 0 && !this.is("EOF"); ) { const t = this.next().type; depth += t === "LBRACE" ? 1 : t === "RBRACE" ? -1 : 0; }
  }
  private skip(where: string): void {
    const t = this.next();
    if (this.is("LBRACE")) this.skipBlock();
    this.ws.warnings.push(`line ${t.line}: skipped '${t.value}' in ${where}`);
  }
  private skipStatement(where: string): void {
    const start = this.peek();
    while (!this.is("EOF")) {
      if (this.is("LBRACE")) { this.skipBlock(); break; }
      if (this.peek().line !== start.line) break;
      this.at++;
    }
    this.ws.warnings.push(`line ${start.line}: skipped '${start.value}' in ${where}`);
  }

  // identifiers
  private lookup(ref: string, scopes = this.scopes, env = this.envKey, fits: (id: string) => boolean = () => true): string {
    if (this.hierarchical && ref)
      for (const key of scopes.length ? [...scopes].reverse() : env ? [env] : []) {
        const hit = this.ids.get(`${key}.${ref}`);
        if (hit !== undefined && fits(hit)) return hit;
      }
    return this.ids.get(ref) ?? ref;
  }
  private plain = (ref: string) => this.ids.get(ref) ?? ref;
  private qualify(alias: string, deployment: boolean): string {
    if (!alias || !this.hierarchical) return alias;
    const scope = this.scopes[this.scopes.length - 1] ?? (deployment ? this.envKey : "");
    return scope ? `${scope}.${alias}` : alias;
  }
  private unique(base: string): string {
    const taken = new Set([...this.taken, ...this.ids.values()]);
    let id = base;
    for (let n = 2; taken.has(id); n++) id = `${base}_${n}`;
    return id;
  }
  private claim(alias: string, name: string): string {
    const base = alias || name.replaceAll(" ", "_").toLowerCase();
    let id = base;
    if (this.taken.has(base)) {
      const scope = this.scopes[this.scopes.length - 1] ?? this.envKey;
      id = this.unique(scope && !base.startsWith(`${scope}.`) ? `${scope}.${base}` : base);
    }
    this.taken.add(id);
    return id;
  }

  // the workspace
  parse(): Workspace {
    const first = this.next();
    if (first.type !== "IDENT" || first.value.toLowerCase() !== "workspace") throw new SourceError("a workspace is expected", first.line);
    if (this.word() === "extends") throw new Unsupported("`workspace extends` names another file, which a page cannot read");
    this.ws.name = this.string();
    this.ws.description = this.string();
    this.block(() => this.workspaceItem());
    const { ws } = this;
    for (const { rel, scopes, env, line } of this.ends) {
      rel.source = this.lookup(rel.source, scopes, env);
      rel.target = this.lookup(rel.target, scopes, env);
      const known = (id: string) => this.taken.has(id);
      for (const end of [rel.source, rel.target]) if (!known(end)) ws.warnings.push(`line ${line}: relationship end '${end}' names no element`);
    }
    if (this.implied) applyImplied(ws);
    this.resolveExpressions();
    ws.views.sort((a, b) => VIEW_ORDER.indexOf(a.type) - VIEW_ORDER.indexOf(b.type));
    return ws;
  }
  private workspaceItem(): void {
    const { ws } = this;
    if (this.is("BANG")) return this.directive("workspace");
    const kw = this.word();
    if (kw === "model") { this.next(); this.block(() => this.modelItem("")); }
    else if (kw === "views") { this.next(); this.block(() => this.viewsItem()); }
    else if (kw === "configuration") { this.next(); if (this.is("LBRACE")) this.skipBlock(); }
    else if (kw === "name") { this.next(); ws.name = this.string() || ws.name; }
    else if (kw === "description") { this.next(); ws.description = this.string() || ws.description; }
    else if (kw === "properties") { this.next(); Object.assign(ws.properties, this.properties()); }
    else this.skip("workspace");
  }
  private directive(scope: string): void {
    this.expect("BANG");
    if (!this.is("IDENT")) return;
    const t = this.next(), kw = t.value.toLowerCase();
    if (kw === "identifiers") {
      const mode = this.sameLine(t.line, "IDENT") ? this.next().value.toLowerCase() : "";
      if (["workspace", "model"].includes(scope) && ["hierarchical", "flat"].includes(mode)) this.hierarchical = mode === "hierarchical";
    } else if (kw === "impliedrelationships") this.implied = (this.sameLine(t.line, "IDENT") ? this.next().value.toLowerCase() : "") === "true";
    else if (["docs", "adrs", "decisions"].includes(kw)) {
      // Documentation is not drawn.
      while (!this.is("LBRACE", "RBRACE", "EOF") && this.peek().line === t.line) this.at++;
      if (this.sameLine(t.line, "LBRACE")) this.skipBlock();
    } else if (["element", "relationship", "elements", "relationships"].includes(kw)) this.extend(kw, t.line);
    else throw new Unsupported(`line ${t.line}: !${t.value} is not read here`);
  }
  /** `!element`, `!relationship` and their bulk forms: one body, read again for each thing it changes. */
  private extend(kw: string, line: number): void {
    const from = this.at, word = Object.fromEntries(Object.entries(KIND).map(([w, k]) => [k, w]));
    while (!this.is("LBRACE", "RBRACE", "EOF") && this.peek().line === line) this.at++;
    const tokens = this.tokens.slice(from, this.at), named = tokens.length ? text(tokens[0]) : "", index = elementIndex(this.ws);
    if (!this.is("LBRACE")) return;
    let elements: Element[] = [], rels: Relationship[] = [];
    if (kw === "element") elements = [index.get(this.lookup(named))?.element].filter((e) => e !== undefined);
    else if (kw === "relationship") rels = [this.aliases.get(named)].filter((r) => r !== undefined);
    else {
      const every = kw === "relationships";
      const terms = parseTerms(tokens).map((t): Term => (every && t.kind === "all" ? { kind: "between", from: "*", to: "*" } : t));
      const found = evaluate(terms, this.ws, this.ws.relationships, this.plain);
      if (every) rels = found.rels;
      else elements = sorted(found.ids).map((id) => index.get(id)?.element).filter((e) => e !== undefined);
    }
    if (!elements.length && !rels.length) { this.ws.warnings.push(`line ${line}: !${kw} matches nothing`); return this.skipBlock(); }
    const body = this.at;
    for (const e of elements) { this.at = body; this.body(e, word[e.type]); }
    for (const r of rels) { this.at = body; this.relationshipBody(r); }
  }

  // elements
  private modelItem(parent: string): void {
    if (this.is("BANG")) return this.directive("model");
    if (!this.is("IDENT")) return this.skip("model");
    if (this.arrowAhead()) return void this.relationship();
    if (this.peek(1).type === "EQUALS") {
      const alias = this.next().value;
      this.next();
      if (this.is("IDENT") && this.arrowAhead()) return void this.aliases.set(alias, this.relationship());
      if (this.word() === "deploymentenvironment") return void this.environments.set(alias, this.environmentBlock(alias));
      return ELEMENTS.includes(this.word()) ? this.element(alias, parent) : this.skipStatement("model");
    }
    const kw = this.word();
    if (ELEMENTS.includes(kw)) this.element("", parent);
    else if (kw === "enterprise") { this.next(); this.ws.enterprise = this.string(); if (this.is("LBRACE")) this.block(() => this.modelItem("")); }
    else if (kw === "group") this.group(parent);
    else if (kw === "deploymentenvironment") this.environmentBlock("");
    else if (kw === "properties") { this.next(); this.properties(); }
    else this.skip("model");
  }
  private group(parent: string): void {
    this.next();
    this.groups.push(this.string());
    if (this.is("LBRACE")) this.block(() => this.modelItem(parent));
    this.groups.pop();
  }
  private environmentBlock(alias: string): string {
    const t = this.next(), name = this.string() || (this.is("IDENT") ? this.next().value : "");
    if (!name) throw new SourceError("deploymentEnvironment requires a name", t.line);
    const before = [this.environment, this.envKey] as const;
    [this.environment, this.envKey] = [name, alias || name.replaceAll(" ", "_")];
    if (this.is("LBRACE")) this.block(() => this.modelItem(""));
    [this.environment, this.envKey] = before;
    return name;
  }
  private node(id: string): DeploymentNode | undefined {
    const e = elementIndex(this.ws).get(id)?.element;
    return e?.type === "deployment" ? (e as DeploymentNode) : undefined;
  }
  private element(written: string, parent: string): void {
    const t = this.next(), kw = t.value.toLowerCase(), alias = this.qualify(written, kw === "deploymentnode");
    if (kw.endsWith("instance")) return this.instance(kw, alias, parent, t.line);
    const name = this.string();
    if (!name) throw new SourceError(`${t.value} requires a name`, t.line);
    // What a custom element shows where the others have their technology.
    const metadata = kw === "element" ? this.string() : undefined;
    const description = this.string();
    const technical = ["container", "component", "deploymentnode", "infrastructurenode"].includes(kw);
    const technology = metadata ?? (technical ? this.string() : undefined), tags = this.string();
    if (kw === "deploymentnode" && this.is("NUMBER", "STRING")) this.next();
    if (kw === "deploymentgroup") { this.deploymentGroups.add(name); if (alias) this.deploymentGroups.add(alias); return; }
    const made: Element = {
      type: KIND[kw], id: this.claim(alias, name), name, description, ...(technology === undefined ? {} : { technology }),
      tags: tags ? tags.split(",").map((x) => x.trim()) : [], properties: {}, perspectives: [],
      group: this.groups.filter(Boolean).join("/"), external: false,
    };
    made.external = ["person", "system"].includes(made.type) && made.tags.includes("External");
    const { ws } = this;
    if (kw === "person") ws.people.push(made);
    else if (kw === "element") ws.custom.push(made);
    else if (kw === "softwaresystem") ws.systems.push(Object.assign(made as System, { containers: [] }));
    else if (kw === "container") {
      const s = ws.systems.find((x) => x.id === parent);
      if (!s) return;
      s.containers.push(Object.assign(made as Container, { components: [] }));
    } else if (kw === "component") {
      const c = ws.systems.flatMap((s) => s.containers).find((x) => x.id === parent);
      if (!c) return;
      c.components.push(made);
    } else {
      const up = this.node(parent);
      if (kw === "infrastructurenode") up?.infrastructure.push(made);
      else (up?.children ?? ws.deployment).push(Object.assign(made as DeploymentNode, { environment: this.environment, infrastructure: [], systems: [], containers: [], children: [] }));
    }
    if (alias) this.ids.set(alias, made.id);
    if (this.is("LBRACE")) this.body(made, kw);
  }
  private instance(kw: string, alias: string, parent: string, line: number): void {
    const ref = this.sameLine(line, "IDENT", "STRING") ? text(this.next()) : "", tags: string[] = [];
    while (this.sameLine(line, "STRING", "IDENT")) {
      const items = list(text(this.next()));
      if (!items.length || !items.every((i) => this.deploymentGroups.has(i))) tags.push(...items);
    }
    const wanted = kw === "containerinstance" ? "container" : "system", index = elementIndex(this.ws);
    const of = this.lookup(ref, this.scopes, this.envKey, (id) => index.get(id)?.element.type === wanted);
    const id = alias ? this.claim(alias, alias) : this.unique(`${of}_instance`);
    this.taken.add(id);
    const made: Instance = { type: "instance", id, of, tags, properties: {}, perspectives: [] };
    this.node(parent)?.[wanted === "container" ? "containers" : "systems"].push(made);
    this.ids.set(alias || id, id);
    if (this.is("LBRACE")) this.body(made, kw);
  }
  private body(element: Body, kind: string): void {
    const groups = this.groups, children = CHILDREN[kind] ?? [];
    this.groups = [];
    this.scopes.push(element.id);
    this.block(() => {
      if (this.is("BANG")) return this.directive("element");
      if (this.is("ARROW") || (this.is("IDENT") && this.arrowAhead())) return void this.relationship(element.id);
      if (this.is("IDENT") && this.peek(1).type === "EQUALS") {
        const alias = this.next().value;
        this.next();
        if (this.is("ARROW") || (this.is("IDENT") && this.arrowAhead())) return void this.aliases.set(alias, this.relationship(element.id));
        return children.includes(this.word()) ? this.element(alias, element.id) : void this.next();
      }
      const kw = this.word();
      if (children.includes(kw)) this.element("", element.id);
      else if (kw === "group") this.group(element.id);
      else if (!this.shared(element, kw)) this.skip(kind);
    });
    this.scopes.pop();
    this.groups = groups;
  }
  /** Keywords every element has. */
  private shared(e: Body, kw: string): boolean {
    if ((kw === "description" && "description" in e) || (kw === "technology" && "technology" in e)) { this.next(); e[kw] = this.string(); }
    else if (kw === "url") { this.next(); this.string(); }
    else if (kw === "tag" || kw === "tags") { const { line } = this.next(); while (this.sameLine(line, "STRING")) e.tags.push(...list(text(this.next()))); }
    else if (kw === "properties") { this.next(); Object.assign(e.properties, this.properties()); }
    else if (kw === "perspectives") { this.next(); this.perspectives(e.perspectives); }
    else if (kw === "healthcheck") { this.next(); while (this.is("STRING", "NUMBER")) this.next(); }
    else return false;
    return true;
  }
  private properties(): Props {
    const found: Props = {}, VALUE = ["STRING", "IDENT", "NUMBER", "COLOR"];
    if (!this.is("LBRACE")) return found;
    const dotted = (line: number) => {
      const parts = [text(this.next())];
      while (this.sameLine(line, "DOT") && ["IDENT", "NUMBER"].includes(this.peek(1).type) && this.peek(1).line === line) { this.next(); parts.push(this.next().value); }
      return parts.join(".");
    };
    this.block(() => {
      if (!this.is(...VALUE)) return;
      const { line } = this.peek(), name = dotted(line);
      found[name] = this.sameLine(line, ...VALUE) ? dotted(line) : "";
      while (this.sameLine(line, ...VALUE, "DOT", "COMMA")) this.next();
    });
    return found;
  }
  private perspectives(into: Perspective[]): void {
    if (!this.is("LBRACE")) return;
    const add = (p: Perspective) => { if (!into.some((x) => x.name === p.name)) into.push(p); };
    this.block(() => {
      if (!this.is("STRING", "IDENT", "NUMBER")) { if (this.is("LBRACE")) this.skipBlock(); return; }
      const { line } = this.peek();
      if (this.word() === "perspective" && this.peek(2).type === "LBRACE" && this.peek(2).line === line) {
        this.next();
        const made: Perspective = { name: text(this.next()), description: "", value: "" };
        this.block(() => {
          const kw = this.word();
          if (kw !== "description" && kw !== "value" && kw !== "url") return this.skipStatement("perspectives");
          const at = this.next().line;
          if (this.sameLine(at, "STRING", "IDENT", "NUMBER")) made[kw] = text(this.next());
        });
        return add(made);
      }
      const values: string[] = [];
      while (this.sameLine(line, "STRING", "IDENT", "NUMBER")) values.push(text(this.next()));
      if (this.sameLine(line, "LBRACE")) return this.skipBlock();
      if (values.length === 2 || values.length === 3) add({ name: values[0], description: values[1], value: values[2] ?? "" });
    });
  }
  private relationship(self?: string): Relationship {
    const line = this.peek().line;
    let source = self ?? "";
    if (this.is("ARROW")) this.next();
    else { source = this.next().value; this.expect("ARROW"); }
    if (!this.is("IDENT")) throw new SourceError(`relationship requires a destination, got '${this.peek().value}'`, this.peek().line);
    let target = this.next().value;
    if (self !== undefined) { if (source.toLowerCase() === "this") source = self; if (target.toLowerCase() === "this") target = self; }
    const rel: Relationship = {
      id: "", source, target, description: this.string(), technology: this.string(), tags: list(this.string()),
      properties: {}, perspectives: [], linked: false,
    };
    if (this.is("LBRACE")) this.relationshipBody(rel);
    this.ends.push({ rel, scopes: [...this.scopes], env: this.envKey, line });
    this.ws.relationships.push(rel);
    return rel;
  }

  private relationshipBody(rel: Relationship): void {
    // Without its own description or technology: those are set on the arrow's line.
    const held: Body = { id: rel.id, tags: rel.tags, properties: rel.properties, perspectives: rel.perspectives };
    this.block(() => {
      const kw = this.word();
      if (!["tag", "tags", "url", "properties", "perspectives"].includes(kw) || !this.shared(held, kw)) this.next();
    });
  }

  // views
  private viewsItem(): void {
    const { ws } = this, kw = this.word();
    if (this.is("BANG")) return this.directive("views");
    if (!kw) return void this.next();
    if (VIEWS[kw]) ws.views.push(this.view(VIEWS[kw]));
    else if (kw === "filtered") ws.views.push(this.filtered());
    else if (kw === "image") {
      this.next();
      const scope = this.is("WILDCARD") ? (this.next(), "") : this.is("IDENT") ? this.plain(this.next().value) : "";
      ws.views.push(newView("image", this.name() || scope || "image", { scope }));
      if (this.is("LBRACE")) this.skipBlock();
    } else if (kw === "styles") this.styles();
    else if (kw === "theme" || kw === "themes") {
      const { line } = this.next();
      while (this.sameLine(line, "STRING", "IDENT")) {
        const t = this.next(), warn = (message: string) => void ws.warnings.push(`line ${t.line}: ${message}`);
        if (t.type === "STRING") { if (text(t)) readTheme(text(t), this.files, ws.theme, warn); }
        else if (t.value.toLowerCase() === "default") readTheme("https://static.structurizr.com/themes/default/theme.json", this.files, ws.theme, warn);
        else warn(`there is no theme called ${t.value}; put a file's name in quotes`);
      }
    } else if (kw === "branding" || kw === "terminology") { this.next(); if (this.is("LBRACE")) this.skipBlock(); }
    else if (kw === "properties") { this.next(); Object.assign(ws.viewProperties, this.properties()); }
    else this.skip("views");
  }
  private view(type: ViewType): View {
    this.next();
    let scope = "", environment = "";
    if (type !== "systemLandscape" && type !== "custom") {
      if (this.is("WILDCARD")) this.next();
      else if (this.is("IDENT")) scope = this.plain(this.next().value);
    }
    if (type === "deployment") {
      if (this.is("STRING")) environment = text(this.next());
      else if (this.is("IDENT")) { const ref = this.next().value; environment = this.environments.get(ref) ?? ref; }
    }
    const key = this.name();
    const view = newView(type, key || scope || environment, { scope, environment, title: this.string(), description: this.string() });
    this.step = 0;
    this.parallel = undefined;
    if (this.is("LBRACE")) this.block(() => this.viewItem(view));
    return view;
  }
  private filtered(): View {
    this.next();
    const base = this.name(), exclude = this.is("IDENT") && this.next().value.toLowerCase() === "exclude";
    const tags = this.is("STRING") ? list(text(this.next())) : this.is("IDENT") ? [this.next().value] : [];
    const key = this.name() || `${base}_${exclude ? "exclude" : "include"}`;
    const view = newView("filtered", key, { base, filterExclude: exclude, filterTags: tags, title: this.string(), description: this.string() });
    if (this.is("LBRACE")) this.skipBlock();
    return view;
  }
  private viewItem(view: View): void {
    if (this.is("BANG")) return this.directive("view");
    if (view.type === "dynamic" && this.is("IDENT") && this.arrowAhead()) {
      const src = this.plain(this.next().value);
      this.expect("ARROW");
      const dst = this.plain(this.expect("IDENT").value), description = this.string();
      this.string();
      if (this.is("LBRACE")) this.skipBlock();
      view.steps.push({ id: `${src}__${dst}`, description, order: String(this.parallel ?? ++this.step) });
      return;
    }
    const kw = this.word(), { line } = this.peek();
    if (kw === "include" || kw === "exclude") return this.select(view, kw === "include");
    if (kw === "autolayout") {
      this.next();
      const number = (otherwise: number) => (this.sameLine(line, "NUMBER") ? Number(this.next().value) : otherwise);
      const direction = this.sameLine(line, "IDENT") ? (DIRECTIONS[this.next().value.toLowerCase()] ?? "TB") : "TB";
      view.layout = { direction, rank: number(100), node: number(50) };
    } else if (kw === "title" || kw === "description") { this.next(); view[kw] = this.string(); }
    else if (kw === "default") this.next();
    else if (kw === "properties") { this.next(); Object.assign(view.properties, this.properties()); }
    else if (kw === "animation") { this.next(); if (this.is("LBRACE")) this.skipBlock(); }
    else if (kw === "parallel" && view.type === "dynamic") {
      this.next();
      if (!this.is("LBRACE")) return;
      this.parallel = ++this.step;
      this.block(() => this.viewItem(view));
      this.parallel = undefined;
    } else if (kw === "papersize") { this.next(); this.value(); }
    else this.skip(`${view.type} view`);
  }
  private select(view: View, include: boolean): void {
    const { line } = this.next(), from = this.at;
    while (!this.is("LBRACE", "RBRACE", "EOF") && this.peek().line === line) this.at++;
    const tokens = this.tokens.slice(from, this.at);
    if (isExpression(tokens)) return void this.pending.push({ view, include, tokens });
    this.at = from;
    while (this.sameLine(line, ...(include ? ["WILDCARD", "IDENT"] : ["IDENT"]))) {
      const t = this.next();
      if (t.type === "WILDCARD") view.includeAll = true;
      else (include ? view.included : view.excluded).push(this.plain(t.value));
    }
  }
  private resolveExpressions(): void {
    const { ws } = this;
    for (const { view, include, tokens } of this.pending) {
      const copies = new Map<Relationship, string>();
      if (view.type === "deployment")
        for (const { source, target, rel } of replicated(ws, view.environment))
          copies.set({ ...rel, source, target, tags: [], linked: true, id: "" }, pair(source, target));
      const { ids, rels } = evaluate(parseTerms(tokens), ws, [...ws.relationships, ...copies.keys()], this.plain);
      const into = include ? view.included : view.excluded;
      for (const id of sorted(ids)) if (!into.includes(id)) into.push(id);
      if (include) continue;
      for (const rel of rels) {
        const copy = copies.get(rel);
        if (copy !== undefined) { view.excludedPairs.push(copy); continue; }
        if (!rel.id) {
          const taken = new Set(ws.relationships.map((r) => r.id));
          let n = 1;
          while (taken.has(String(n))) n++;
          rel.id = String(n);
        }
        view.excludedRelationships.push(rel.id);
      }
    }
  }

  // styles
  private value(): string { return this.is("COLOR", "STRING", "IDENT", "NUMBER") ? text(this.next()) : ""; }
  private styles(): void {
    this.next();
    if (!this.is("LBRACE")) return;
    this.block(() => {
      const kw = this.word();
      if (kw !== "element" && kw !== "relationship") return;
      this.next();
      this.style({ tag: this.string(), properties: {} }, kw === "element", kw === "element" ? this.ws.styles.elements : this.ws.styles.relationships);
    });
  }
  private style(s: Style, element: boolean, into: Style[]): void {
    into.push(s);
    if (!this.is("LBRACE")) return;
    this.block(() => {
      if (!this.is("IDENT")) return;
      const prop = this.next().value.toLowerCase();
      if (prop === "properties" && this.is("LBRACE")) return void Object.assign(s.properties, this.properties());
      if ((prop === "light" || prop === "dark") && this.is("LBRACE")) return this.style({ tag: s.tag, properties: {}, dark: prop === "dark" }, element, into);
      const v = this.value(), low = v.toLowerCase();
      if (["strokewidth", "thickness"].includes(prop) && this.is("DOT")) { this.next(); if (this.is("NUMBER")) this.next(); return; }
      const whole = /^\d+$/.test(v) ? Number(v) : undefined;
      if (prop === "color" || prop === "colour") s.color = v;
      else if (prop === "opacity") s.opacity = whole ?? s.opacity;
      else if (prop === "fontsize") s.fontSize = whole ?? s.fontSize;
      else if (prop === "width") s.width = whole ?? s.width;
      else if (prop === "metadata") s.metadata = low === "true";
      else if (prop === "description") s.description = low === "true";
      else if (element) {
        if (prop === "background") s.background = v;
        else if (prop === "stroke") s.stroke = v;
        else if (prop === "strokewidth") s.strokeWidth = whole ?? s.strokeWidth;
        else if (prop === "shape") s.shape = SHAPES.get(low);
        else if (prop === "border") s.border = BORDERS.get(low);
        else if (prop === "icon") { s.icon = usableIcon(v); s.iconSource = v; }
        else if (prop === "iconposition") s.iconPosition = ICON_POSITIONS.get(low);
        else if (prop === "height") s.height = whole ?? s.height;
      } else if (prop === "thickness") s.thickness = whole ?? s.thickness;
      else if (prop === "dashed") s.dashed = low === "true";
      else if (prop === "style") s.style = LINE_STYLES.get(low);
      else if (prop === "routing") s.routing = ROUTINGS.get(low);
    });
  }
}

export const readDsl = (source: string, files: Files = {}): Workspace => new Parser(source, files).parse();
