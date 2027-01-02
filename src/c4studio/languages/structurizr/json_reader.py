"""
Structurizr JSON parser.

Reads the JSON export format produced by the Structurizr tooling and converts
it into the c4studio model.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from c4studio.diagnostics import Diagnostic, Severity
from c4studio.languages.structurizr.deprecated import DEPRECATED, branding_message
from c4studio.models import (
    Animation,
    AutomaticLayout,
    Branding,
    Component,
    Configuration,
    Container,
    ContainerInstance,
    CustomElement,
    Decision,
    DecisionLink,
    DeploymentNode,
    Dimensions,
    Documentation,
    Enterprise,
    FilterMode,
    Font,
    Format,
    HttpHealthCheck,
    Image,
    InfrastructureNode,
    Location,
    Model,
    Person,
    Perspective,
    RankDirection,
    Relationship,
    RelationshipView,
    Section,
    SoftwareSystem,
    SoftwareSystemInstance,
    Styles,
    Terminology,
    User,
    Vertex,
    View,
    ViewElement,
    ViewSet,
    ViewType,
    Workspace,
    WorkspaceConfiguration,
)
from c4studio.models.replication import replicated_relationships
from c4studio.style_json import element_style_from_json, relationship_style_from_json


def _tags(raw: str | None) -> list[str]:
    if not raw:
        return []
    return [t.strip() for t in raw.split(",") if t.strip()]


def _properties(raw: dict[str, Any] | None) -> dict[str, str]:
    if not raw:
        return {}
    return {str(k): str(v) for k, v in raw.items()}


def _perspectives(raw: list[dict[str, Any]] | None) -> list[Perspective]:
    if not raw:
        return []
    return [
        Perspective(
            name=p.get("name", ""),
            description=p.get("description", ""),
            value=p.get("value", ""),
            url=p.get("url", ""),
            title=p.get("title", ""),
        )
        for p in raw
    ]


def _location(tag_list: list[str]) -> Location:
    if "External" in tag_list:
        return Location.EXTERNAL
    if "Internal" in tag_list:
        return Location.INTERNAL
    return Location.UNSPECIFIED


def _parse_person(data: dict[str, Any]) -> Person:
    tag_list = _tags(data.get("tags"))
    return Person(
        id=data["id"],
        name=data.get("name", ""),
        description=data.get("description", ""),
        tags=tag_list,
        location=_location(tag_list),
        url=data.get("url", ""),
        properties=_properties(data.get("properties")),
        perspectives=_perspectives(data.get("perspectives")),
        group=data.get("group", ""),
    )


def _parse_component(data: dict[str, Any], parent_id: str = "") -> Component:
    return Component(
        id=data["id"],
        name=data.get("name", ""),
        description=data.get("description", ""),
        technology=data.get("technology", ""),
        tags=_tags(data.get("tags")),
        url=data.get("url", ""),
        properties=_properties(data.get("properties")),
        perspectives=_perspectives(data.get("perspectives")),
        group=data.get("group", ""),
        parent_id=parent_id,
        documentation=_parse_documentation(data.get("documentation")),
    )


def _parse_container(data: dict[str, Any], parent_id: str = "") -> Container:
    container_id = data["id"]
    components = [
        _parse_component(c, parent_id=container_id) for c in data.get("components", [])
    ]
    return Container(
        id=container_id,
        name=data.get("name", ""),
        description=data.get("description", ""),
        technology=data.get("technology", ""),
        components=components,
        tags=_tags(data.get("tags")),
        url=data.get("url", ""),
        properties=_properties(data.get("properties")),
        perspectives=_perspectives(data.get("perspectives")),
        group=data.get("group", ""),
        parent_id=parent_id,
        documentation=_parse_documentation(data.get("documentation")),
    )


def _parse_software_system(data: dict[str, Any]) -> SoftwareSystem:
    tag_list = _tags(data.get("tags"))
    system_id = data["id"]
    containers = [
        _parse_container(c, parent_id=system_id) for c in data.get("containers", [])
    ]
    return SoftwareSystem(
        id=system_id,
        name=data.get("name", ""),
        description=data.get("description", ""),
        containers=containers,
        tags=tag_list,
        location=_location(tag_list),
        url=data.get("url", ""),
        properties=_properties(data.get("properties")),
        perspectives=_perspectives(data.get("perspectives")),
        group=data.get("group", ""),
        documentation=_parse_documentation(data.get("documentation")),
    )


def _parse_custom_element(data: dict[str, Any]) -> CustomElement:
    return CustomElement(
        id=data["id"],
        name=data.get("name", ""),
        description=data.get("description", ""),
        metadata=data.get("metadata", ""),
        tags=_tags(data.get("tags")),
        url=data.get("url", ""),
        properties=_properties(data.get("properties")),
        perspectives=_perspectives(data.get("perspectives")),
        group=data.get("group", ""),
    )


def _parse_relationship(data: dict[str, Any]) -> Relationship:
    return Relationship(
        id=data.get("id", ""),
        source_id=data["sourceId"],
        destination_id=data["destinationId"],
        description=data.get("description", ""),
        technology=data.get("technology", ""),
        tags=_tags(data.get("tags")),
        url=data.get("url", ""),
        linked_relationship_id=data.get("linkedRelationshipId", ""),
        properties=_properties(data.get("properties")),
        perspectives=_perspectives(data.get("perspectives")),
    )


def _parse_health_checks(raw: list[dict[str, Any]] | None) -> list[HttpHealthCheck]:
    if not raw:
        return []
    return [
        HttpHealthCheck(
            name=h.get("name", ""),
            url=h.get("url", ""),
            interval=int(h.get("interval", 60)),
            timeout=int(h.get("timeout", 0)),
            headers=_properties(h.get("headers")),
        )
        for h in raw
    ]


def _parse_software_system_instance(data: dict[str, Any]) -> SoftwareSystemInstance:
    return SoftwareSystemInstance(
        id=data["id"],
        software_system_id=data.get("softwareSystemId", ""),
        instance_id=int(data.get("instanceId", 1)),
        environment=data.get("environment", ""),
        deployment_groups=data.get("deploymentGroups", []),
        health_checks=_parse_health_checks(data.get("healthChecks")),
        tags=_tags(data.get("tags")),
        url=data.get("url", ""),
        properties=_properties(data.get("properties")),
        perspectives=_perspectives(data.get("perspectives")),
    )


def _parse_container_instance(data: dict[str, Any]) -> ContainerInstance:
    return ContainerInstance(
        id=data["id"],
        container_id=data.get("containerId", ""),
        instance_id=int(data.get("instanceId", 1)),
        environment=data.get("environment", ""),
        deployment_groups=data.get("deploymentGroups", []),
        health_checks=_parse_health_checks(data.get("healthChecks")),
        tags=_tags(data.get("tags")),
        url=data.get("url", ""),
        properties=_properties(data.get("properties")),
        perspectives=_perspectives(data.get("perspectives")),
    )


def _parse_infrastructure_node(
    data: dict[str, Any], parent_id: str = ""
) -> InfrastructureNode:
    return InfrastructureNode(
        id=data["id"],
        name=data.get("name", ""),
        description=data.get("description", ""),
        technology=data.get("technology", ""),
        tags=_tags(data.get("tags")),
        url=data.get("url", ""),
        properties=_properties(data.get("properties")),
        perspectives=_perspectives(data.get("perspectives")),
        group=data.get("group", ""),
        parent_id=parent_id,
        icon=data.get("icon", ""),
    )


def _parse_deployment_node(data: dict[str, Any], parent_id: str = "") -> DeploymentNode:
    node_id = data["id"]
    children = [
        _parse_deployment_node(c, parent_id=node_id) for c in data.get("children", [])
    ]
    infrastructure_nodes = [
        _parse_infrastructure_node(n, parent_id=node_id)
        for n in data.get("infrastructureNodes", [])
    ]
    software_system_instances = [
        _parse_software_system_instance(i)
        for i in data.get("softwareSystemInstances", [])
    ]
    container_instances = [
        _parse_container_instance(i) for i in data.get("containerInstances", [])
    ]
    return DeploymentNode(
        id=node_id,
        name=data.get("name", ""),
        description=data.get("description", ""),
        technology=data.get("technology", ""),
        instances=str(data.get("instances", "1")),
        environment=data.get("environment", ""),
        tags=_tags(data.get("tags")),
        url=data.get("url", ""),
        properties=_properties(data.get("properties")),
        perspectives=_perspectives(data.get("perspectives")),
        group=data.get("group", ""),
        parent_id=parent_id,
        icon=data.get("icon", ""),
        children=children,
        infrastructure_nodes=infrastructure_nodes,
        software_system_instances=software_system_instances,
        container_instances=container_instances,
        deployment_groups=data.get("deploymentGroups", []),
    )


_RANK_MAP: dict[str, RankDirection] = {
    "TopBottom": RankDirection.TOP_BOTTOM,
    "BottomTop": RankDirection.BOTTOM_TOP,
    "LeftRight": RankDirection.LEFT_RIGHT,
    "RightLeft": RankDirection.RIGHT_LEFT,
}


def _parse_auto_layout(data: dict[str, Any] | None) -> AutomaticLayout | None:
    if data is None:
        return None
    rank_dir = _RANK_MAP.get(data.get("rankDirection", ""), RankDirection.TOP_BOTTOM)
    return AutomaticLayout(
        rank_direction=rank_dir,
        rank_separation=int(data.get("rankSeparation", 300)),
        node_separation=int(data.get("nodeSeparation", 300)),
        edge_separation=int(data.get("edgeSeparation", 0)),
        vertices=bool(data.get("vertices", False)),
    )


def _vertices(raw: Any) -> list[Vertex]:
    """A line's bend points, skipping any entry without numeric x and y."""
    if not isinstance(raw, list):
        return []
    return [
        Vertex(x=int(v["x"]), y=int(v["y"]))
        for v in raw
        if isinstance(v, dict)
        and isinstance(v.get("x"), int | float)
        and isinstance(v.get("y"), int | float)
    ]


