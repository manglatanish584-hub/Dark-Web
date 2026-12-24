"""Build a chronological timeline from Activity, Indicator and Evidence dates.

Dates are normalized to YYYY-MM-DD, records with missing dates are skipped
safely, and all events are labelled as fictional/simulated associations only.
No attribution or identity claims are made.
"""

from datetime import date as date_type, datetime as datetime_type

from rest_framework import serializers

from apps.common import DataClassification
from apps.relationships.graph import EDGE_ASSOCIATION_NOTICE, evidence_reference, node_id
from .models import Activity, ActivityType, Evidence, Indicator

EVENT_TYPES = (
    "activity",
    "indicator_first_seen",
    "indicator_last_seen",
    "evidence_collected",
)
EVENT_ORDER = {name: index for index, name in enumerate(EVENT_TYPES)}
MAX_EVENTS = 500

TIMELINE_DISCLAIMER = (
    "Chronological view of public/fictional Activity, Indicator and Evidence "
    "dates. Events are associations only, NOT proof of identity or attribution; "
    "analyst review is required."
)


class TimelineQuerySerializer(serializers.Serializer):
    """Validate optional timeline query parameters."""

    event_type = serializers.ChoiceField(choices=EVENT_TYPES, required=False)
    activity_type = serializers.ChoiceField(
        choices=ActivityType.values, required=False
    )
    start_date = serializers.DateField(required=False)
    end_date = serializers.DateField(required=False)
    actor = serializers.IntegerField(min_value=1, required=False)
    indicator = serializers.IntegerField(min_value=1, required=False)
    include_indicators = serializers.BooleanField(required=False, default=True)
    include_evidence = serializers.BooleanField(required=False, default=True)
    ordering = serializers.ChoiceField(
        choices=("date", "-date"), required=False, default="date"
    )

    def validate(self, attrs):
        start = attrs.get("start_date")
        end = attrs.get("end_date")
        if start and end and start > end:
            raise serializers.ValidationError(
                {"end_date": "end_date must be on or after start_date."}
            )
        return attrs


def normalize_date(value):
    """Normalize a date/datetime/ISO string to YYYY-MM-DD, or None if missing."""
    if value in (None, ""):
        return None
    if isinstance(value, datetime_type):
        return value.date().isoformat()
    if isinstance(value, date_type):
        return value.isoformat()
    try:
        return date_type.fromisoformat(str(value)[:10]).isoformat()
    except (TypeError, ValueError):
        return None


def _activity_ref(obj):
    return {"id": obj.pk, "title": obj.title, "activity_type": obj.activity_type}


def _actor_ref(obj):
    return {"id": obj.pk, "name": obj.name}


def _indicator_ref(obj):
    return {
        "id": obj.pk,
        "indicator_type": obj.indicator_type,
        "value": obj.value,
    }


def _classification(evidence_objs):
    classes = {
        ev.data_classification
        for ev in evidence_objs
        if ev is not None and ev.data_classification in DataClassification.values
    }
    if classes <= {"simulated"}:
        return "simulated"
    if classes <= {"public"}:
        return "public"
    if "simulated" in classes and "public" in classes:
        return "public_and_simulated"
    return "unknown"


def _make_event(event_id, date_iso, event_type, title, description, related,
                classification):
    return {
        "id": event_id,
        "date": date_iso,
        "event_type": event_type,
        "title": title,
        "description": description,
        "related": related,
        "data_classification": classification,
        "association_notice": EDGE_ASSOCIATION_NOTICE,
        "requires_analyst_review": True,
    }


