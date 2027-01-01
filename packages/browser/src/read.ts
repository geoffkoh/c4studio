/** Either language, told apart by its text, as views ready to draw. */
import { readCalm } from "./calm";
import { readDsl } from "./dsl";
import { shownTitle, viewPayload } from "./graph";
import { SourceError, Unsupported, type Files, type View, type Workspace } from "./model";
export { loadBlock, parseBlock } from "./block";
export { SourceError, Unsupported } from "./model";
export type { Files } from "./model";

export function readSource(source: string, files: Files = {}, name?: string): Workspace {
  if (!source.trimStart().startsWith("{")) return readDsl(source, files);
  let data: any;
  try { data = JSON.parse(source); } catch { data = {}; }
  if (data?.workspace || data?.model || data?.views) throw new Unsupported("this is Structurizr JSON; give the DSL or a CALM architecture");
  if (Object.keys(data ?? {}).length && !("nodes" in data) && !("relationships" in data))
    throw new SourceError("neither Structurizr DSL nor a CALM architecture: it has no `nodes`");
  return readCalm(source, files, name);
}
export const titleOf = (ws: Workspace, view: View): string => shownTitle(ws, view) || view.key;
export const payloadOf = viewPayload;
