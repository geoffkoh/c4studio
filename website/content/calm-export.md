# Exporting to CALM

`c4 export --format calm` writes a Structurizr model as a [FINOS CALM](https://calm.finos.org/) architecture, which the CALM CLI and CALM Hub accept. Use it to move a model from Structurizr DSL to CALM, or to keep writing DSL and hand CALM to tools that read it.

```bash
c4 export architecture.dsl --format calm -o architecture.calm.json
c4 export architecture.dsl --format calm --environment Production
```

## How a model is written

| Structurizr | CALM |
| --- | --- |
| Person | `actor` node |
| Software system | `system` node |
| Container, component | `service` node, or `database`, `webclient` or `data-asset` when its shape says so |
| Containment | `composed-of` |
| Relationship from a person | `interacts` |
| Any other relationship | `connects`, with the technology in metadata |
| Deployment node | `network` node, holding what is `deployed-in` it |
| Dynamic view | Flow |

A `calm.node-type` property on an element sets its node type outright, for types the table does not cover:

```
queue = container "Order queue" {
    properties {
        "calm.node-type" "message-queue"
    }
}
```

Deployment is written for one environment: the first, unless `--environment` names another.

## What is left out

What CALM has no place for is left out, with a warning on stderr: implied relationships, relationships that end at a group, and every environment but one. Views, styles and documentation are not exported.

Reading the export back draws the same elements and relationships, so you can check a conversion by opening the result in the Studio beside the original.

## The other way: CALM to Structurizr

`c4 export` without `--format` turns a CALM architecture into Structurizr workspace JSON, for Structurizr's own tools. Structurizr cannot end a relationship at a group, so relationships to an ecosystem are left out, with a warning. Exporting a file that is already CALM with `--format calm` writes it out unchanged.