def build_timeline(params=None):
    """Build a sorted, bounded timeline of normalized date events."""
    params = params or {}
    events = []
    missing_dates_skipped = 0

    activities = list(
        Activity.objects.prefetch_related("actors", "indicators", "evidence")
        .order_by("pk")
    )
    indicators = list(Indicator.objects.order_by("pk"))
    evidence_items = list(Evidence.objects.order_by("pk"))

    for obj in activities:
        date_iso = normalize_date(obj.event_date)
        if date_iso is None:
            missing_dates_skipped += 1
            continue
        evidence_objs = list(obj.evidence.all())
        events.append(
            _make_event(
                node_id("activity", obj.pk),
                date_iso,
                "activity",
                obj.title,
                obj.description,
                {
                    "activities": [_activity_ref(obj)],
                    "activity_type": obj.activity_type,
                    "actors": [_actor_ref(actor) for actor in obj.actors.all()],
                    "indicators": [
                        _indicator_ref(ind) for ind in obj.indicators.all()
                    ],
                    "evidence": [evidence_reference(ev) for ev in evidence_objs],
                },
                _classification(evidence_objs),
            )
        )

    activity_by_indicator = {}
    evidence_by_indicator = {}
    for obj in activities:
        for ind in obj.indicators.all():
            activity_by_indicator.setdefault(ind.pk, []).append(_activity_ref(obj))
            for ev in obj.evidence.all():
                evidence_by_indicator.setdefault(ind.pk, {})[ev.pk] = ev

    from apps.relationships.models import Relationship

    relationships = list(
        Relationship.objects.select_related("evidence").order_by("pk")
    )
    for rel in relationships:
        if rel.indicator_id and rel.evidence is not None:
            evidence_by_indicator.setdefault(rel.indicator_id, {})[
                rel.evidence.pk
            ] = rel.evidence

    if params.get("include_indicators", True):
        for obj in indicators:
            ev_objs = list(evidence_by_indicator.get(obj.pk, {}).values())
            related = {
                "indicators": [_indicator_ref(obj)],
                "activities": activity_by_indicator.get(obj.pk, []),
                "evidence": [evidence_reference(ev) for ev in ev_objs],
            }
            classification = _classification(ev_objs)
            for event_type, raw_date, suffix in (
                ("indicator_first_seen", obj.first_seen, "first seen"),
                ("indicator_last_seen", obj.last_seen, "last seen"),
            ):
                date_iso = normalize_date(raw_date)
                if date_iso is None:
                    missing_dates_skipped += 1
                    continue
                events.append(
                    _make_event(
                        f"indicator:{obj.pk}:{event_type}",
                        date_iso,
                        event_type,
                        f"Indicator {suffix}: {obj.value}",
                        obj.description,
                        related,
                        classification,
                    )
                )

    if params.get("include_evidence", True):
        activities_by_evidence = {}
        relationships_by_evidence = {}
        for obj in activities:
            for ev in obj.evidence.all():
                activities_by_evidence.setdefault(ev.pk, []).append(
                    _activity_ref(obj)
                )
        for rel in relationships:
            if rel.evidence_id:
                relationships_by_evidence.setdefault(rel.evidence_id, []).append(
                    rel.pk
                )

        for obj in evidence_items:
            date_iso = normalize_date(obj.collected_at)
            if date_iso is None:
                missing_dates_skipped += 1
                continue
            events.append(
                _make_event(
                    node_id("evidence", obj.pk),
                    date_iso,
                    "evidence_collected",
                    obj.title,
                    obj.description,
                    {
                        "evidence": [evidence_reference(obj)],
                        "activities": activities_by_evidence.get(obj.pk, []),
                        "relationships": relationships_by_evidence.get(obj.pk, []),
                    },
                    obj.data_classification,
                )
            )

    # Apply validated filters consistently across all event types.
    event_type = params.get("event_type")
    activity_type = params.get("activity_type")
    start_date = normalize_date(params.get("start_date"))
    end_date = normalize_date(params.get("end_date"))
    actor_id = params.get("actor")
    indicator_id = params.get("indicator")

    filtered = []
    for event in events:
        related = event["related"]
        if event_type and event["event_type"] != event_type:
            continue
        if activity_type and related.get("activity_type") != activity_type:
            continue
        if start_date and event["date"] < start_date:
            continue
        if end_date and event["date"] > end_date:
            continue
        if actor_id and actor_id not in {
            ref["id"] for ref in related.get("actors", [])
        }:
            continue
        if indicator_id and indicator_id not in {
            ref["id"] for ref in related.get("indicators", [])
        }:
            continue
        filtered.append(event)

    reverse = params.get("ordering", "date") == "-date"
    filtered.sort(
        key=lambda event: (
            event["date"],
            EVENT_ORDER.get(event["event_type"], 99),
            event["id"],
        ),
        reverse=reverse,
    )

    truncated = len(filtered) > MAX_EVENTS
    if truncated:
        filtered = filtered[:MAX_EVENTS]

    return {
        "disclaimer": TIMELINE_DISCLAIMER,
        "requires_analyst_review": True,
        "count": len(filtered),
        "results": filtered,
        "meta": {
            "missing_dates_skipped": missing_dates_skipped,
            "truncated": truncated,
            "include_indicators": params.get("include_indicators", True),
            "include_evidence": params.get("include_evidence", True),
        },
    }
