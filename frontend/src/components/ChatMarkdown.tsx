import { Fragment, type ReactNode } from "react";

/**
 * The assistant's replies, as React elements (PP-301).
 *
 * A reply comes from a model reading the person's files, so it is never
 * given to the DOM as HTML: `marked` would pass raw HTML through, and a
 * reply could then carry markup or script. This handles the small subset
 * the assistant is told to use — paragraphs, `-`/`*`/`1.` lists, fenced
 * code blocks, `inline code` and **bold** — and shows anything else as
 * the text it is.
 */
export function ChatMarkdown({ text }: { text: string }) {
  return <>{blocks(text)}</>;
}

function blocks(text: string): ReactNode[] {
  const lines = text.replace(/\r\n/g, "\n").split("\n");
  const out: ReactNode[] = [];
  let i = 0;
  while (i < lines.length) {
    const line = lines[i];
    const fence = /^\s*```/.exec(line);
    if (fence) {
      const body: string[] = [];
      i++;
      while (i < lines.length && !/^\s*```\s*$/.test(lines[i])) body.push(lines[i++]);
      i++; // the closing fence, or the end of an unterminated block
      out.push(
        <pre key={out.length} className="chat-md__code">
          <code>{body.join("\n")}</code>
        </pre>,
      );
      continue;
    }
    if (!line.trim()) {
      i++;
      continue;
    }
    const bullet = /^\s*(?:[-*]|\d+[.)])\s+/;
    if (bullet.test(line)) {
      const ordered = /^\s*\d/.test(line);
      const items: string[] = [];
      while (i < lines.length && lines[i].trim()) {
        if (bullet.test(lines[i])) items.push(lines[i].replace(bullet, ""));
        else items[items.length - 1] += ` ${lines[i].trim()}`;
        i++;
      }
      const List = ordered ? "ol" : "ul";
      out.push(
        <List key={out.length} className="chat-md__list">
          {items.map((item, n) => (
            <li key={n}>{inline(item)}</li>
          ))}
        </List>,
      );
      continue;
    }
    const para: string[] = [];
    while (
      i < lines.length &&
      lines[i].trim() &&
      !/^\s*```/.test(lines[i]) &&
      !bullet.test(lines[i])
    ) {
      para.push(lines[i++].trim());
    }
    out.push(
      <p key={out.length} className="chat-md__p">
        {inline(para.join(" "))}
      </p>,
    );
  }
  return out;
}

/** `code` and **bold**, everything else as text. */
function inline(text: string): ReactNode[] {
  const parts = text.split(/(`[^`]+`|\*\*[^*]+\*\*)/g);
  return parts.map((part, n) => {
    if (part.startsWith("`") && part.endsWith("`") && part.length > 1) {
      return <code key={n}>{part.slice(1, -1)}</code>;
    }
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
      return <strong key={n}>{part.slice(2, -2)}</strong>;
    }
    return <Fragment key={n}>{part}</Fragment>;
  });
}
