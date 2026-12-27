"""``!identifiers hierarchical`` (PP-329), as structurizr-java resolves it.

The cases follow upstream's own fixtures in
``structurizr-dsl/src/test/resources/dsl/`` (``identifiers.dsl``,
``find-element-hierarchical.dsl``, ``hierarchical-identifiers-and-deployment-
nodes-{1,2,3}.dsl``), plus the clash flat mode cannot express: two
containers both called ``api`` in different systems.
"""

from c4studio.languages.structurizr.dsl import parse_dsl
from c4studio.models.elements import Container, SoftwareSystem


def _pairs(dsl: str) -> set[tuple[str, str]]:
    ws = parse_dsl(dsl)
    return {(r.source_id, r.destination_id) for r in ws.relationships}


def test_children_are_named_under_their_parent() -> None:
    dsl = """
    workspace {
        !identifiers hierarchical
        model {
            shop = softwareSystem "Shop" {
                api = container "API" {
                    repo = component "Repository"
                }
            }
            billing = softwareSystem "Billing" {
                api = container "API"
            }
            billing.api -> shop.api.repo "Reads"
        }
        views {
            container shop { include shop.api billing.api }
        }
    }
    """
    ws = parse_dsl(dsl)
    shop_api = ws.find_element("shop.api")
    billing_api = ws.find_element("billing.api")
    assert isinstance(shop_api, Container) and shop_api.parent_id == "shop"
    assert isinstance(billing_api, Container) and billing_api.parent_id == "billing"
    assert ws.find_element("shop.api.repo") is not None
    assert {(r.source_id, r.destination_id) for r in ws.relationships} == {
        ("billing.api", "shop.api.repo")
    }
    view = ws.views.container_views[0]
    assert {"shop.api", "billing.api"} <= set(view.included_ids)
    assert ws.diagnostics == []


def test_a_bare_name_inside_a_block_means_the_nearest_child() -> None:
    pairs = _pairs(
        """
        workspace {
            !identifiers hierarchical
            model {
                db = softwareSystem "Shared database"
                shop = softwareSystem "Shop" {
                    api = container "API" {
                        -> db "Reads"
                    }
                    db = container "Shop database"
                    web = container "Web" {
                        -> api "Calls"
                    }
                }
                ops = person "Ops" {
                    -> db "Backs up"
                }
            }
        }
        """
    )
    # Inside shop, `db` is shop.db; outside any element it is the top-level one.
    assert pairs == {
        ("shop.api", "shop.db"),
        ("shop.web", "shop.api"),
        ("ops", "db"),
    }


def test_this_and_an_explicit_source_inside_a_block() -> None:
    # identifiers.dsl: `rel = user -> this` inside a container.
    pairs = _pairs(
        """
        workspace {
            !identifiers hierarchical
            model {
                user = person "User"
                softwareSystem = softwareSystem "Software System" {
                    container = container "Container" {
                        rel = user -> this "Uses"
                    }
                }
            }
        }
        """
    )
    assert pairs == {("user", "softwareSystem.container")}


def test_element_directive_resolves_from_where_it_is_written() -> None:
    # find-element-hierarchical.dsl
    ws = parse_dsl(
        """
        workspace {
            !identifiers hierarchical
            model {
                a = softwareSystem "A" {
                    b = container "B" {
                        c = component "C"
                        !element c {
                            properties {
                                "Name1" "Value1"
                            }
                        }
                    }
                    !element b.c {
                        properties {
                            "Name2" "Value2"
                        }
                    }
                }
                !element a.b.c {
                    properties {
                        "Name3" "Value3"
                    }
                }
            }
        }
        """
    )
    component = ws.find_element("a.b.c")
    assert component is not None
    assert component.properties == {
        "Name1": "Value1",
        "Name2": "Value2",
        "Name3": "Value3",
    }