def _parse_relationship_view(data: dict[str, Any]) -> RelationshipView:
    return RelationshipView(
        id=data.get("id", ""),
        description=data.get("description", ""),
        url=data.get("url", ""),
        order=str(data.get("order", "")),
        response=data.get("response"),
        vertices=_vertices(data.get("vertices")),
        properties=_properties(data.get("properties")),
        title=data.get("title", ""),
        link=data.get("link"),
        link_element=data.get("linkElement"),
    )


def _parse_animation(data: dict[str, Any], order: int) -> Animation:
    return Animation(
        order=order,
        element_ids=data.get("elements", []),
        relationship_ids=data.get("relationships", []),
    )


def _filter_mode(raw: str | None) -> FilterMode | None:
    if raw == FilterMode.INCLUDE.value:
        return FilterMode.INCLUDE
    if raw == FilterMode.EXCLUDE.value:
        return FilterMode.EXCLUDE
    return None


def _positioned(data: dict[str, Any]) -> list[ViewElement]:
    """The view's elements that Structurizr placed, with their x and y.

    None at all when Structurizr itself would lay the view out afresh, as
    ``structurizr-diagram.js`` decides it: the view asks for automatic
    layout, or every element sits at 0,0 — which is what the Java library
    writes for a view nobody arranged. Taken at face value, that stacks
    every box on one spot.
    """
    raw = data.get("elements", [])
    placed = [
        ViewElement(id=str(e["id"]), x=int(e["x"]), y=int(e["y"]))
        for e in raw
        if isinstance(e, dict)
        and "id" in e
        and isinstance(e.get("x"), int | float)
        and isinstance(e.get("y"), int | float)
    ]
    if data.get("automaticLayout") or all(e.x == 0 and e.y == 0 for e in placed):
        return []
    return placed


