"""Compose a defensive intelligence report from existing database records.

The builder never invents relationships, evidence or identities. It reuses the
graph, timeline and TF-IDF similarity engines so every included association is
traceable to stored records and carries a non-attribution disclaimer.
"""

from django.utils import timezone

from apps.actors.models import ThreatActor
from apps.analysis.similarity import (
    ASSOCIATION_DISCLAIMER,
    RESULT_NOTE,
    suggest_associations,
)
from apps.common import DataClassification
from apps.intelligence.models import Activity, Evidence, Indicator
from apps.intelligence.timeline import build_timeline
from apps.relationships.graph import (
    EDGE_ASSOCIATION_NOTICE,
    _edge_endpoints,
    build_graph,
    evidence_reference,
    node_id,
)
from apps.relationships.models import Relationship

from .models import REPORT_DISCLAIMER

MAX_RECORDS_PER_TYPE = 500


def _iso(value):
    if value is None:
        return None
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value)


def _date_iso(value):
    if value is None:
        return None
    if hasattr(value, "date"):
        return value.date().isoformat()
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value)[:10]


def _related_evidence_ids(actor=None, indicator=None, activity=None, relationships=None):
    """Collect only real Evidence PKs linked to the given entities."""
    ids = set()
    for rel in relationships or []:
        if rel.evidence_id:
            ids.add(rel.evidence_id)
    if activity is not None:
        ids.update(ev.pk for ev in activity.evidence.all())
    return ids


def _build_scope(params):
    """Return bounded ORM objects belonging to the requested report scope."""
    actors = list(ThreatActor.objects.order_by("pk")[:MAX_RECORDS_PER_TYPE])
    indicators = list(Indicator.objects.order_by("pk")[:MAX_RECORDS_PER_TYPE])
    activities = list(
        Activity.objects.prefetch_related("actors", "indicators", "evidence")
        .order_by("pk")[:MAX_RECORDS_PER_TYPE]
    )
    evidence_items = list(Evidence.objects.order_by("pk")[:MAX_RECORDS_PER_TYPE])
    relationships = list(
        Relationship.objects.select_related("actor", "indicator", "activity", "evidence")
        .order_by("pk")[: MAX_RECORDS_PER_TYPE * 2]
    )

    start_date = params.get("start_date")
    end_date = params.get("end_date")
    if start_date or end_date:
        activities = [
            act
            for act in activities
            if (start_date is None or act.event_date >= start_date)
            and (end_date is None or act.event_date <= end_date)
        ]

    focus = {
        "actor": {params["actor"]} if params.get("actor") else set(),
        "indicator": {params["indicator"]} if params.get("indicator") else set(),
        "activity": {params["activity"]} if params.get("activity") else set(),
        "evidence": {params["evidence"]} if params.get("evidence") else set(),
    }
    has_focus = any(focus.values()) or bool(start_date or end_date)

    if has_focus:
        actor_ids = set(focus["actor"])
        indicator_ids = set(focus["indicator"])
        activity_ids = set(focus["activity"])
        evidence_ids = set(focus["evidence"])

        # Two passes propagate through real FK and M2M links only.
        for _ in range(2):
            for rel in relationships:
                if (
                    (rel.actor_id and rel.actor_id in actor_ids)
                    or (rel.indicator_id and rel.indicator_id in indicator_ids)
                    or (rel.activity_id and rel.activity_id in activity_ids)
                    or (rel.evidence_id and rel.evidence_id in evidence_ids)
                ):
                    if rel.actor_id:
                        actor_ids.add(rel.actor_id)
                    if rel.indicator_id:
                        indicator_ids.add(rel.indicator_id)
                    if rel.activity_id:
                        activity_ids.add(rel.activity_id)
                    if rel.evidence_id:
                        evidence_ids.add(rel.evidence_id)

            for act in activities:
                linked_actors = {a.pk for a in act.actors.all()}
                linked_indicators = {i.pk for i in act.indicators.all()}
                linked_evidence = {e.pk for e in act.evidence.all()}
                if (
                    act.pk in activity_ids
                    or linked_actors & actor_ids
                    or linked_indicators & indicator_ids
                    or linked_evidence & evidence_ids
                ):
                    activity_ids.add(act.pk)
                    actor_ids.update(linked_actors)
                    indicator_ids.update(linked_indicators)
                    evidence_ids.update(linked_evidence)

        actors = [obj for obj in actors if obj.pk in actor_ids]
        indicators = [obj for obj in indicators if obj.pk in indicator_ids]
        activities = [obj for obj in activities if obj.pk in activity_ids]
        evidence_items = [obj for obj in evidence_items if obj.pk in evidence_ids]

    actor_pks = {obj.pk for obj in actors}
    indicator_pks = {obj.pk for obj in indicators}
    activity_pks = {obj.pk for obj in activities}
    evidence_pks = {obj.pk for obj in evidence_items}

    # Only relationships whose real linked entities are in scope.
    relationships = [
        rel
        for rel in relationships
        if (rel.actor_id is None or rel.actor_id in actor_pks)
        and (rel.indicator_id is None or rel.indicator_id in indicator_pks)
        and (rel.activity_id is None or rel.activity_id in activity_pks)
        and (rel.evidence_id is None or rel.evidence_id in evidence_pks)
    ]

    if has_focus:
        # Any evidence cited by included entities must appear in the evidence list.
        cited = set()
        for act in activities:
            cited.update(ev.pk for ev in act.evidence.all())
        for rel in relationships:
            if rel.evidence_id:
                cited.add(rel.evidence_id)
        if cited - evidence_pks:
            evidence_items = [
                obj for obj in Evidence.objects.order_by("pk")[:MAX_RECORDS_PER_TYPE]
                if obj.pk in evidence_pks | cited
            ]
            evidence_pks = {obj.pk for obj in evidence_items}

    return {
        "actors": actors,
        "indicators": indicators,
        "activities": activities,
        "evidence": evidence_items,
        "relationships": relationships,
        "has_focus": has_focus,
    }


