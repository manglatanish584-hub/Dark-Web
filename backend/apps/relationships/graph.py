"""Build an explainable, non-attribution graph from existing database records.

Edges are derived strictly from existing ``Relationship`` rows; no links are
invented and duplicate source/target/type pairs are suppressed. Nodes come from
the four intelligence entity models. All connections represent possible
associations requiring analyst review, never identity or attribution proof.
"""

from rest_framework import serializers

from apps.actors.models import ThreatActor
from apps.common import ConfidenceLevel
from apps.intelligence.models import Activity, Evidence, Indicator

from .models import Relationship, RelationshipType

MAX_NODES_PER_TYPE = 500

GRAPH_DISCLAIMER = (
    "Graph edges show existing public/fictional associations only. They are NOT "
    "proof of identity, attribution, or any real-world link; analyst review is required."
)
EDGE_ASSOCIATION_NOTICE = (
    "Possible association only; not proof of identity or attribution."
)


class GraphQuerySerializer(serializers.Serializer):
    """Validate optional graph query filters."""

    relationship_type = serializers.ChoiceField(
        choices=RelationshipType.values, required=False
    )
    confidence_level = serializers.ChoiceField(
        choices=ConfidenceLevel.values, required=False
    )
    actor = serializers.IntegerField(min_value=1, required=False)
    indicator = serializers.IntegerField(min_value=1, required=False)
    activity = serializers.IntegerField(min_value=1, required=False)
    evidence = serializers.IntegerField(min_value=1, required=False)


def node_id(entity_type, pk):
    """Namespace IDs so different models never collide in a graph client."""
    return f"{entity_type}:{pk}"


def evidence_reference(ev):
    """Return a minimal safe evidence reference, or None when absent."""
    if ev is None:
        return None
    return {
        "id": node_id("evidence", ev.pk),
        "title": ev.title,
        "source_name": ev.source_name,
        "data_classification": ev.data_classification,
    }


def _format_date(value):
    return value.isoformat() if value is not None else None


def build_nodes():
    """Build graph nodes for actors, indicators, activities and evidence."""
    nodes = []
    truncated = False

    actor_qs = ThreatActor.objects.all().order_by("pk")
    truncated = truncated or actor_qs.count() > MAX_NODES_PER_TYPE
    for obj in actor_qs[:MAX_NODES_PER_TYPE]:
        nodes.append(
            {
                "id": node_id("actor", obj.pk),
                "type": "actor",
                "label": obj.name,
                "aliases": obj.aliases,
                "confidence_level": obj.confidence_level,
                "description": obj.description,
                "created_at": _format_date(obj.created_at.date()),
            }
        )

    indicator_qs = Indicator.objects.all().order_by("pk")
    truncated = truncated or indicator_qs.count() > MAX_NODES_PER_TYPE
    for obj in indicator_qs[:MAX_NODES_PER_TYPE]:
        nodes.append(
            {
                "id": node_id("indicator", obj.pk),
                "type": "indicator",
                "label": obj.value,
                "value": obj.value,
                "indicator_type": obj.indicator_type,
                "confidence_level": obj.confidence_level,
                "first_seen": _format_date(obj.first_seen),
                "last_seen": _format_date(obj.last_seen),
            }
        )

    activity_qs = Activity.objects.all().order_by("pk")
    truncated = truncated or activity_qs.count() > MAX_NODES_PER_TYPE
    for obj in activity_qs[:MAX_NODES_PER_TYPE]:
        nodes.append(
            {
                "id": node_id("activity", obj.pk),
                "type": "activity",
                "label": obj.title,
                "title": obj.title,
                "activity_type": obj.activity_type,
                "event_date": _format_date(obj.event_date),
            }
        )

    evidence_qs = Evidence.objects.all().order_by("pk")
    truncated = truncated or evidence_qs.count() > MAX_NODES_PER_TYPE
    for obj in evidence_qs[:MAX_NODES_PER_TYPE]:
        nodes.append(
            {
                "id": node_id("evidence", obj.pk),
                "type": "evidence",
                "label": obj.title,
                "title": obj.title,
                "source_name": obj.source_name,
                "data_classification": obj.data_classification,
                "collected_at": _format_date(obj.collected_at.date()),
            }
        )

    return nodes, truncated


def _edge_endpoints(rel):
    """Choose two real FK endpoints; never fabricate a missing entity."""
    present = [
        (kind, obj)
        for kind, obj, fk in (
            ("actor", rel.actor, rel.actor_id),
            ("indicator", rel.indicator, rel.indicator_id),
            ("activity", rel.activity, rel.activity_id),
        )
        if fk is not None and obj is not None
    ]

    if len(present) >= 2:
        source_kind, source_obj = present[0]
        target_kind, target_obj = present[1]
        extra = [node_id(kind, obj.pk) for kind, obj in present[2:]]
        return node_id(source_kind, source_obj.pk), node_id(target_kind, target_obj.pk), extra

    # A single entity linked to an evidence record is still a real FK edge.
    if len(present) == 1 and rel.evidence_id and rel.evidence is not None:
        source_kind, source_obj = present[0]
        return (
            node_id(source_kind, source_obj.pk),
            node_id("evidence", rel.evidence.pk),
            [],
        )

    return None


def build_graph(filters=None):
    """Return a graph payload built only from existing Relationship rows."""
    nodes, truncated = build_nodes()
    node_ids = {node["id"] for node in nodes}

    queryset = Relationship.objects.select_related(
        "actor", "indicator", "activity", "evidence"
    ).order_by("pk")

    fk_filters = {"actor", "indicator", "activity", "evidence"}
    for name, value in (filters or {}).items():
        if value not in (None, ""):
            field = f"{name}_id" if name in fk_filters else name
            queryset = queryset.filter(**{field: value})

    edges = []
    seen = set()
    duplicate_edges_skipped = 0
    skipped_without_endpoints = 0

    for rel in queryset:
        endpoints = _edge_endpoints(rel)
        if endpoints is None:
            skipped_without_endpoints += 1
            continue
        source, target, extra = endpoints
        if source not in node_ids or target not in node_ids:
            skipped_without_endpoints += 1
            continue

        key = (source, target, rel.relationship_type)
        if key in seen:
            duplicate_edges_skipped += 1
            continue
        seen.add(key)

        edges.append(
            {
                "id": node_id("relationship", rel.pk),
                "source": source,
                "target": target,
                "relationship_type": rel.relationship_type,
                "label": f"{rel.relationship_type} (association only)",
                "confidence_level": rel.confidence_level,
                "description": rel.description,
                "evidence_id": (
                    node_id("evidence", rel.evidence_id)
                    if rel.evidence_id and rel.evidence is not None
                    else None
                ),
                "evidence": evidence_reference(rel.evidence),
                "linked_entities": extra,
                "association_notice": EDGE_ASSOCIATION_NOTICE,
                "requires_analyst_review": True,
            }
        )

    evidence_classifications = {
        node["data_classification"]
        for node in nodes
        if node["type"] == "evidence"
    }

    return {
        "disclaimer": GRAPH_DISCLAIMER,
        "nodes": nodes,
        "edges": edges,
        "meta": {
            "node_count": len(nodes),
            "edge_count": len(edges),
            "duplicate_edges_skipped": duplicate_edges_skipped,
            "skipped_edges_without_endpoints": skipped_without_endpoints,
            "all_evidence_simulated": evidence_classifications <= {"simulated"},
            "truncated": truncated,
            "requires_analyst_review": True,
        },
    }
