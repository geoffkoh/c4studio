/**
 * c4studio in a browser. `mount` draws one block (see `block.ts`) into an element;
 * `run` does so for every `<script type="application/c4studio">` on a page, its
 * files given as `<script type="application/c4studio-file" data-name="path">`.
 */
import type { ElkEngine } from "../../diagram-core/src/layoutElk";
import { renderSvg, type GraphPayload } from "../../diagram-core/src/svg";
import { loadBlock, type ReadFile, type Source } from "./block";
import type { View, Workspace } from "./model";
import { payloadOf, readSource, titleOf, type Files } from "./read";

const loadElk = async (): Promise<ElkEngine> => {
  const ELK = (globalThis as unknown as { ELK?: new () => ElkEngine }).ELK;
  if (!ELK) throw new Error("load elk.bundled.js before drawing");
  return new ELK();
};
export interface Drawing { key: string; title: string; svg: () => Promise<string> }
export interface Drawings { views: Drawing[]; warnings: string[] }
export interface Options {
  /** Gives the files a block names. */
  readFile?: ReadFile;
  /** Lets a reader see and copy the model's text, under the drawing. Off unless asked: a site may not want it shown. */
  showSource?: boolean;
}

const drawings = (ws: Workspace, views: View[]): Drawings => ({
  warnings: ws.warnings,
  views: views.map((view) => {
    const title = titleOf(ws, view);
    return { key: view.key, title, svg: async () => renderSvg(payloadOf(ws, view) as unknown as GraphPayload, { title, padding: 24, loadElk }) };
  }),
});

/** Every view of a source whose files are all at hand. */
export function parse(source: string, files: Files = {}): Drawings {
  const ws = readSource(source, files);
  return drawings(ws, ws.views);
}
/** The views a block asks for; `readFile` gives the files it names. */
export async function load(block: string, options: Options = {}): Promise<Drawings & { source: Source }> {
  const { workspace, views, source } = await loadBlock(block, options.readFile);
  return { ...drawings(workspace, views), source };
}

/** An image, so nothing in a diagram can run as script on the page. */
export function picture(svg: string, alt: string): HTMLImageElement {
  const image = new Image();
  image.alt = alt;
  image.addEventListener("load", () => URL.revokeObjectURL(image.src));
  image.src = URL.createObjectURL(new Blob([svg], { type: "image/svg+xml" }));
  return image;
}

const STYLE = `:host{display:block;font:14px/1.45 system-ui,sans-serif;color:#1f2933}
[role=tablist]{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:8px}
button{font:inherit;color:#1f2933;padding:4px 11px;border:1px solid #c5ccd6;border-radius:6px;background:#fff;cursor:pointer}
button[aria-selected=true]{background:#1f4e8c;border-color:#1f4e8c;color:#fff}button:focus-visible{outline:2px solid #4c8dde;outline-offset:2px}
img{display:block;max-width:100%;box-sizing:border-box;background:#fff;border:1px solid #d9dee5;border-radius:6px}
[role=alert]{margin:0;padding:10px 12px;border:1px solid #e3b7b7;border-radius:6px;background:#fdf3f3;color:#8a1c1c;white-space:pre-wrap;overflow-wrap:anywhere}
details{margin-top:6px}.warnings{color:#7a5200}summary{width:fit-content;cursor:pointer}
.source{position:relative}.source button{position:absolute;right:8px;top:30px}
pre{margin:6px 0 0;padding:10px 12px;max-height:420px;overflow:auto;border:1px solid #d9dee5;border-radius:6px;background:#f7f8fa;color:#1f2933;font:12.5px/1.5 ui-monospace,Menlo,Consolas,monospace;tab-size:4}`;

const make = <K extends keyof HTMLElementTagNameMap>(tag: K, given: Record<string, string>, text = ""): HTMLElementTagNameMap[K] => {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(given)) e.setAttribute(k, v);
  e.textContent = text;
  return e;
};