def _parse_view(data: dict[str, Any], view_type: ViewType) -> View:
    included_ids = [e["id"] for e in data.get("elements", [])]
    include_all = "*" in data.get("includes", [])
    relationship_views = [
        _parse_relationship_view(r) for r in data.get("relationships", [])
    ]
    animations = [
        _parse_animation(a, i + 1) for i, a in enumerate(data.get("animations", []))
    ]
    return View(
        type=view_type,
        key=data.get("key", ""),
        element_id=data.get(
            "softwareSystemId", data.get("containerId", data.get("elementId", ""))
        ),
        title=data.get("title", ""),
        description=data.get("description", ""),
        # Listed elements are the whole view; only a wildcard adds the rest.
        include_all=include_all,
        included_ids=included_ids,
        excluded_ids=[str(e) for e in data.get("excludes", [])],
        excluded_relationship_ids=[
            str(r) for r in data.get("excludedRelationships", [])
        ],
        excluded_instance_pairs=[
            (str(pair[0]), str(pair[1]))
            for pair in data.get("excludedInstanceRelationships", [])
            if isinstance(pair, list) and len(pair) == 2
        ],
        auto_layout=_parse_auto_layout(data.get("automaticLayout")),
        order=int(data.get("order", 0)),
        properties=_properties(data.get("properties")),
        relationship_views=relationship_views,
        element_views=_positioned(data),
        animations=animations,
        owner=data.get("owner", ""),
        disable_automatic_layout=bool(data.get("disableAutomaticLayout", False)),
        environment=data.get("environment", ""),
        external_boundaries_visible=bool(data.get("externalBoundariesVisible", False)),
        base_view_key=data.get("baseViewKey", ""),
        filter_mode=_filter_mode(data.get("mode")),
        filter_tags=_tags(",".join(data.get("tags", [])))
        if isinstance(data.get("tags"), list)
        else _tags(data.get("tags")),
        content=data.get("content", ""),
        content_light=data.get("contentLight", ""),
        content_dark=data.get("contentDark", ""),
        content_type=data.get("contentType", ""),
        # Defaults follow structurizr-core: these two are true unless the
        # workspace says otherwise.
        enterprise_boundary_visible=bool(data.get("enterpriseBoundaryVisible", True)),
        merge_from_remote=bool(data.get("mergeFromRemote", True)),
        external_software_system_boundaries_visible=bool(
            data.get("externalSoftwareSystemBoundariesVisible", False)
        ),
        container_id=data.get("containerId", ""),
        external_container_boundaries_visible=bool(
            data.get("externalContainerBoundariesVisible", False)
        ),
        generated_key=bool(data.get("generatedKey", False)),
        dimensions=_parse_dimensions(data.get("dimensions")),
    )


