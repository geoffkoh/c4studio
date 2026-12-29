# CALM samples

FINOS CALM architecture documents, for c4studio's CALM support.

## `finos/`

Unmodified copies of documents from the FINOS
[architecture-as-code](https://github.com/finos/architecture-as-code)
repository, at commit `6c07a593326c91cf6a2bda495909ee1f9760af9a`
(14 December 2026). They are licensed under the Apache License 2.0; its
text is in [`finos/LICENSE`](finos/LICENSE) and the project's notice in
[`finos/NOTICE`](finos/NOTICE).

| Folder | Source in that repository | What it shows |
| --- | --- | --- |
| `calm-architecture/` | `calm/architecture/` | CALM's own architecture, in five steps of increasing detail (CALM 1.2 and 1.3), with flows, controls, and `detailed-architecture` links between the files. `calm.timeline.json` is a timeline, not an architecture. |
| `fluxnova/` | `examples/fluxnova/` | Six larger architectures from one platform (up to 20 nodes and 28 relationships) and two standalone flow documents. |
| `getting-started/` | `cli/test_fixtures/getting-started/` | The CALM tutorial's conference sign-up architecture, the pattern it was generated from, its control requirements and configurations, and the URL-to-file mapping the CALM CLI needs to resolve them offline. |

Every architecture here passes `calm validate` (CALM CLI 1.75.0). The
exception is `getting-started/conference-signup-with-flow.arch.json`, which
the CLI checks against its pattern and reports one control error and some
placeholder warnings. Those are kept: they are what the validate bridge is
tested against.

Each folder's `c4studio.lint.json` ignores two checks that do not fit a
CALM document: `missing-technology`, because CALM nodes have no technology
field, and `orphan-element`, because a node used only as a `deployed-in`
host has no relationships of its own. CI lints every architecture here.

## `start-here/internet-banking/`

Our own: the Structurizr sample of the same name, written by
`c4 export --format calm` and tidied by hand, so that the web pages, the
mobile app and the database have CALM's own node types. Open the two side by
side to compare the languages.

## `features/notation/`

Our own, not FINOS's: the payments hub of
`samples/structurizr/features/notation/` as a CALM architecture. Its colours,
shapes, badges and signs all come from `c4studio.*` keys in the metadata of
its nodes and relationships, and from the theme file beside it, whose rules
are the Structurizr sample's.
