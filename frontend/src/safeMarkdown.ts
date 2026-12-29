import { Marked } from "marked";

import { iconFileUrl } from "./api";

/**
 * Markdown from a workspace, as HTML that is safe to put in the page.
 *
 * A workspace may have been cloned from anywhere, and this page can call
 * the API that writes files, so nothing in it may become script: raw HTML
 * is shown as text, and a link or image may only use the schemes the
 * published site allows (`c4studio/markdown.py`, PP-204).
 */

/** A URL that names its scheme. One without is relative, and safe. */
const SCHEME = /^([A-Za-z][A-Za-z0-9+.-]*):/;
const LINK_SCHEMES = new Set(["http", "https", "mailto"]);
const IMAGE_SCHEMES = new Set(["http", "https"]);

export function safeUrl(url: string, image = false): boolean {
  // Browsers drop control characters and leading spaces before reading the
  // scheme, so a tab inside "javascript:" would otherwise hide it.
  // eslint-disable-next-line no-control-regex
  const plain = url.replace(/[\u0000- ]/g, "");
  const scheme = SCHEME.exec(plain);
  if (!scheme) return true;
  if ((image ? IMAGE_SCHEMES : LINK_SCHEMES).has(scheme[1].toLowerCase())) return true;
  return image && plain.toLowerCase().startsWith("data:image/");
}

function escapeHtml(text: string): string {
  return text
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

const markdown = new Marked({
  renderer: {
    // A comment is a note to whoever edits the file (MADR's templates are
    // full of them), not something to show the reader.
    html: ({ text }) => escapeHtml(text.replace(/<!--[\s\S]*?-->/g, "")),
    // A link opens in a new tab: followed in place, it would navigate away
    // from the Studio. One within the page stays in it.
    link(token) {
      const text = this.parser.parseInline(token.tokens);
      if (!safeUrl(token.href)) return text;
      const target = token.href.startsWith("#") ? "" : ' target="_blank" rel="noreferrer"';
      return `<a href="${escapeHtml(token.href)}"${target}>${text}</a>`;
    },
    // `false` hands a safe image to marked's own renderer.
    image: ({ href, text }) => (safeUrl(href, true) ? false : escapeHtml(text)),
  },
});

/** An image shown by its path from `folder`, as the server serves it. A web
    address, or a path from nowhere known, is left as written. */
export function imageUrl(href: string, folder: string): string {
  if (!folder || SCHEME.test(href) || /^[/#]/.test(href)) return href;
  let path = href.replace(/[?#].*$/, "");
  try {
    path = decodeURIComponent(path);
  } catch {
    // Not encoded: a name with a "%" in it.
  }
  return iconFileUrl(`${folder}/${path}`);
}

/** Render workspace Markdown to HTML that is safe to insert. `folder` is
    where it was read from, for the images it shows. */
export function renderMarkdown(content: string, folder = ""): string {
  return markdown.parse(content, {
    async: false,
    walkTokens: (token) => {
      if (token.type === "image") token.href = imageUrl(token.href, folder);
    },
  });
}
