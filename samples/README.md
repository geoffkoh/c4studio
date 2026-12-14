# Sample workspaces

| Folder | What it holds |
| --- | --- |
| [`structurizr/`](structurizr/) | Structurizr DSL workspaces: the reference models the test suite, the visual tests and CI's `c4 lint` run against. |
| [`calm/`](calm/) | [FINOS CALM](https://calm.finos.org/) architecture documents. |

Open either folder in the Studio:

```bash
uv run c4 webapp samples/structurizr/
```

Arranging a view writes a `<name>.layout.json` beside the workspace. Those
files are per-user and gitignored.