def test_deployment_nodes_are_named_under_their_environment() -> None:
    # hierarchical-identifiers-and-deployment-nodes-1.dsl: the same names
    # at two levels, and a relationship at each.
    ws = parse_dsl(
        """
        workspace {
            !identifiers hierarchical
            model {
                ss = softwareSystem "Software System"
                live = deploymentEnvironment "Live" {
                    dn = deploymentNode "DN" {
                        dn1 = deploymentNode "DN1" {
                            softwareSystemInstance ss
                        }
                        dn2 = deploymentNode "DN2" {
                            softwareSystemInstance ss
                        }
                        dn1 -> dn2
                    }
                    dn1 = deploymentNode "DN1" {
                        softwareSystemInstance ss
                    }
                    dn2 = deploymentNode "DN2" {
                        softwareSystemInstance ss
                    }
                    dn1 -> dn2
                }
            }
        }
        """
    )
    pairs = {(r.source_id, r.destination_id) for r in ws.relationships}
    assert pairs == {("live.dn.dn1", "live.dn.dn2"), ("live.dn1", "live.dn2")}
    top = {node.id for node in ws.deployment_nodes}
    assert top == {"live.dn", "live.dn1", "live.dn2"}
    instances = [
        inst
        for node in ws.deployment_nodes
        for each in [node, *node.children]
        for inst in each.software_system_instances
    ]
    assert len(instances) == 4
    assert {inst.software_system_id for inst in instances} == {"ss"}


def test_an_instance_skips_a_scoped_match_of_the_wrong_kind() -> None:
    # hierarchical-identifiers-and-deployment-nodes-2.dsl and -3.dsl: a
    # deployment node called `ss` does not hide the software system `ss`.
    ws = parse_dsl(
        """
        workspace {
            !identifiers hierarchical
            model {
                ss = softwareSystem "SS" {
                    c = container "C"
                }
                live = deploymentEnvironment "Environment" {
                    dn = deploymentNode "DN1" {
                        ss = deploymentNode "DN2" {
                            softwareSystemInstance ss
                            c = deploymentNode "DN3" {
                                containerInstance ss.c
                            }
                        }
                    }
                }
            }
        }
        """
    )
    dn2 = ws.deployment_nodes[0].children[0]
    assert dn2.id == "live.dn.ss"
    assert dn2.software_system_instances[0].software_system_id == "ss"
    assert isinstance(ws.find_element("ss"), SoftwareSystem)
    assert dn2.children[0].container_instances[0].container_id == "ss.c"


def test_an_unaliased_environment_still_scopes_its_nodes() -> None:
    pairs = _pairs(
        """
        workspace {
            !identifiers hierarchical
            model {
                deploymentEnvironment "Live Site" {
                    a = deploymentNode "A"
                    b = deploymentNode "B"
                    a -> b
                }
            }
        }
        """
    )
    assert pairs == {("Live_Site.a", "Live_Site.b")}


def test_flat_mode_is_unchanged() -> None:
    ws = parse_dsl(
        """
        workspace {
            model {
                shop = softwareSystem "Shop" {
                    api = container "API"
                }
                u = person "User"
                u -> api "Uses"
            }
        }
        """
    )
    assert ws.find_element("api") is not None
    assert {(r.source_id, r.destination_id) for r in ws.relationships} == {("u", "api")}


def test_the_directive_can_switch_back_to_flat() -> None:
    ws = parse_dsl(
        """
        workspace {
            !identifiers flat
            model {
                shop = softwareSystem "Shop" {
                    api = container "API"
                }
            }
        }
        """
    )
    assert ws.find_element("api") is not None
    assert ws.find_element("shop.api") is None


def test_element_tag_expressions_still_parse() -> None:
    # The tokenizer now reads `a.b` as one identifier; `element.tag==` must
    # still be a comparison.
    ws = parse_dsl(
        """
        workspace {
            !identifiers hierarchical
            model {
                shop = softwareSystem "Shop" {
                    api = container "API" "" "" "Edge"
                    db = container "DB"
                }
            }
            views {
                container shop {
                    include element.tag==Edge
                }
            }
        }
        """
    )
    assert ws.views.container_views[0].included_ids == ["shop.api"]


def test_a_bare_name_written_for_flat_mode_is_reported() -> None:
    """A file that said `hierarchical` while it was ignored now breaks; say how."""
    ws = parse_dsl(
        """
        workspace {
            !identifiers hierarchical
            model {
                u = person "U"
                s = softwareSystem "S" {
                    api = container "API"
                }
                u -> api "Uses"
            }
        }
        """
    )
    [warning] = [d for d in ws.diagnostics if d.code == "unknown-identifier"]
    assert "did you mean s.api?" in warning.message
    assert warning.line == 9


def test_an_unknown_relationship_end_is_reported_in_flat_mode_too() -> None:
    ws = parse_dsl(
        """
        workspace {
            model {
                u = person "U"
                u -> nowhere "Uses"
            }
        }
        """
    )
    [warning] = [d for d in ws.diagnostics if d.code == "unknown-identifier"]
    assert warning.message == "relationship end 'nowhere' names no element"
