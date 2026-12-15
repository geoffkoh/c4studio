# Checking and validating

c4studio checks a CALM architecture at three levels: whether it is well formed, whether it is a good model, and, with the CALM CLI, whether it fits a pattern. Each exits non-zero on a problem, so any of them can gate a CI job.

```bash
c4 check payments.architecture.json                    # well formed?
c4 lint payments.architecture.json                     # a good model?
c4 lint payments.architecture.json --calm-pattern payments.pattern.json   # fits the pattern?
```

## Is it well formed: `c4 check`

`c4 check` reads an architecture and reports what is wrong with it, each problem at its line and column: missing fields, ids used twice, relationships to nodes that do not exist, flow steps on unknown relationships, a C4 mapping file that cannot be used. It also reports what the diagrams leave out, and why. It exits non-zero on an error.

The Studio runs the same checks, lists the findings in its sidebar and marks each one on the diagram.

## Is it a good model: `c4 lint`

`c4 lint` applies the usual model checks to the diagrams the architecture draws: orphaned elements, missing descriptions and technologies, duplicate relationships. It is configured by `c4studio.lint.json` beside the architecture, so you can switch off a check that does not suit CALM. A model schema of your own rules, such as "every service names its owning team", works too. Both are described in [Linting and model rules](linting.html).

## Does it fit a pattern: `--calm-pattern`

A CALM pattern is the JSON Schema a team publishes for what an architecture of some kind must contain. That check belongs to the CALM CLI, so `c4 lint` runs it when you ask:

```bash
npm install -g @finos/calm-cli        # once
c4 lint architecture.json --calm-pattern patterns/api-service.pattern.json
```

The CLI's findings are listed with the rest, each at the line it names, with codes such as `calm:json-schema` and `calm:architecture-has-no-empty-string-properties`. Its errors fail the run like any other finding.

- **The pattern** can be a file or a URL.
- **Local copies.** The CLI runs from the architecture's folder, and uses `url-to-local-file-mapping.json` there when there is one, so patterns and controls named by URL can be read from local files.
- **The network.** The CLI may download the CALM meta-schemas a pattern names. c4studio itself downloads nothing.
- **Finding the CLI.** If `calm` is not on your `PATH`, set `C4STUDIO_CALM` to its full path.

The Studio does not run the CALM CLI. It checks the structure of a CALM file itself, as `c4 check` does, and leaves patterns to `c4 lint`.

## What changed: `c4 diff`

`c4 diff` compares an architecture at two git revisions, as it does a DSL model: elements and relationships added, removed and changed, and the views a reviewer should look at again. A C4 mapping file kept elsewhere in the repository is read as it was at each revision. [CI and automation](ci.html) shows how to post the diff on every pull request.
