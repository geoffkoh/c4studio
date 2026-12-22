import { readFileSync } from "node:fs";
import { join } from "node:path";

import { expect, test } from "@playwright/test";

import {
  analyse,
  contextAt,
  definitionOf,
  idAt,
  objectKind,
  offersAt,
  releaseOf,
  renameEdits,
  tokenise,
  VOCABULARY,
  type TextEdit,
} from "../frontend/src/calmEdit";

/**
 * Editing help for CALM (PP-323), as pure functions: no page. The real
 * FINOS sample carries every relationship type and five flows.
 */
const SAMPLE = readFileSync(
  join(__dirname, "../samples/calm/finos/calm-architecture/calm-3.json"),
  "utf-8",
);

/** The text with `|` marking the cursor, and the cursor's offset. */
function at(marked: string): [string, number] {
  const pos = marked.indexOf("|");
  return [marked.slice(0, pos) + marked.slice(pos + 1), pos];
}

function apply(text: string, edits: TextEdit[]): string {
  let out = text;
  for (const edit of [...edits].sort((a, b) => b.from - a.from)) {
    out = out.slice(0, edit.from) + edit.insert + out.slice(edit.to);
  }
  return out;
}

const labels = (text: string, pos: number, explicit = false) =>
  (offersAt(text, pos, explicit) ?? []).map((o) => o.label);

test.describe("reading the document", () => {
  test("an unterminated string ends at its line, and the rest still reads", () => {
    const tokens = tokenise('{"a": "unfinished\n, "b": 1}');
    expect(tokens.map((t) => t.type)).toEqual(["{", "string", ":", "string", ",", "string", ":", "number", "}"]);
    expect(tokens[3].closed).toBe(false);
    expect(tokens[3].value).toBe("unfinished");
  });

  test("every id in the sample is found, with what refers to it", () => {
    const analysis = analyse(SAMPLE);
    expect(analysis.isCalm).toBe(true);
    expect(analysis.release).toBe("1.2");
    const nodes = analysis.definitions.filter((d) => d.kind === "node").map((d) => d.id);
    expect(nodes).toEqual([
      "calm-user",
      "calm-cli",
      "calm-vscode",
      "calm-studio",
      "calm-server",
      "calm-hub",
      "calm-hub-ui",
      "mongodb",
      "calm-hub-system",
      "vscode",
    ]);
    const refsTo = (kind: string, id: string) =>
      analysis.references.filter((r) => r.kind === kind && r.id === id).length;
    // An actor five times; a connects destination twice and a composition member once.
    expect(refsTo("node", "calm-user")).toBe(5);
    expect(refsTo("node", "calm-hub")).toBeGreaterThanOrEqual(3);
    expect(refsTo("interface", "calm-hub-rest-api")).toBeGreaterThanOrEqual(2);
    expect(refsTo("node", "vscode")).toBe(1);
    // Flows name relationships.
    expect(refsTo("relationship", "cli-to-hub")).toBeGreaterThanOrEqual(1);
    // Every reference names something defined.
    for (const ref of analysis.references) {
      expect(definitionOf(analysis, ref.kind, ref.id), `${ref.kind} ${ref.id}`).not.toBeNull();
    }
    expect(analysis.definitions.find((d) => d.id === "mongodb")?.nodeType).toBe("database");
  });

  test("the release comes from $schema, 1.4 when it names none", () => {
    expect(releaseOf("https://calm.finos.org/release/1.0/meta/calm.json")).toBe("1.0");
    expect(releaseOf("https://calm.finos.org/release/9.9/meta/calm.json")).toBe("1.4");
    expect(releaseOf(undefined)).toBe("1.4");
  });

  test("JSON that is not CALM is left alone", () => {
    const [text, pos] = at('{"rules": [{"|"}]}');
    expect(offersAt(text, pos)).toBeNull();
  });
});

test.describe("where the cursor is", () => {
  test("a key in a node, with the node's other keys known, before and after", () => {
    const [text, pos] = at('{"nodes": [{"unique-id": "a", "|", "name": "A"}]}');
    const context = contextAt(text, pos)!;
    expect(context.role).toBe("key");
    expect(objectKind(context.path)).toBe("node");
    expect(context.siblings).toEqual(["unique-id", "name"]);
  });

  test("objects deep in a relationship and a flow", () => {
    const deep = (marked: string) => {
      const [text, pos] = at(marked);
      return objectKind(contextAt(text, pos)!.path);
    };
    expect(deep('{"relationships": [{"relationship-type": {"connects": {"source": {"|"}}}}]}')).toBe(
      "node-interface",
    );
    expect(deep('{"flows": [{"transitions": [{"|"}]}]}')).toBe("transition");
    expect(deep('{"nodes": [{"controls": {"security": {"|"}}}]}')).toBe("control");
    expect(deep('{"controls": {"c": {"requirements": [{"|"}]}}}')).toBe("control-detail");
  });
});

