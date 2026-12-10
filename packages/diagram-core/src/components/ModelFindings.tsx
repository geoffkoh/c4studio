// The mark on a box that fails a model check (PP-282): `c4 lint`'s rules
// and the workspace's schema, shown where the failing element is rather
// than only in a list. Both pieces are `export-hidden`: a check result is
// about the model being edited, not part of the diagram someone exports.

/** One finding about an element, as the Studio's model check gives it. */
export interface ModelFinding {
  severity: "error" | "warning";
  message: string;
}

/** The worst severity among some findings. */
export function worstSeverity(findings: readonly ModelFinding[]): "error" | "warning" {
  return findings.some((finding) => finding.severity === "error") ? "error" : "warning";
}

/**
 * A ring round the box and a marker in its bottom-left corner — the one
 * corner nothing else uses — whose tooltip lists every finding.
 */
export function FindingsMark({
  findings,
  boundary = false,
}: {
  findings?: readonly ModelFinding[];
  boundary?: boolean;
}) {
  if (!findings || findings.length === 0) return null;
  const severity = worstSeverity(findings);
  const count = findings.length;
  const summary = `${count} model check${count === 1 ? "" : "s"} failed`;
  const title = [summary, ...findings.map((finding) => `• ${finding.message}`)].join("\n");
  return (
    <>
      <div
        className={`model-finding__ring model-finding__ring--${severity}${
          boundary ? " model-finding__ring--boundary" : ""
        } export-hidden`}
        aria-hidden="true"
      />
      <div
        className={`model-finding model-finding--${severity}${
          boundary ? " model-finding--boundary" : ""
        } nodrag export-hidden`}
        title={title}
        role="img"
        aria-label={summary}
      >
        {severity === "error" ? "!" : "?"}
      </div>
    </>
  );
}
