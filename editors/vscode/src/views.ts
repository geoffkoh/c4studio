import { execFile } from "node:child_process";
import * as vscode from "vscode";

const LIST_TIMEOUT_MS = 30_000;
const MAX_JSON_BYTES = 4 * 1024 * 1024;

/** One entry of `c4 list-views --json`, which is `GET /api/views`'s shape. */
export interface ViewEntry {
  key: string;
  type: string;
  title: string;
  element_id: string;
  supported: boolean;
  default: boolean;
}

export interface ViewList {
  views: ViewEntry[];
  /** Why the list could not be read, in the CLI's own words. */
  error?: string;
}

/**
 * List the views in `file`, default first.
 *
 * Reads `c4 list-views --json` rather than parsing the table, and the CLI
 * shares its implementation with the web app's `/api/views`
 * (`webapp/graph.py: views_index`) so the picker cannot disagree with
 * Studio about which view is the default.
 *
 * A failure is reported, not turned into an empty list: "this workspace
 * defines no views" is a wrong answer to a file that does not parse, or to
 * a c4studio too old for `--json`.
 */
export function listViews(
  command: string[],
  file: string,
  cwd: string,
  output: vscode.OutputChannel,
): Promise<ViewList> {
  return new Promise((resolve) => {
    const args = [...command.slice(1), "list-views", file, "--json"];
    execFile(
      command[0],
      args,
      { cwd, timeout: LIST_TIMEOUT_MS, maxBuffer: MAX_JSON_BYTES },
      (error, stdout, stderr) => {
        if (error) {
          const detail = stderr.trim() || error.message;
          output.appendLine(`[views] ${detail}`);
          resolve({ views: [], error: detail });
          return;
        }
        try {
          const parsed: unknown = JSON.parse(stdout);
          if (!Array.isArray(parsed)) throw new Error("expected a list of views");
          resolve({ views: parsed as ViewEntry[] });
        } catch (parseError) {
          const detail = `c4 list-views gave an unreadable answer: ${String(parseError)}`;
          output.appendLine(`[views] ${detail}`);
          resolve({ views: [], error: detail });
        }
      },
    );
  });
}

/**
 * The perspective names used anywhere in `file`, sorted.
 *
 * `c4 list-perspectives --json` reads the same set `c4 render
 * --perspective` accepts, so the picker cannot offer a name the render
 * would refuse. An older c4studio has no such command and fails; an
 * empty list then simply means "no perspectives to offer", which is also
 * the honest answer for a model that has none.
 */
export function listPerspectives(
  command: string[],
  file: string,
  cwd: string,
  output: vscode.OutputChannel,
): Promise<string[]> {
  return new Promise((resolve) => {
    const args = [...command.slice(1), "list-perspectives", file, "--json"];
    execFile(
      command[0],
      args,
      { cwd, timeout: LIST_TIMEOUT_MS, maxBuffer: MAX_JSON_BYTES },
      (error, stdout, stderr) => {
        if (error) {
          output.appendLine(`[perspectives] ${stderr.trim() || error.message}`);
          resolve([]);
          return;
        }
        try {
          const parsed: unknown = JSON.parse(stdout);
          resolve(
            Array.isArray(parsed)
              ? parsed.filter((name): name is string => typeof name === "string")
              : [],
          );
        } catch (parseError) {
          output.appendLine(`[perspectives] unparseable: ${String(parseError)}`);
          resolve([]);
        }
      },
    );
  });
}

/**
 * The view to open when the user has not chosen one.
 *
 * `views_index` already sorts the DSL's `default` view first, so this is
 * mostly "the first renderable one" — but it skips `image` and `custom`
 * views, which are listed with `supported: false` precisely so a caller
 * does not open a panel that can only be empty.
 */
export function defaultView(views: ViewEntry[]): ViewEntry | undefined {
  return views.find((view) => view.supported);
}
