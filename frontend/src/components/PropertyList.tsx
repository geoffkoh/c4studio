import { useMemo } from "react";

import { renderMarkdown } from "../safeMarkdown";

const URL_ONLY = /^https?:\/\/\S+$/;

/**
 * One value. Written over several lines — a text block — it is Markdown;
 * on one line it is shown as written, apart from a bare URL becoming a
 * link. `"owner" "*team*"` is a name with asterisks in it far more often
 * than it is emphasis. The same rule as the published site.
 */
function PropertyValue({ value }: { value: string }) {
  const html = useMemo(
    () => (value.includes("\n") ? renderMarkdown(value) : null),
    [value],
  );
  if (html !== null) {
    return <div className="properties__markdown" dangerouslySetInnerHTML={{ __html: html }} />;
  }
  if (URL_ONLY.test(value)) {
    return (
      <a href={value} target="_blank" rel="noreferrer">
        {value}
      </a>
    );
  }
  return <>{value}</>;
}

/**
 * An element's or relationship's `properties`, as the server sends them:
 * in source order, without the `c4studio.*` settings (PP-203).
 */
export function PropertyList({
  properties,
  label,
}: {
  properties: Record<string, string>;
  label: string;
}) {
  const entries = Object.entries(properties);
  if (entries.length === 0) return null;
  return (
    <dl className="properties" aria-label={label}>
      {entries.map(([key, value]) => (
        <div key={key} className="properties__row">
          <dt className="properties__key">{key}</dt>
          <dd className="properties__value">
            <PropertyValue value={value} />
          </dd>
        </div>
      ))}
    </dl>
  );
}