def _parse_dimensions(data: dict[str, Any] | None) -> Dimensions | None:
    """Parse a view's canvas size, absent in most workspaces."""
    if not data:
        return None
    return Dimensions(
        width=int(data.get("width", 0)), height=int(data.get("height", 0))
    )


def _parse_branding(data: dict[str, Any] | None) -> Branding | None:
    if not data:
        return None
    font = data.get("font") or {}
    if isinstance(font, str):  # pre-Font exports stored a bare family name
        font = {"name": font}
    return Branding(
        font=Font(name=font.get("name", ""), url=font.get("url", "")),
        logo=data.get("logo", ""),
    )


def _parse_configuration(data: dict[str, Any] | None) -> Configuration:
    if not data:
        return Configuration()
    styles_data = data.get("styles", {})
    element_styles = [
        element_style_from_json(s) for s in styles_data.get("elements", [])
    ]
    relationship_styles = [
        relationship_style_from_json(s) for s in styles_data.get("relationships", [])
    ]
    terminology_data = data.get("terminology", {})
    default_terminology = Terminology()
    terminology = Terminology(
        enterprise=terminology_data.get("enterprise", default_terminology.enterprise),
        person=terminology_data.get("person", default_terminology.person),
        software_system=terminology_data.get(
            "softwareSystem", default_terminology.software_system
        ),
        container=terminology_data.get("container", default_terminology.container),
        component=terminology_data.get("component", default_terminology.component),
        code=terminology_data.get("code", default_terminology.code),
        deployment_node=terminology_data.get(
            "deploymentNode", default_terminology.deployment_node
        ),
        infrastructure_node=terminology_data.get(
            "infrastructureNode", default_terminology.infrastructure_node
        ),
        relationship=terminology_data.get(
            "relationship", default_terminology.relationship
        ),
    )
    return Configuration(
        styles=Styles(
            element_styles=element_styles, relationship_styles=relationship_styles
        ),
        themes=data.get("themes", []),
        terminology=terminology,
        default_view=data.get("defaultView", ""),
        last_saved_view=data.get("lastSavedView", ""),
        metadata_symbols=data.get("metadataSymbols", ""),
        properties=_properties(data.get("properties")),
        branding=_parse_branding(data.get("branding")),
        generators_and_exporters=_properties(data.get("generatorsAndExporters")),
    )