def _similarity_section(params, scope):
    """Run the existing TF-IDF similarity engine on a safe focal record."""
    focal = None
    for key in ("actor", "indicator", "activity", "evidence"):
        if params.get(key):
            focal = (key, params[key])
            break
    if focal is None:
        if scope["actors"]:
            focal = ("actor", scope["actors"][0].pk)
        elif scope["activities"]:
            focal = ("activity", scope["activities"][0].pk)
        elif scope["indicators"]:
            focal = ("indicator", scope["indicators"][0].pk)
        elif scope["evidence"]:
            focal = ("evidence", scope["evidence"][0].pk)

    common = {
        "analysis_type": "tfidf_cosine_similarity",
        "disclaimer": ASSOCIATION_DISCLAIMER,
        "association_notice": RESULT_NOTE,
        "requires_analyst_review": True,
        "classification": "possible_association",
    }
    if focal is None:
        return {**common, "query": None, "results": [], "total_suggestions": 0}

    try:
        payload = suggest_associations(
            focal[0],
            focal[1],
            top_k=params.get("top_k", 5),
            min_score=params.get("min_score", 0.05),
        )
    except Exception:
        # Missing focal record or empty corpus should never break report generation.
        return {**common, "query": None, "results": [], "total_suggestions": 0}

    payload["association_notice"] = RESULT_NOTE
    payload["classification"] = "possible_association"
    return payload


