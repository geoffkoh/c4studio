/**
 * c4studio's site viewer (PP-314): loaded by every page of a site whose
 * template says `interactive: true`, after `model.js`.
 *
 * Progressive: every page works without it, every box is still a link.
 * The viewer adds zoom and pan, a details drawer, the capability lens,
 * playback for dynamic views, moving data flows and search. It loads
 * nothing and calls nothing: the site is self-contained, and the viewer
 * works from a `file://` page.
 */

import "./viewer.css";

import { DiagramViewer } from "./diagram";
import { Drawer } from "./drawer";
import { SiteIndex, type SiteData } from "./model";
import { Search } from "./search";

// Read now: `currentScript` is only set while the script first runs.
const script = document.currentScript as HTMLScriptElement | null;

function start(): void {
  const data = (window as unknown as { C4STUDIO_SITE?: SiteData }).C4STUDIO_SITE;
  if (!data || !script?.src) return;
  // The script is `assets/viewer.js`: the site's top folder is one up.
  const root = new URL("../", script.src);
  const site = new SiteIndex(data, root, new URL(window.location.href));
  document.documentElement.classList.add("c4v");

  const drawer = new Drawer(site);
  const diagrams: DiagramViewer[] = [];
  for (const container of document.querySelectorAll<HTMLElement>("main .diagram")) {
    const svg = container.querySelector<SVGSVGElement>(":scope > svg");
    if (svg?.querySelector("g.c4-node, g.c4-boundary")) {
      const viewer = new DiagramViewer(container, svg, site, drawer);
      diagrams.push(viewer);
      // A capability page's diagram opens lit for its capability.
      const capability = container.dataset.c4Capability;
      if (capability && site.capability(capability)) {
        viewer.setLens({ mode: "highlight", key: capability });
      }
    }
  }
  new Search(site, diagrams);

  // `#select=<id>` opens the page with that box selected: search links an
  // element with no page of its own to a view that draws it.
  const wanted = new URLSearchParams(window.location.hash.slice(1)).get("select");
  if (wanted) diagrams.find((d) => d.has(wanted))?.reveal(wanted);
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", start);
} else {
  start();
}
