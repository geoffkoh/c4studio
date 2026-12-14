# Command line

Everything c4studio does is available from the `c4` command. Every command takes a `.dsl` or workspace `.json` file. The commands that report on a model exit non-zero on a problem, so any of them can gate a CI job.

```bash
c4 --help
c4 <command> --help
```

| I want to… | Command |
| --- | --- |
| Start a new workspace | `c4 new` |
| Edit a model and see it | `c4 webapp` |
| Know whether a file parses | `c4 check` |
| Hold a model to standards | `c4 lint` |
| See what a change did to the model | `c4 diff` |
| Know what a change to one element touches | `c4 impact` |
| Get SVG files | `c4 render` |
| Get a website | `c4 publish` |
| Get Mermaid | `c4 generate` |
| Get Structurizr JSON, or a FINOS CALM architecture | `c4 export`, `c4 export --format calm` |
| List views or perspectives, for scripts | `c4 list-views`, `c4 list-perspectives` |

`c4 render`, `c4 publish` and the VS Code preview draw what the Studio draws: the same layout, box sizes, shapes, lines, labels and legend. Where the two ever differ, the Studio is right and the renderer is the bug.

## Linting

`c4 lint` asks whether a model is a *good* model, where `c4 check` only asks whether it parses: elements nothing relates to, missing descriptions, duplicate relationships, styles that match nothing, and any rules of your own. [Linting and model rules](linting.html) lists every check and explains how to write your own rules.

## Diffs between revisions

`c4 diff` compares the model at two git revisions, and resolves `!include` fragments at the older revision too:

```bash
c4 diff architecture.dsl                          # working tree against HEAD
c4 diff architecture.dsl --from main --to HEAD    # two revisions
c4 diff architecture.dsl --from v1.0 --json       # for a script or PR comment
```

It reports elements and relationships added, removed and changed, and **the views a reviewer has to look at again**. A comment-only edit produces nothing. An element's identity comes from its DSL identifier, so renaming an element that has one is a change. Renaming an element *without* one reads as a removal plus an addition, and when the two share a name the pair is flagged as a **possible** rename rather than assumed: a diff that invents a rename can hide a deletion.

## Exporting to FINOS CALM

`c4 export --format calm` writes the model as a [FINOS CALM](https://calm.finos.org/) architecture, which the CALM CLI and CALM Hub accept:

```bash
c4 export architecture.dsl --format calm -o architecture.calm.json
c4 export architecture.dsl --format calm --environment Production
```

People become `actor` nodes, software systems `system` nodes, and containers and components `service` nodes, or `database` and `webclient` when their shape says so. A `calm.node-type` property on an element sets its node type outright. Containment is `composed-of`, relationships from people are `interacts` and the rest `connects`, with the technology in metadata. Deployment nodes become `network` nodes holding what is `deployed-in` them, for one environment: the first, unless `--environment` names another. Dynamic views become flows.

What CALM has no place for (implied relationships, relationships that end at a group, more than one environment) is left out with a warning on stderr. Views, styles and documentation are not exported. A file that is already a CALM architecture is written out unchanged.

## Environment

| Variable | Used by | Purpose |
| --- | --- | --- |
| `C4STUDIO_NODE` | `render`, `publish` | Path to a `node` binary when it is not on `PATH`, for example under nvm or conda. |
| `ANTHROPIC_API_KEY` | `webapp --assistant` | The key for the optional assistant. Read when it is used, never stored. |

## Reference

Generated from the commands themselves, so it always matches the installed version.

{{cli-reference}}