def _scoped_graph(scope):
    """Reuse build_graph and restrict it to the report's real relationship rows."""
    graph = build_graph()
    if not scope["has_focus"]:
        return graph

    allowed_edges = {f"relationship:{rel.pk}" for rel in scope["relationships"]}
    allowed_nodes = set()
    for rel in scope["relationships"]:
        endpoints = _edge_endpoints(rel)
        if endpoints:
            allowed_nodes.update(endpoints[:2])
            allowed_nodes.update(endpoints[2])

    graph["edges"] = [edge for edge in graph["edges"] if edge["id"] in allowed_edges]
    graph["nodes"] = [node for node in graph["nodes"] if node["id"] in allowed_nodes]
    graph["meta"]["node_count"] = len(graph["nodes"])
    graph["meta"]["edge_count"] = len(graph["edges"])
    graph["meta"]["duplicate_edges_skipped"] = 0
    return graph


def build_report_data(params=None, *, user=None):
    """Build a complete, bounded, non-attribution report payload."""
    params = params or {}
    scope = _build_scope(params)
    title = (params.get("title") or "").strip() or (
        f"Intelligence Summary - {timezone.localdate().isoformat()}"
    )
    report_type = params.get("report_type") or "entity_summary"
    description = (params.get("description") or "").strip()

    actors = scope["actors"]
    indicators = scope["indicators"]
    activities = scope["activities"]
    evidence_items = scope["evidence"]
    relationships = scope["relationships"]

    rels_by_actor = {}
    rels_by_indicator = {}
    rels_by_activity = {}
    rels_by_evidence = {}
    for rel in relationships:
        if rel.actor_id:
            rels_by_actor.setdefault(rel.actor_id, []).append(rel)
        if rel.indicator_id:
            rels_by_indicator.setdefault(rel.indicator_id, []).append(rel)
        if rel.activity_id:
            rels_by_activity.setdefault(rel.activity_id, []).append(rel)
        if rel.evidence_id:
            rels_by_evidence.setdefault(rel.evidence_id, []).append(rel)

    actor_sections = []
    for obj in actors:
        rels = rels_by_actor.get(obj.pk, [])
        evidence_ids = _related_evidence_ids(actor=obj, relationships=rels)
        for act in activities:
            if any(a.pk == obj.pk for a in act.actors.all()):
                evidence_ids.update(ev.pk for ev in act.evidence.all())
        actor_sections.append(
            {
                "id": obj.pk,
                "node_id": node_id("actor", obj.pk),
                "name": obj.name,
                "aliases": obj.aliases,
                "description": obj.description,
                "confidence_level": obj.confidence_level,
                "created_at": _date_iso(obj.created_at),
                "related_indicator_ids": sorted(
                    {rel.indicator_id for rel in rels if rel.indicator_id}
                ),
                "related_activity_ids": sorted(
                    {rel.activity_id for rel in rels if rel.activity_id}
                    | {act.pk for act in activities if any(a.pk == obj.pk for a in act.actors.all())}
                ),
                "evidence_ids": sorted(evidence_ids),
            }
        )

    indicator_sections = []
    for obj in indicators:
        rels = rels_by_indicator.get(obj.pk, [])
        evidence_ids = _related_evidence_ids(indicator=obj, relationships=rels)
        for act in activities:
            if any(i.pk == obj.pk for i in act.indicators.all()):
                evidence_ids.update(ev.pk for ev in act.evidence.all())
        indicator_sections.append(
            {
                "id": obj.pk,
                "node_id": node_id("indicator", obj.pk),
                "indicator_type": obj.indicator_type,
                "value": obj.value,
                "description": obj.description,
                "confidence_level": obj.confidence_level,
                "first_seen": _iso(obj.first_seen),
                "last_seen": _iso(obj.last_seen),
                "related_actor_ids": sorted(
                    {rel.actor_id for rel in rels if rel.actor_id}
                ),
                "related_activity_ids": sorted(
                    {rel.activity_id for rel in rels if rel.activity_id}
                    | {act.pk for act in activities if any(i.pk == obj.pk for i in act.indicators.all())}
                ),
                "evidence_ids": sorted(evidence_ids),
            }
        )

    activity_sections = []
    for obj in activities:
        rels = rels_by_activity.get(obj.pk, [])
        evidence_ids = _related_evidence_ids(activity=obj, relationships=rels)
        activity_sections.append(
            {
                "id": obj.pk,
                "node_id": node_id("activity", obj.pk),
                "title": obj.title,
                "description": obj.description,
                "activity_type": obj.activity_type,
                "event_date": _iso(obj.event_date),
                "actor_ids": sorted({actor.pk for actor in obj.actors.all()}),
                "indicator_ids": sorted({ind.pk for ind in obj.indicators.all()}),
                "evidence_ids": sorted(evidence_ids),
            }
        )

    evidence_sections = []
    for obj in evidence_items:
        evidence_sections.append(
            {
                "id": obj.pk,
                "node_id": node_id("evidence", obj.pk),
                "title": obj.title,
                "source_name": obj.source_name,
                "source_url": obj.source_url,
                "description": obj.description,
                "collected_at": _iso(obj.collected_at),
                "data_classification": obj.data_classification,
                "simulated": obj.data_classification == DataClassification.SIMULATED,
                "referenced_by_relationships": sorted(
                    rel.pk for rel in rels_by_evidence.get(obj.pk, [])
                ),
            }
        )

    relationship_sections = []
    for rel in relationships:
        endpoints = _edge_endpoints(rel)
        if endpoints is None:
            continue
        source, target, _extra = endpoints
        relationship_sections.append(
            {
                "id": rel.pk,
                "node_id": node_id("relationship", rel.pk),
                "source": source,
                "target": target,
                "actor_id": rel.actor_id,
                "indicator_id": rel.indicator_id,
                "activity_id": rel.activity_id,
                "relationship_type": rel.relationship_type,
                "description": rel.description,
                "confidence_level": rel.confidence_level,
                "evidence": evidence_reference(rel.evidence),
                "association_notice": EDGE_ASSOCIATION_NOTICE,
                "requires_analyst_review": True,
            }
        )

    classifications = {obj.data_classification for obj in evidence_items}
    all_simulated = classifications <= {DataClassification.SIMULATED}
    data_classification = (
        DataClassification.SIMULATED
        if all_simulated
        else DataClassification.PUBLIC
    )

    similarity = (
        _similarity_section(params, scope)
        if params.get("include_similarity", True)
        else None
    )
    graph = _scoped_graph(scope) if params.get("include_graph", True) else None
    timeline = (
        build_timeline(
            {
                "start_date": params.get("start_date"),
                "end_date": params.get("end_date"),
            }
        )
        if params.get("include_timeline", True)
        else None
    )

    return {
        "schema_version": "1.0",
        "title": title,
        "report_type": report_type,
        "description": description,
        "generated_at": timezone.now().isoformat(),
        "generated_date": timezone.localdate().isoformat(),
        "generated_by": user.username if user and user.is_authenticated else None,
        "data_classification": data_classification,
        "all_evidence_simulated": all_simulated,
        "disclaimer": REPORT_DISCLAIMER,
        "association_notice": EDGE_ASSOCIATION_NOTICE,
        "requires_analyst_review": True,
        "data_policy": (
            "Only existing public or fictional/simulated records already stored "
            "in the database are used; no external collection or identity tracing."
        ),
        "scope": {
            key: _iso(params.get(key))
            for key in (
                "actor",
                "indicator",
                "activity",
                "evidence",
                "start_date",
                "end_date",
                "top_k",
                "min_score",
            )
            if params.get(key) is not None
        },
        "summary": {
            "actor_count": len(actor_sections),
            "indicator_count": len(indicator_sections),
            "activity_count": len(activity_sections),
            "evidence_count": len(evidence_sections),
            "relationship_count": len(relationship_sections),
            "similarity_finding_count": (
                len(similarity.get("results", [])) if similarity else 0
            ),
        },
        "actors": actor_sections,
        "indicators": indicator_sections,
        "activities": activity_sections,
        "evidence": evidence_sections,
        "relationships": relationship_sections,
        "similarity_findings": similarity,
        "graph": graph,
        "timeline": timeline,
    }
