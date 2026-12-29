# The tutorials' shop, in both languages

A small online shop: what the tutorials on the project site build, finished.
`tests/test_samples/test_online_shop.py` holds the two together, so change a
tutorial when you change a file here.

| File | What it is |
| --- | --- |
| [`workspace.dsl`](workspace.dsl) | The shop in Structurizr DSL |
| [`shop.architecture.json`](shop.architecture.json) | The shop as a FINOS CALM architecture |
| [`shop.theme.json`](shop.theme.json) | The colours of the CALM one |
| [`controls/`](controls), [`url-to-local-file-mapping.json`](url-to-local-file-mapping.json) | The requirement behind the CALM one's control, and where the CALM CLI finds it |
| [`docs/`](docs), [`decisions/`](decisions) | Documentation with a picture and links, and two decisions, one replaced by the other |
| [`requirements/`](requirements), [`records.json`](records.json) | A requirement, and what the badges on the diagrams stand for |

Publish either:

```bash
c4 publish samples/online-shop/workspace.dsl -o site/
c4 publish samples/online-shop/shop.architecture.json -o site/
```
