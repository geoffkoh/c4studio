import { useEffect, useState } from "react";

import { ApiError, getTemplate, listTemplates } from "../api";
import type { TemplateFormat, TemplateInfo } from "../types";

interface NewWorkspaceDialogProps {
  /** Folders already in the tree, offered as the place to put it. */
  folders: string[];
  /** Writes the rendered file. The caller supplies the write so this
      dialog never learns the save path — creation is a normal save. */
  onCreate: (path: string, content: string) => Promise<void>;
  onClose: () => void;
}

const LANGUAGES: { format: TemplateFormat; label: string; summary: string }[] = [
  { format: "dsl", label: "Structurizr DSL", summary: "A compact language, written by hand" },
  { format: "calm", label: "FINOS CALM", summary: "The FINOS standard, in JSON" },
];

/** `My Workspace` -> `my-workspace.dsl`, so the filename follows the name. */
function suggestFilename(workspaceName: string, suffix: string): string {
  const slug = workspaceName
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "");
  return `${slug || "workspace"}${suffix}`;
}

/**
 * Create a workspace from one of the shipped starter templates.
 *
 * There is no "create workspace" endpoint behind this. The template is
 * rendered by `GET /api/templates/{name}` — so the name substitution
 * keeps the single implementation `c4 new` uses — and then written
 * through the ordinary save path, which is what gives it conflict
 * detection and the Viewer guard without restating either.
 */
export function NewWorkspaceDialog({
  folders,
  onCreate,
  onClose,
}: NewWorkspaceDialogProps) {
  const [available, setAvailable] = useState<TemplateInfo[] | null>(null);
  const [format, setFormat] = useState<TemplateFormat>("dsl");
  const [template, setTemplate] = useState("minimal");
  const [name, setName] = useState("My Workspace");
  const [folder, setFolder] = useState("");
  const [filename, setFilename] = useState("my-workspace.dsl");
  const [touchedFilename, setTouchedFilename] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    listTemplates()
      .then((entries) => {
        setAvailable(entries);
        if (entries.length > 0) {
          setFormat(entries[0].format);
          setTemplate(entries[0].name);
        }
      })
      .catch(() => setAvailable([]));
  }, []);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape" && !busy) onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [busy, onClose]);

  const offered = available?.filter((entry) => entry.format === format) ?? [];
  const suffixOf = (wanted: TemplateFormat) =>
    available?.find((entry) => entry.format === wanted)?.suffix ?? ".dsl";

  // A file name of the user's own keeps its stem; only the ending changes,
  // because the ending is what says which language a file is in.
  const changeFormat = (wanted: TemplateFormat) => {
    const before = suffixOf(format);
    setFormat(wanted);
    setFilename((current) =>
      current.endsWith(before) ? current.slice(0, -before.length) + suffixOf(wanted) : current,
    );
    const names = available?.filter((entry) => entry.format === wanted) ?? [];
    if (names.length && !names.some((entry) => entry.name === template)) {
      setTemplate(names[0].name);
    }
  };

  // The filename follows the workspace name until the user edits it, at
  // which point it is theirs and stops moving under them.
  const changeName = (value: string) => {
    setName(value);
    if (!touchedFilename) setFilename(suggestFilename(value, suffixOf(format)));
  };

  const path = folder ? `${folder}/${filename}` : filename;

  const submit = () => {
    if (busy || !filename.trim()) return;
    setBusy(true);
    setError(null);
    getTemplate(template, format, name.trim() || undefined)
      .then((rendered) => onCreate(path, rendered.content))
      .then(onClose)
      .catch((err: unknown) => {
        setBusy(false);
        setError(
          err instanceof ApiError && err.status === 409
            ? `${path} already exists.`
            : err instanceof Error
              ? err.message
              : "Could not create the workspace",
        );
      });
  };

  return (
    <div className="dialog__backdrop" role="presentation">
      <div
        className="dialog dialog--wide"
        role="dialog"
        aria-modal="true"
        aria-label="New workspace"
      >
        <div className="dialog__title">New workspace</div>

        <div className="dialog__field" role="radiogroup" aria-label="Language">
          <span className="dialog__label">Language</span>
          <div className="template-list template-list--row">
            {LANGUAGES.map((entry) => (
              <label
                key={entry.format}
                className={
                  "template-list__item" +
                  (entry.format === format ? " template-list__item--active" : "")
                }
              >
                <input
                  type="radio"
                  name="language"
                  value={entry.format}
                  checked={entry.format === format}
                  disabled={busy || !available?.length}
                  onChange={() => changeFormat(entry.format)}
                />
                <span>
                  <strong>{entry.label}</strong>
                  <span className="template-list__summary">{entry.summary}</span>
                </span>
              </label>
            ))}
          </div>
        </div>

        <div className="dialog__field">
          <span className="dialog__label">Template</span>
          {available === null ? (
            <p className="muted">Loading templates…</p>
          ) : available.length === 0 ? (
            <p className="muted">No templates available on this server.</p>
          ) : (
            <div className="template-list">
              {offered.map((entry) => (
                <label
                  key={entry.name}
                  className={
                    "template-list__item" +
                    (entry.name === template ? " template-list__item--active" : "")
                  }
                >
                  <input
                    type="radio"
                    name="template"
                    value={entry.name}
                    checked={entry.name === template}
                    onChange={() => setTemplate(entry.name)}
                  />
                  <span>
                    <strong>{entry.name}</strong>
                    <span className="template-list__summary">{entry.summary}</span>
                  </span>
                </label>
              ))}
            </div>
          )}
        </div>

        <div className="dialog__field">
          <label className="dialog__label" htmlFor="ws-name">
            Workspace name
          </label>
          <input
            id="ws-name"
            className="dialog__input"
            value={name}
            disabled={busy}
            onChange={(event) => changeName(event.target.value)}
          />
        </div>

        <div className="dialog__field">
          <label className="dialog__label" htmlFor="ws-file">
            File
          </label>
          <div className="dialog__row">
            <select
              className="dialog__select"
              value={folder}
              disabled={busy}
              onChange={(event) => setFolder(event.target.value)}
            >
              <option value="">(root)</option>
              {folders.map((entry) => (
                <option key={entry} value={entry}>
                  {entry}/
                </option>
              ))}
            </select>
            <input
              id="ws-file"
              className="dialog__input"
              value={filename}
              disabled={busy}
              onChange={(event) => {
                setTouchedFilename(true);
                setFilename(event.target.value);
              }}
              onKeyDown={(event) => {
                if (event.key === "Enter") submit();
              }}
            />
          </div>
        </div>

        {error ? <div className="dialog__error">{error}</div> : null}

        <div className="dialog__actions">
          <button className="dialog__button" onClick={onClose} disabled={busy}>
            Cancel
          </button>
          <button
            className="dialog__button dialog__button--primary"
            onClick={submit}
            disabled={busy || !filename.trim() || !available?.length}
          >
            {busy ? "Creating…" : "Create"}
          </button>
        </div>
      </div>
    </div>
  );
}
