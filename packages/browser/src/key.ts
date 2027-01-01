/** The "cues" key and `c4studio.highlight`: `_cue_entries` in `view_graph.py`, and `graph/highlight.py`. */
import { deploymentNodes, type Style, type Workspace } from "./model";
import { applyStyle, ELEMENT_STYLE, RELATIONSHIP_STYLE } from "./notation";

type Data = Record<string, any>;
interface Graph { nodes: { id: string; parentId?: string; data: Data }[]; edges: { source: string; target: string; data: Data }[]; legend: Data[] }
const given = (o: Data): Data => Object.fromEntries(Object.entries(o).filter(([, v]) => v !== undefined && v !== ""));

export function cueRows(elementStyles: Style[], lineStyles: Style[], data: Graph, hidden: string[], canon: (v: unknown) => string): Data[] {
  const used = (items: { data: Data }[]) => new Set(items.flatMap((i) => i.data.matchedStyles ?? []));
  const collect = (styles: Style[], tags: Set<string>, row: (s: Style) => void) => styles.filter((s) => !s.dark && tags.has(s.tag)).forEach(row);
  const elements = new Map<string, Data>(), lines = new Map<string, Data>();
  const rowOf = (into: Map<string, Data>, tag: string) => { if (!into.has(tag)) into.set(tag, {}); return into.get(tag)!; };
  collect(elementStyles, used(data.nodes), (s) => {
    const row = rowOf(elements, s.tag);
    Object.assign(row, given({
      label: s.properties["c4studio.legend"], colour: s.background, textColour: s.color, stroke: s.stroke, border: s.border,
      strokeWidth: s.strokeWidth, opacity: s.opacity, shape: s.shape,
    }));
    applyStyle(row, ELEMENT_STYLE, s.properties, { strokeWidth: s.strokeWidth, shape: s.shape });
  });
  collect(lineStyles, used(data.edges), (s) => {
    const row = rowOf(lines, s.tag);
    const lineStyle = s.style ? s.style.toLowerCase() : s.dashed === undefined ? undefined : s.dashed ? "dashed" : "solid";
    Object.assign(row, given({ label: s.properties["c4studio.legend"], colour: s.color, lineStyle, thickness: s.thickness, opacity: s.opacity }));
    applyStyle(row, RELATIONSHIP_STYLE, s.properties, { thickness: s.thickness });
  });
  const signs: Data[] = [];
  for (const found of [elements, lines]) for (const [tag, row] of [...found]) {
    const { notation, ...rest } = row, { glyph, ...words } = notation ?? {};
    const sign = Object.fromEntries(Object.entries(glyph ?? {}).filter(([, n]) => !hidden.includes(n as string)));
    const left: Data = Object.keys(words).length ? { ...rest, notation: words } : rest, signed = Object.keys(sign).length > 0;
    found.set(tag, left);
    if (Object.keys(left).every((k) => k === "label") && glyph !== undefined) {
      if (signed && found === elements) { found.set(tag, { ...row, notation: { glyph: sign } }); continue; }
      found.delete(tag);
    }
    if (signed && row.label) signs.push({ kind: "element", cue: true, label: row.label, notation: { glyph: sign } });
  }
  const rows = [
    ...[...elements].filter(([, r]) => r.label).map(([tag, r]) =>
      ({ kind: "element", cue: true, ...(/^(Boundary|Group)(:|$)/.test(tag) ? { shape: "Boundary", stroke: "#90a4ae" } : {}), ...r })),
    ...[...lines.values()].filter((r) => r.label).map((r) =>
      ({ kind: "relationship", lineStyle: "solid", thickness: 1.5, ...r, notation: { arrowhead: "none", ...r.notation } })),
    ...signs,
  ];
  // Rows with one caption are one row, showing every rule's swatch.
  const merged = new Map<string, Data>();
  for (const row of rows as Data[]) {
    const first = merged.get(row.label);
    if (!first) { merged.set(row.label, row); continue; }
    const { label: _, ...swatch } = row, { label: __, also = [], ...shown } = first;
    if (![shown, ...also].some((s) => canon(s) === canon(swatch))) first.also = [...also, swatch];
  }
  return [...merged.values()];
}

export function highlight(ws: Workspace, data: Graph, terms: string[]): void {
  const of = new Map(deploymentNodes(ws).flatMap((n) => [...n.systems, ...n.containers].map((i) => [i.id, i.of] as const)));
  const split = (term: string) => { const at = term.indexOf(":"); return at < 0 ? [term, ""] : [term.slice(0, at).trim(), term.slice(at + 1).trim()]; };
  const names = (term: string, id: string, d: Data): boolean => {
    const [by, name] = split(term);
    if (by === "tag" && name) return (d.tags ?? []).includes(name);
    if (by === "group" && name) return d.groupPath !== undefined && [d.groupPath, d.label].includes(name);
    return d.groupPath === undefined && [id, of.get(id), d.label].includes(term);
  };
  const lit = new Set<string>();
  for (const n of data.nodes) if (terms.some((t) => names(t, n.id, n.data)) || (n.parentId !== undefined && lit.has(n.parentId))) lit.add(n.id);
  const lines = new Set(data.edges.filter((e) =>
    terms.some((t) => { const [by, name] = split(t); return by === "tag" && !!name && (e.data.tags ?? []).includes(name); }) || (lit.has(e.source) && lit.has(e.target))));
  const kept = new Set([...lit, ...[...lines].flatMap((e) => [e.source, e.target])]);
  if (!kept.size) return;
  const faded = [...data.nodes.filter((n) => !kept.has(n.id)), ...data.edges.filter((e) => !lines.has(e))];
  for (const item of faded) item.data.muted = true;
  if (faded.length) data.legend = [...data.legend, { kind: "element", label: "Not highlighted", colour: "#d7dce1", shape: "RoundedBox", border: "" }];
}