def _format(raw: str | None) -> Format:
    if raw == Format.ASCIIDOC.value:
        return Format.ASCIIDOC
    return Format.MARKDOWN


def _parse_documentation(data: dict[str, Any] | None) -> Documentation:
    if not data:
        return Documentation()
    sections = [
        Section(
            content=s.get("content", ""),
            format=_format(s.get("format")),
            title=s.get("title", ""),
            filename=s.get("filename", ""),
            order=int(s.get("order", 0)),
            element_id=str(s.get("elementId", "")),
        )
        for s in data.get("sections", [])
    ]
    decisions = [
        Decision(
            id=str(d.get("id", "")),
            title=d.get("title", ""),
            date=d.get("date", ""),
            status=d.get("status", ""),
            content=d.get("content", ""),
            format=_format(d.get("format")),
            element_id=str(d.get("elementId", "")),
            links=[
                DecisionLink(
                    id=str(link.get("id", "")), description=link.get("description", "")
                )
                for link in d.get("links", [])
            ],
        )
        for d in data.get("decisions", [])
    ]
    images = [
        Image(
            name=img.get("name", ""),
            content=img.get("content", ""),
            type=img.get("type", ""),
        )
        for img in data.get("images", [])
    ]
    return Documentation(sections=sections, decisions=decisions, images=images)


def parse_json(source: str) -> Workspace:
    """Parse a Structurizr JSON string and return a Workspace."""
    data = json.loads(source)
    return _parse_json_dict(data)


def parse_json_file(path: str | Path) -> Workspace:
    """Read a .json file and parse it."""
    return parse_json(Path(path).read_text(encoding="utf-8"))


def _parse_workspace_configuration(
    data: dict[str, Any] | None,
) -> WorkspaceConfiguration:
    if not data:
        return WorkspaceConfiguration()
    return WorkspaceConfiguration(
        scope=data.get("scope", ""),
        visibility=data.get("visibility", ""),
        users=[
            User(username=u.get("username", ""), role=u.get("role", "read"))
            for u in data.get("users", [])
        ],
    )


