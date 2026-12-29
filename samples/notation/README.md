# A house notation, in both languages

A fictional bank replaces its payments batch with a payments hub. The same
model is here twice, and both files take their look from **one theme**.

| File | What it is |
| --- | --- |
| [`workspace.dsl`](workspace.dsl) | The hub in Structurizr DSL |
| [`payments-hub.architecture.json`](payments-hub.architecture.json) | The hub as a FINOS CALM architecture |
| [`notation.theme.json`](notation.theme.json) | The notation: colours, shapes, borders, signs and badges, by tag |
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

`--no-layout` leaves out boxes you have moved in the Studio, so two runs give
the same drawings and you can compare them after a change.

The two are not copies of each other. The DSL file also shows three moments of
the change side by side (`Today`, `Interim`, `Target`), and the CALM file has a
view of what the change adds and removes.
