# A house notation, in both languages

A fictional bank replaces its payments batch with a payments hub. The same
model is here twice, and both files take their look from **one theme**.

| File | What it is |
| --- | --- |
| [`workspace.dsl`](workspace.dsl) | The hub in Structurizr DSL |
| [`payments-hub.architecture.json`](payments-hub.architecture.json) | The hub as a FINOS CALM architecture |
| [`notation.theme.json`](notation.theme.json) | The notation: colours, shapes, borders, signs and badges, by tag |
| [`records.json`](records.json) | What the badges stand for: open points, assumptions and risks |
| [`docs/`](docs) | Documentation both show, with an image |
| [`decisions/`](decisions) | Three decision records, one replaced by another |
| [`c4studio.lint.json`](c4studio.lint.json) | What `c4 lint` checks in both |

Each file says what a thing *is* with tags and what is known about it with
`c4studio.*` settings: `tags` and `properties` in the DSL, `metadata` in CALM.
The theme says what that looks like. To change the notation, edit the theme,
and both change.

Open the folder in the Studio, or draw every view of each:

```bash
c4 webapp samples/notation/
c4 render samples/notation/workspace.dsl --no-layout -o out/dsl
c4 render samples/notation/payments-hub.architecture.json --no-layout -o out/calm
```

Publish either as a site. The documentation and the decisions are tabs in it,
and a click on a badge such as `ASM-008` opens what it stands for:

```bash
c4 publish samples/notation/payments-hub.architecture.json -o out/site
```

`--no-layout` leaves out boxes you have moved in the Studio, so two runs give
the same drawings and you can compare them after a change.

The two are not copies of each other. The DSL file also shows three moments of
the change side by side (`Today`, `Interim`, `Target`), and the CALM file has a
view of what the change adds and removes.