def _parse_json_dict(data: dict[str, Any]) -> Workspace:
    ws_data = data.get("workspace", data)
    model_data = ws_data.get("model", {})
    views_data = ws_data.get("views", {})

    people = [_parse_person(p) for p in model_data.get("people", [])]
    software_systems = [
        _parse_software_system(s) for s in model_data.get("softwareSystems", [])
    ]
    custom_elements = [
        _parse_custom_element(c) for c in model_data.get("customElements", [])
    ]
    deployment_nodes = [
        _parse_deployment_node(n) for n in model_data.get("deploymentNodes", [])
    ]
    deployment_environments = list(model_data.get("deploymentEnvironments", []))

    relationships: list[Relationship] = [
        _parse_relationship(r) for r in model_data.get("relationships", [])
    ]
    replicas: list[Relationship] = []
    for source, from_instance in _relationship_sources(model_data):
        for raw in source.get("relationships", []):
            relationship = _parse_relationship({**raw, "sourceId": source["id"]})
            if from_instance and relationship.linked_relationship_id:
                # A copy of the model's own relationship, which c4studio
                # derives (see models/replication.py) rather than stores.
                replicas.append(relationship)
            else:
                relationships.append(relationship)

    view_set = ViewSet(
        system_landscape_views=[
            _parse_view(v, ViewType.SYSTEM_LANDSCAPE)
            for v in views_data.get("systemLandscapeViews", [])
        ],
        system_context_views=[
            _parse_view(v, ViewType.SYSTEM_CONTEXT)
            for v in views_data.get("systemContextViews", [])
        ],
        container_views=[
            _parse_view(v, ViewType.CONTAINER)
            for v in views_data.get("containerViews", [])
        ],
        component_views=[
            _parse_view(v, ViewType.COMPONENT)
            for v in views_data.get("componentViews", [])
        ],
        dynamic_views=[
            _parse_view(v, ViewType.DYNAMIC) for v in views_data.get("dynamicViews", [])
        ],
        deployment_views=[
            _parse_view(v, ViewType.DEPLOYMENT)
            for v in views_data.get("deploymentViews", [])
        ],
        custom_views=[
            _parse_view(v, ViewType.CUSTOM) for v in views_data.get("customViews", [])
        ],
        image_views=[
            _parse_view(v, ViewType.IMAGE) for v in views_data.get("imageViews", [])
        ],
        filtered_views=[
            _parse_view(v, ViewType.FILTERED)
            for v in views_data.get("filteredViews", [])
        ],
        configuration=_parse_configuration(views_data.get("configuration")),
    )

    enterprise_data = model_data.get("enterprise")
    enterprise = (
        Enterprise(name=enterprise_data.get("name", ""))
        if isinstance(enterprise_data, dict)
        else None
    )

    workspace_model = Model(
        people=people,
        software_systems=software_systems,
        custom_elements=custom_elements,
        relationships=relationships,
        deployment_nodes=deployment_nodes,
        deployment_environments=deployment_environments,
        enterprise=enterprise,
        properties=_properties(model_data.get("properties")),
    )

    workspace = Workspace(
        name=ws_data.get("name", ""),
        description=ws_data.get("description", ""),
        model=workspace_model,
        views=view_set,
        id=str(ws_data.get("id", "")),
        version=int(ws_data.get("version", 1)),
        revision=int(ws_data.get("revision", 1)),
        last_modified_date=ws_data.get("lastModifiedDate", ""),
        last_modified_by=ws_data.get(
            "lastModifiedUser", ws_data.get("lastModifiedBy", "")
        ),
        created_date=ws_data.get("createdDate", ""),
        created_by=ws_data.get("createdUser", ws_data.get("createdBy", "")),
        documentation=_parse_documentation(ws_data.get("documentation")),
        workspace_configuration=_parse_workspace_configuration(
            ws_data.get("configuration")
        ),
        properties=_properties(ws_data.get("properties")),
    )
    _exclude_unlisted_relationships(workspace, replicas)
    _size_positioned_elements(workspace)
    branding = workspace.views.configuration.branding
    # Structurizr writes an empty one into workspaces that never had any.
    if branding and (branding.logo or branding.font.name):
        message = branding_message(branding)
        workspace.diagnostics.append(
            Diagnostic(message=message, severity=Severity.WARNING, code=DEPRECATED)
        )
        workspace.parse_warnings.append(message)
    return workspace


def _relationship_sources(
    model_data: dict[str, Any],
) -> Iterator[tuple[dict[str, Any], bool]]:
    """Every element that may hold relationships, and if it is an instance."""
    for key in ("people", "customElements"):
        for element in model_data.get(key, []):
            yield element, False
    for system in model_data.get("softwareSystems", []):
        yield system, False
        for container in system.get("containers", []):
            yield container, False
            for component in container.get("components", []):
                yield component, False
    nodes = list(model_data.get("deploymentNodes", []))
    while nodes:
        node = nodes.pop(0)
        yield node, False
        for infrastructure in node.get("infrastructureNodes", []):
            yield infrastructure, False
        for key in ("softwareSystemInstances", "containerInstances"):
            for instance in node.get(key, []):
                yield instance, True
        nodes[:0] = node.get("children", [])