/** The model's text, closed until asked for, with a button that copies it. */
function sourceOf({ text, path }: Source): HTMLElement {
  const shown = make("details", { class: "source" }), code = make("pre", { tabindex: "0", "aria-label": "Source" }, text);
  const copy = make("button", { type: "button", "aria-live": "polite" }, "Copy");
  copy.onclick = async () => {
    try {
      await navigator.clipboard.writeText(text);
      copy.textContent = "Copied";
    } catch {
      // No clipboard on a page without https, or in a frame not allowed one: leave it selected instead.
      code.focus();
      getSelection()?.selectAllChildren(code);
      copy.textContent = "Selected";
    }
    setTimeout(() => { copy.textContent = "Copy"; }, 2000);
  };
  shown.append(make("summary", {}, path ? `View source: ${path}` : "View source"), code, copy);
  return shown;
}

/** Draws a block: a picture for one view, tabs for several, or a message. Resolves once the first is shown. */
export async function mount(element: HTMLElement, block: string, options: Options = {}): Promise<void> {
  // Its own element, as not every one can hold a shadow root; the page's styles stay out of it.
  const host = make("div", {}), root = host.attachShadow({ mode: "open" }), body = make("div", {});
  element.replaceChildren(host);
  root.replaceChildren(make("style", {}, STYLE), body);
  delete element.dataset.failed;
  const fail = (error: unknown) => {
    element.dataset.failed = "";
    return make("p", { role: "alert" }, `c4studio: ${error instanceof Error ? error.message : String(error)}`);
  };
  let found: Awaited<ReturnType<typeof load>>;
  try { found = await load(block, options); } catch (error) { return body.replaceChildren(fail(error)); }

  const { views, warnings, source } = found, panel = make("div", views.length > 1 ? { role: "tabpanel" } : {}), images = new Map<string, HTMLElement>();
  const tabs = views.map((v) => make("button", { role: "tab", type: "button" }, v.title));
  let turn = 0;
  const show = async (i: number): Promise<void> => {
    const mine = ++turn, view = views[i];
    tabs.forEach((t, n) => { t.setAttribute("aria-selected", String(n === i)); t.tabIndex = n === i ? 0 : -1; });
    if (!images.has(view.key)) {
      try {
        const image = picture(await view.svg(), view.title);
        await image.decode();
        images.set(view.key, image);
      } catch (error) { images.set(view.key, fail(error)); }
    }
    if (mine !== turn) return;
    panel.replaceChildren(images.get(view.key)!);
    element.dataset.view = view.key;
  };
  tabs.forEach((t, i) => {
    t.onclick = () => void show(i);
    t.onkeydown = (e) => {
      const to = ({ ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: tabs.length - 1 } as Record<string, number>)[e.key];
      if (to === undefined) return;
      e.preventDefault();
      const next = (to + tabs.length) % tabs.length;
      tabs[next].focus();
      void show(next);
    };
  });
  if (views.length > 1) { const list = make("div", { role: "tablist", "aria-label": "Views" }); list.append(...tabs); body.append(list); }
  body.append(panel);
  if (warnings.length) {
    const more = make("details", { class: "warnings" });
    more.append(make("summary", {}, `${warnings.length} warning${warnings.length > 1 ? "s" : ""}`), ...warnings.map((w) => make("div", {}, w)));
    body.append(more);
  }
  if (options.showSource) body.append(sourceOf(source));
  await show(0);
}

/** Draws every block on the page that is not drawn yet. */
export async function run(): Promise<void> {
  const files: Files = Object.create(null);
  for (const f of document.querySelectorAll<HTMLElement>('script[type="application/c4studio-file"]')) files[f.dataset.name ?? ""] = f.textContent ?? "";
  const top = document.body.firstChild;
  for (const source of document.querySelectorAll<HTMLElement>('script[type="application/c4studio"]')) {
    if ("drawn" in source.dataset) continue;
    source.dataset.drawn = "";
    const figure = document.createElement("figure"), view = source.dataset.view;
    // Scripts before any content are in the head, where nothing shows.
    if (source.closest("head")) document.body.insertBefore(figure, top);
    else source.after(figure);
    // `data-view` does what the header's `view` does, for a block with no header.
    const text = source.textContent ?? "", headed = /^\s*---/.test(text);
    await mount(figure, view && !headed ? `---\nview: ${view}\n---\n${text}` : text, { readFile: (path) => files[path], showSource: "showSource" in source.dataset });
  }
  document.documentElement.dataset.c4studio = "done";
}
// A script loaded late, by `async` or by another script, has missed the event.
if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", () => void run());
else void run();
