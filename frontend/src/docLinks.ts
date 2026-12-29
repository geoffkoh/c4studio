/**
 * Where a link in a document leads within the workspace's own documents
 * (PP-420): another Markdown file, or a decision by its number (`#3`, as
 * the server writes a link from one record to another).
 */

interface Doc {
  id?: string;
  folder?: string;
  filename?: string;
}

/** `path` from `folder`, its `.` and `..` steps taken. */
export function joinPath(folder: string, path: string): string {
  const steps: string[] = [];
  for (const step of `${folder}/${path}`.split("/")) {
    if (step === "" || step === ".") continue;
    if (step === ".." && steps.length && steps[steps.length - 1] !== "..") steps.pop();
    else steps.push(step);
  }
  return steps.join("/");
}

function decoded(text: string): string {
  try {
    return decodeURIComponent(text);
  } catch {
    return text; // a name with a "%" in it
  }
}

/** The place in `lists` of the document `href` names from `from`. */
export function findDoc<K extends string>(
  href: string,
  from: Doc,
  lists: Record<K, readonly Doc[]>,
): { kind: K; index: number } | undefined {
  const record = href.startsWith("#") && from.id !== undefined ? decoded(href.slice(1)) : undefined;
  const path = href.replace(/[?#].*$/, "");
  if (record === undefined && (!from.folder || !/\.(md|markdown)$/i.test(path) || /^([a-z][a-z0-9+.-]*:|\/)/i.test(path))) {
    return undefined;
  }
  const wanted = record === undefined ? joinPath(from.folder ?? "", decoded(path)) : "";
  for (const kind of Object.keys(lists) as K[]) {
    const index = lists[kind].findIndex((doc) =>
      record !== undefined
        ? doc.id === record
        : !!doc.folder && !!doc.filename && joinPath(doc.folder, doc.filename) === wanted,
    );
    if (index >= 0) return { kind, index };
  }
  return undefined;
}