test.describe("completion", () => {
  test("a node's keys, leaving out those it has, required ones marked", () => {
    const [text, pos] = at('{"nodes": [{"unique-id": "a", "|"}]}');
    const offers = offersAt(text, pos)!;
    const keys = offers.map((o) => o.label);
    expect(keys).toContain("node-type");
    expect(keys).toContain("interfaces");
    expect(keys).not.toContain("unique-id");
    expect(offers.find((o) => o.label === "name")?.detail).toBe("node, required");
    // Typing inside the quotes: the offer closes the string and adds the colon.
    const nodeType = offers.find((o) => o.label === "node-type")!;
    expect(apply(text, [{ from: nodeType.from, to: nodeType.replaceTo, insert: nodeType.apply }])).toBe(
      '{"nodes": [{"unique-id": "a", "node-type": }]}',
    );
  });

  test("protocol is offered up to 1.3 and not in 1.4", () => {
    const doc = (release: string) =>
      at(
        `{"$schema": "https://calm.finos.org/release/${release}/meta/calm.json", "relationships": [{"|"}]}`,
      );
    expect(labels(...doc("1.3"))).toContain("protocol");
    expect(labels(...doc("1.4"))).not.toContain("protocol");
    expect(VOCABULARY["1.0"].objects.transition).toContain("required");
    expect(VOCABULARY["1.4"].objects.transition).not.toContain("required");
  });

  test("node types, and directions, as values", () => {
    const [text, pos] = at('{"nodes": [{"node-type": "|"}]}');
    expect(labels(text, pos)).toEqual(expect.arrayContaining(["service", "database", "actor"]));
    const [flow, fpos] = at('{"nodes": [], "flows": [{"transitions": [{"direction": "|"}]}]}');
    expect(labels(flow, fpos)).toEqual(["source-to-destination", "destination-to-source"]);
  });

  test("ids where an id is expected: nodes, interfaces' owners, relationships", () => {
    const withCursor = (find: string, replace: string) => {
      const marked = SAMPLE.replace(find, replace);
      expect(marked).not.toBe(SAMPLE);
      return at(marked);
    };
    const actor = withCursor('"actor": "calm-user"', '"actor": "|"');
    expect(labels(...actor)).toContain("mongodb");
    expect(labels(...actor)).not.toContain("cli-to-hub");
    const step = withCursor('"relationship-unique-id": "cli-to-hub"', '"relationship-unique-id": "|"');
    expect(labels(...step)).toContain("hub-to-db");
    expect(labels(...step)).not.toContain("mongodb");
    const member = withCursor('"calm-vscode"\n', '"|"\n');
    expect(labels(...member)).toContain("calm-vscode");
  });

  test("snippets for a new node, relationship, flow and step", () => {
    const [nodes, npos] = at('{"nodes": [|]}');
    expect(labels(nodes, npos)).toEqual(["node"]);
    const [rels, rpos] = at('{"nodes": [{"unique-id": "x"}], "relationships": [|]}');
    const offers = offersAt(rels, rpos)!;
    expect(offers.map((o) => o.label)).toEqual(["connects", "interacts", "deployed-in", "composed-of"]);
    expect(offers[0].snippet).toContain('"node": "${x}"');
    const [steps, spos] = at('{"nodes": [], "flows": [{"transitions": [|]}]}');
    expect(labels(steps, spos)).toEqual(["transition"]);
  });

  test("punctuation outside a string offers nothing unless asked", () => {
    const [text, pos] = at('{"nodes": [{"unique-id": "a", |}]}');
    expect(offersAt(text, pos)).toBeNull();
    expect(labels(text, pos, true)).toContain("name");
  });
});

test.describe("go to definition and rename", () => {
  test("a reference leads to its definition", () => {
    const analysis = analyse(SAMPLE);
    const use = SAMPLE.indexOf('"actor": "calm-user"') + '"actor": "'.length + 2;
    const id = idAt(analysis, use)!;
    expect(id).toMatchObject({ kind: "node", id: "calm-user", isDefinition: false });
    const def = definitionOf(analysis, id.kind, id.id)!;
    expect(SAMPLE.slice(def.token.from - 13, def.token.to)).toBe('"unique-id": "calm-user"');
  });

  test("renaming a node changes its id and every reference, and nothing else", () => {
    const analysis = analyse(SAMPLE);
    const result = renameEdits(analysis, "node", "calm-hub", "hub");
    expect("edits" in result).toBe(true);
    if (!("edits" in result)) return;
    const renamed = apply(SAMPLE, result.edits);
    const before = JSON.parse(SAMPLE);
    const after = JSON.parse(renamed);
    expect(after.nodes.map((n: { "unique-id": string }) => n["unique-id"])).toContain("hub");
    // Formatting untouched: only the id's characters changed, line by line.
    expect(renamed.split("\n").length).toBe(SAMPLE.split("\n").length);
    const again = analyse(renamed);
    expect(again.references.filter((r) => r.id === "calm-hub")).toHaveLength(0);
    expect(again.references.filter((r) => r.kind === "node" && r.id === "hub").length).toBe(
      analysis.references.filter((r) => r.kind === "node" && r.id === "calm-hub").length,
    );
    // A node and a relationship may share an id; only the node's uses move.
    expect(JSON.stringify(after.flows)).toBe(JSON.stringify(before.flows));
    // The ids that merely start the same are left alone.
    expect(after.nodes.map((n: { "unique-id": string }) => n["unique-id"])).toContain("calm-hub-ui");
  });

  test("a rename onto an existing id, or to nothing, is refused", () => {
    const analysis = analyse(SAMPLE);
    expect(renameEdits(analysis, "node", "calm-hub", "mongodb")).toEqual({
      error: 'There is already a node called "mongodb"',
    });
    expect(renameEdits(analysis, "node", "calm-hub", "  ")).toHaveProperty("error");
    expect(renameEdits(analysis, "node", "calm-hub", 'a"b')).toHaveProperty("error");
  });
});
