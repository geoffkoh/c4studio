import type { ModelChecks } from "../types";

/**
 * The model check in the sidebar (PP-282): what `c4 lint` and the
 * workspace's schema find, each finding a link to the element it is about.
 * The same check CI runs, so a model that is clean here passes there.
 *
 * Shown when there is something to say: findings, a schema in use, or a
 * schema or configuration that could not be read. A workspace with no
 * schema and nothing wrong gets no section at all.
 */
export function ModelChecksPanel({
  checks,
  onShow,
}: {
  checks: ModelChecks | null;
  /** Open the editor at an element's definition. */
  onShow: (elementId: string) => void;
}) {
  if (!checks) return null;
  const { findings, schema, schemaError, configError } = checks;
  if (findings.length === 0 && !schema && !schemaError && !configError) return null;

  const errors = findings.filter((finding) => finding.severity === "error").length;
  const summary =
    findings.length === 0
      ? "Model checks pass"
      : `${findings.length} model ${findings.length === 1 ? "check" : "checks"} failed` +
        (errors > 0 ? ` (${errors} ${errors === 1 ? "error" : "errors"})` : "");

  return (
    <details
      className={`diagnostics model-checks${findings.length === 0 ? " model-checks--clean" : ""}`}
      open={errors > 0 || Boolean(schemaError)}
    >
      <summary>{summary}</summary>
      {schema ? (
        <p className="model-checks__schema" title="The schema the workspace names">
          Schema: <code>{schema}</code>
        </p>
      ) : null}
      {schemaError ? (
        <p className="model-checks__problem" role="alert">
          The schema could not be used: {schemaError}
        </p>
      ) : null}
      {configError ? (
        <p className="model-checks__problem" role="alert">
          {configError}
        </p>
      ) : null}
      {findings.length > 0 ? (
        <ul className="diagnostics__list">
          {findings.map((finding, index) => (
            <li key={index} className={`diagnostics__item--${finding.severity}`}>
              {finding.elementId ? (
                <button
                  type="button"
                  className="model-checks__finding"
                  title="Show the definition"
                  onClick={() => onShow(finding.elementId!)}
                >
                  {finding.message}
                </button>
              ) : (
                finding.message
              )}{" "}
              <span className="model-checks__code">{finding.code}</span>
            </li>
          ))}
        </ul>
      ) : null}
    </details>
  );
}
