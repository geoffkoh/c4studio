# Recorded CALM CLI output

What the FINOS CALM CLI (`@finos/calm-cli` **1.75.0**) says about each
architecture in `samples/calm/finos/`. Recorded once, on 14 December 2026
(`payments-hub`, `shop` and `internet-banking`, our own in `samples/notation/`,
`samples/online-shop/` and `samples/calm/start-here/`, on 29 December,
`validate` only),
so that tests can compare c4studio with the reference implementation
without the CLI installed. CI never runs it.

- `validate/<sample>.json`: `calm validate -a <file> -f json`, run from the
  sample's folder, with `-u url-to-local-file-mapping.json` where the
  folder has one. The finding paths name array items by `unique-id`; lines
  are 1-based and characters 0-based.
- `docify/<sample>.<level>.md`: `calm docify` with a one-line template,
  `{{c4-diagram this level="<level>"}}`, for `context`, `container`,
  `component` and `deployment`, using the CLI's default C4 mapping. This is
  the official CALM-to-C4 projection, as Mermaid. The front matter, which
  holds an absolute path, is stripped. A level with no file is one the CLI
  refused: "has no component diagram" for every sample except `calm-3`,
  `calm-4` and `calm-5`.

To re-record after a CLI upgrade, install it (`npm install -g
@finos/calm-cli`), re-run the commands above and update the version here.
