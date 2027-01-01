/**
 * What the browser's readers make of each source on stdin, for
 * `tests/test_browser_reader.py`: `[{source, files, name}]` in, and for each
 * `{views}`, `{unsupported}` or `{error}` out.
 */
import { payloadOf, readSource, titleOf, Unsupported } from "../dist/reader.mjs";

const chunks = [];
for await (const chunk of process.stdin) chunks.push(chunk);

const attempt = (read) => {
  try {
    return read();
  } catch (error) {
    if (error instanceof Unsupported) return { unsupported: error.message };
    // A crash is not a refusal: anything but a SourceError is a bug.
    return { error: error.message, crash: error.constructor.name === "SourceError" ? undefined : error.stack };
  }
};

const results = JSON.parse(Buffer.concat(chunks).toString("utf8")).map(({ source, files, name }) =>
  attempt(() => {
    const workspace = readSource(source, files, name);
    return {
      views: workspace.views.map((view) => ({
        type: view.type,
        key: view.key,
        ...attempt(() => ({ title: titleOf(workspace, view), payload: payloadOf(workspace, view) })),
      })),
    };
  }),
);
process.stdout.write(JSON.stringify(results));