def _exclude_unlisted_relationships(
    workspace: Workspace, replicas: list[Relationship]
) -> None:
    """Leave out of each view what its own list of relationships leaves out.

    Structurizr writes the relationships a view shows; c4studio draws every
    one between the view's elements except those excluded. So one between
    two listed elements that the view does not list was excluded there, and
    came back when such a workspace was opened here (PP-349). A view that
    lists none says nothing: they are left out of the file when empty.

    Args:
        workspace: The workspace, whose views are updated.
        replicas: The relationships between instances in the file, which
            the workspace does not hold.
    """
    known = {r.id: r for r in (*workspace.relationships, *replicas) if r.id}
    for view in workspace.views:
        listed = [
            known[r.id] for r in view.relationship_views if r.id and r.id in known
        ]
        if not listed or view.include_all or view.type == ViewType.DYNAMIC:
            continue
        ids = {r.id for r in listed}
        pairs = {(r.source_id, r.destination_id) for r in listed}
        members = set(view.included_ids)
        for relationship in workspace.relationships:
            pair = (relationship.source_id, relationship.destination_id)
            if relationship.id in ids or not members.issuperset(pair):
                continue
            # An implied one is drawn by lifting the one it came from, and
            # stands for every relationship between its two elements.
            linked = relationship.linked_relationship_id
            excluded = linked or relationship.id
            if (
                excluded
                and not (linked and pair in pairs)
                and excluded not in view.excluded_relationship_ids
            ):
                view.excluded_relationship_ids.append(excluded)
        if view.type == ViewType.DEPLOYMENT and replicas:
            view.excluded_instance_pairs.extend(
                pair
                for pair in dict.fromkeys(
                    r.pair
                    for r in replicated_relationships(
                        workspace, view.environment, members
                    )
                )
                if pair not in pairs and pair not in view.excluded_instance_pairs
            )


#: structurizr-ui.js's default element style: what every box measures
#: unless a style says otherwise, and so what the stored x/y were laid out
#: around.
STRUCTURIZR_ELEMENT_SIZE = (450, 300)

#: structurizr-ui.js's default element ``fontSize``: the description's size,
#: with the name drawn at 1.4 times it and the metadata at 0.7.
STRUCTURIZR_FONT_SIZE = 24

_KIND_TAGS: tuple[tuple[type, str], ...] = (
    (Person, "Person"),
    (SoftwareSystem, "Software System"),
    (Container, "Container"),
    (Component, "Component"),
    (InfrastructureNode, "Infrastructure Node"),
)


def _size_positioned_elements(workspace: Workspace) -> None:
    """Give every element Structurizr placed the size it placed it at (PP-220).

    A JSON layout's coordinates are top-left corners of Structurizr's boxes,
    450x300 unless an element style sizes them. Drawn at c4studio's own
    smaller size they would sit apart with lines meeting them off-centre.
    The text gets Structurizr's size too (PP-228), 24px unless a style's
    ``fontSize`` says otherwise: c4studio's own 10px reads as an empty box
    at that scale.
    Deployment nodes are left unsized: they are boundaries here, fitted
    around their contents, as Structurizr draws them.

    Only the workspace's own styles are consulted. A remote theme is never
    fetched while parsing, so a theme that resizes elements is not seen.
    """
    styles = workspace.views.configuration.styles.element_styles
    for view in workspace.views:
        for view_element in view.element_views:
            element = workspace.find_element(view_element.id)
            if isinstance(element, DeploymentNode):
                continue
            tags = {"Element", *(getattr(element, "tags", None) or [])}
            tags.update(tag for kind, tag in _KIND_TAGS if isinstance(element, kind))
            width, height = STRUCTURIZR_ELEMENT_SIZE
            font_size = STRUCTURIZR_FONT_SIZE
            # Declaration order, later matches overriding, as Structurizr.
            for style in styles:
                if style.tag in tags:
                    width = style.width or width
                    height = style.height or height
                    font_size = style.font_size or font_size
            view_element.width, view_element.height = width, height
            view_element.font_size = font_size
