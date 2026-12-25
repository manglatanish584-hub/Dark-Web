"""Explainable, configurable threat risk scoring over existing intelligence.

Safety contract:
- Reads only existing ThreatActor, Indicator, Activity, Evidence and
  Relationship records (public or fictional/simulated data only).
- Never treats lexical similarity scores as proof of identity or attribution.
- Never uses geographic location, personal identity, or PII as a factor.
- Returns an analytical prioritization estimate, NOT a confirmed threat.
- Missing information contributes 0 (or partial points for known fields) and
  produces an explicit missing-data warning; gaps never imply high risk.
- Never mutates an existing record's confidence_level or other intelligence data.

Formula (default maximums sum to 100):
    confidence    30  Record confidence level (low 10 / medium 20 / high 30)
    evidence      25  Evidence availability (18) + evidence quality (7)
    relationships 20  Association confidence (14) + linked-record breadth (6)
    recency       15  Age of most recent recorded activity / last_seen
    completeness  10  Presence of core descriptive fields on the source record

Settings override: ``settings.RISK_SCORING_CONFIG`` (deep-merged dictionary).
Factor maximums must be non-negative integers summing to 100.
"""

from copy import deepcopy
from datetime import date

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db.models import Q
from django.utils import timezone

from apps.common import DataClassification
from apps.intelligence.models import Activity, Evidence

FORMULA_VERSION = "1.0"
ANALYTICAL_RESULT_LABEL = "Analytical estimate (not a confirmed threat)"
RISK_DISCLAIMER = (
    "This score is an analytical prioritization aid for analysts based only on "
    "recorded public or fictional/simulated intelligence. It is not a confirmed "
    "threat, proof of malicious activity, identity attribution, or a measure of "
    "real-world harm. Similarity scores, geographic location and personal "
    "identity are never used as risk factors."
)

RESULT_CATEGORY_LABELS = {
    "low": "Low",
    "moderate": "Moderate",
    "high": "High",
    "critical": "Critical",
}

ENTITY_TYPES = ("actor", "indicator")
ALLOWED_CLASSIFICATIONS = frozenset(DataClassification.values)

DEFAULT_RISK_CONFIG = {
    "max_scores": {
        "confidence": 30,
        "evidence": 25,
        "relationships": 20,
        "recency": 15,
        "completeness": 10,
    },
    "confidence_ratios": {"low": 1 / 3, "medium": 2 / 3, "high": 1.0},
    # (maximum age in days, fraction of the recency maximum)
    "recency_bands": [
        (30, 1.0),
        (90, 11 / 15),
        (180, 7 / 15),
        (365, 4 / 15),
    ],
    "old_activity_ratio": 2 / 15,
    "evidence_availability_ratio": 0.72,
    "evidence_item_cap": 3,
    "evidence_description_bonus_ratio": 4 / 7,
    "relationship_confidence_ratio": 0.70,
    "relationship_confidence_weights": {"low": 0.3, "medium": 0.6, "high": 1.0},
    "relationship_breadth_cap": 3,
}


def get_risk_config():
    """Return the merged, validated scoring configuration."""
    config = deepcopy(DEFAULT_RISK_CONFIG)
    overrides = getattr(settings, "RISK_SCORING_CONFIG", None) or {}
    if not isinstance(overrides, dict):
        raise ImproperlyConfigured("RISK_SCORING_CONFIG must be a dictionary.")

    for key, value in overrides.items():
        if isinstance(value, dict) and isinstance(config.get(key), dict):
            config[key].update(value)
        else:
            config[key] = value

    max_scores = config["max_scores"]
    if not isinstance(max_scores, dict):
        raise ImproperlyConfigured("RISK_SCORING_CONFIG['max_scores'] must be a dictionary.")
    required = set(DEFAULT_RISK_CONFIG["max_scores"])
    if set(max_scores) != required:
        raise ImproperlyConfigured(
            "RISK_SCORING_CONFIG['max_scores'] must define exactly: "
            + ", ".join(sorted(required))
        )
    for key, value in max_scores.items():
        if not isinstance(value, int) or isinstance(value, bool) or value < 0:
            raise ImproperlyConfigured(f"Risk factor maximum for '{key}' must be a non-negative integer.")
    if sum(max_scores.values()) != 100:
        raise ImproperlyConfigured("Risk factor maximums must sum to 100.")
    return config


def risk_category_for_score(score):
    """Map a 0-100 score onto the documented risk categories."""
    score = max(0, min(100, int(score)))
    if score <= 24:
        return "low"
    if score <= 49:
        return "moderate"
    if score <= 74:
        return "high"
    return "critical"


def _points(value, maximum):
    """Proportional integer points, clamped to [0, maximum]."""
    return max(0, min(int(maximum), int(round(maximum * value))))


def _factor(key, label, score, max_score, explanation, source):
    return {
        "key": key,
        "label": label,
        "score": int(score),
        "max_score": int(max_score),
        "explanation": explanation,
        "source": source,
    }


def _confidence_factor(entity_type, confidence, max_score, config):
    ratios = config["confidence_ratios"]
    source = (
        "Indicator.confidence_level"
        if entity_type == "indicator"
        else "ThreatActor.confidence_level"
    )
    label = "Record Confidence"
    key = (confidence or "").lower()
    if key in ratios:
        points = _points(ratios[key], max_score)
        explanation = (
            f"Recorded {entity_type} confidence level '{key}' contributes "
            f"{points}/{max_score} points. This describes confidence in the "
            "record, not proof of identity or malicious intent."
        )
    else:
        points = 0
        explanation = (
            f"No recognized confidence level on the {entity_type} record; "
            f"contributes 0/{max_score} points (missing data is not high risk)."
        )
    return _factor("confidence", label, points, max_score, explanation, source)


def _evidence_factor(evidence_rows, max_score, config, warnings):
    availability_max = _points(
        config["evidence_availability_ratio"], max_score
    )
    quality_max = max_score - availability_max
    cap = max(1, int(config["evidence_item_cap"]))
    per_item = availability_max / cap
    count = len(evidence_rows)
    available_points = min(count, cap) * per_item

    description_present = any((ev.description or "").strip() for ev in evidence_rows)
    corroborated = count >= 2
    description_max = _points(
        config["evidence_description_bonus_ratio"], quality_max
    )
    corroboration_max = quality_max - description_max
    quality_points = 0
    quality_notes = []
    if description_present:
        quality_points += description_max
        quality_notes.append("evidence descriptions present")
    if corroborated:
        quality_points += corroboration_max
        quality_notes.append("multiple independent references")

    points = _points(
        (available_points + quality_points) / max_score if max_score else 0,
        max_score,
    )
    if count == 0:
        explanation = (
            f"No linked public/simulated evidence references. Contributes "
            f"0/{max_score} points; this is a data gap, not evidence of high risk."
        )
        warnings.append("No linked evidence references available for this record.")
    else:
        detail = "; ".join(quality_notes) if quality_notes else "minimal metadata"
        explanation = (
            f"{count} distinct linked evidence reference(s) contribute "
            f"{int(round(available_points))}/{availability_max} availability points; "
            f"{detail} contribute {int(round(quality_points))}/{quality_max} quality "
            f"points (total {points}/{max_score})."
        )
    return _factor(
        "evidence",
        "Evidence Availability & Quality",
        points,
        max_score,
        explanation,
        "Evidence (via Activity.evidence and Relationship.evidence)",
    )


def _relationship_factor(relationships, breadth_count, max_score, config, warnings):
    conf_ratio = config["relationship_confidence_ratio"]
    confidence_max = _points(conf_ratio, max_score)
    breadth_max = max_score - confidence_max
    weights = config["relationship_confidence_weights"]
    breadth_cap = max(1, int(config["relationship_breadth_cap"]))

    if not relationships:
        warnings.append("No recorded relationships for this record.")
        return _factor(
            "relationships",
            "Relationship Confidence & Links",
            0,
            max_score,
            f"No relevant relationships recorded. Contributes 0/{max_score} "
            "points; associations are never assumed from missing links.",
            "Relationship.confidence_level",
        )

    weight_sum = sum(
        float(weights.get((rel.confidence_level or "").lower(), 0.0))
        for rel in relationships
    )
    avg_weight = weight_sum / len(relationships)
    breadth_ratio = min(breadth_count, breadth_cap) / breadth_cap
    points = _points(
        (confidence_max * avg_weight + breadth_max * breadth_ratio) / max_score
        if max_score
        else 0,
        max_score,
    )
    explanation = (
        f"{len(relationships)} relevant relationship(s) with average association "
        f"confidence weight {avg_weight:.2f} and {breadth_count} distinct linked "
        f"record(s) contribute {points}/{max_score} points. Relationships indicate "
        "association only, never confirmed attribution."
    )
    return _factor(
        "relationships",
        "Relationship Confidence & Links",
        points,
        max_score,
        explanation,
        "Relationship.confidence_level and linked entities",
    )


def _recency_factor(date_candidates, max_score, config, warnings, today):
    valid_dates = [d for d in date_candidates if isinstance(d, date)]
    if not valid_dates:
        warnings.append("No dated activity or last_seen information available.")
        return _factor(
            "recency",
            "Activity Recency",
            0,
            max_score,
            f"No dated activity or last_seen value available. Contributes "
            f"0/{max_score} points; unknown recency is not treated as high risk.",
            "Activity.event_date / Indicator.last_seen",
        )

    most_recent = max(valid_dates)
    age_days = max(0, (today - most_recent).days)
    ratio = config["old_activity_ratio"]
    band_label = "older than 365 days"
    for max_days, band_ratio in config["recency_bands"]:
        if age_days <= max_days:
            ratio = band_ratio
            band_label = f"within {max_days} days"
            break
    points = _points(ratio, max_score)
    explanation = (
        f"Most recent recorded date is {most_recent.isoformat()} "
        f"({age_days} day(s) ago; {band_label}) contributing {points}/{max_score} "
        "points. Recency reflects reporting activity, not confirmed current maliciousness."
    )
    return _factor(
        "recency",
        "Activity Recency",
        points,
        max_score,
        explanation,
        "Activity.event_date / Indicator.last_seen",
    )


def _completeness_factor(checks, max_score, warnings):
    present = sum(1 for _, ok in checks if ok)
    total = len(checks)
    points = _points(present / total if total else 0, max_score)
    for field_name, ok in checks:
        if not ok:
            warnings.append(f"Missing record field: {field_name}.")
    explanation = (
        f"{present} of {total} core descriptive fields present, contributing "
        f"{points}/{max_score} points."
    )
    return _factor(
        "completeness",
        "Data Completeness",
        points,
        max_score,
        explanation,
        "Source record metadata",
    )


def compute_risk_assessment(entity_type, entity, *, today=None):
    """Compute a deterministic, explainable risk assessment without DB writes.

    Raises ValueError for unsupported entity types.
    """
    from apps.actors.models import ThreatActor
    from apps.intelligence.models import Indicator
    from apps.relationships.models import Relationship

    if entity_type == "actor" and not isinstance(entity, ThreatActor):
        raise ValueError("An actor risk assessment requires a ThreatActor instance.")
    if entity_type == "indicator" and not isinstance(entity, Indicator):
        raise ValueError("An indicator risk assessment requires an Indicator instance.")
    if entity_type not in ENTITY_TYPES:
        raise ValueError(f"Unsupported risk entity type: {entity_type}")

    config = get_risk_config()
    max_scores = config["max_scores"]
    today = today or timezone.localdate()
    warnings = []

    activity_qs = Activity.objects.prefetch_related("evidence", "actors", "indicators").order_by("pk")
    if entity_type == "actor":
        activities = list(activity_qs.filter(actors=entity))
        relationships = list(
            Relationship.objects.filter(
                Q(actor=entity) | Q(activity__in=activities)
            )
            .select_related("actor", "indicator", "activity", "evidence")
            .order_by("pk")
        )
        label = entity.name
        date_candidates = [act.event_date for act in activities]
        checks = [
            ("description", bool((entity.description or "").strip())),
            ("aliases", bool((entity.aliases or "").strip())),
            ("confidence_level", bool(entity.confidence_level)),
        ]
    else:
        activities = list(activity_qs.filter(indicators=entity))
        relationships = list(
            Relationship.objects.filter(
                Q(indicator=entity) | Q(activity__in=activities)
            )
            .select_related("actor", "indicator", "activity", "evidence")
            .order_by("pk")
        )
        label = f"{entity.get_indicator_type_display()}: {entity.value}"
        date_candidates = [act.event_date for act in activities]
        if entity.last_seen:
            date_candidates.append(entity.last_seen)
        checks = [
            ("description", bool((entity.description or "").strip())),
            ("first_seen", bool(entity.first_seen)),
            ("last_seen", bool(entity.last_seen)),
            ("confidence_level", bool(entity.confidence_level)),
        ]

    evidence_ids = {
        rel.evidence_id for rel in relationships if rel.evidence_id
    }
    for activity in activities:
        evidence_ids.update(
            ev.pk
            for ev in activity.evidence.all()
            if ev.data_classification in ALLOWED_CLASSIFICATIONS
        )
    evidence_rows = list(
        Evidence.objects.filter(
            pk__in=evidence_ids, data_classification__in=ALLOWED_CLASSIFICATIONS
        ).order_by("pk")
    )
    evidence_references = [
        {
            "id": ev.pk,
            "title": ev.title,
            "source_name": ev.source_name,
            "data_classification": ev.data_classification,
        }
        for ev in evidence_rows
    ]

    linked_records = set()
    self_key = (entity_type, entity.pk)
    for rel in relationships:
        if rel.actor_id:
            linked_records.add(("actor", rel.actor_id))
        if rel.indicator_id:
            linked_records.add(("indicator", rel.indicator_id))
        if rel.activity_id:
            linked_records.add(("activity", rel.activity_id))
    for activity in activities:
        linked_records.add(("activity", activity.pk))
        for actor_obj in activity.actors.all():
            linked_records.add(("actor", actor_obj.pk))
        for indicator_obj in activity.indicators.all():
            linked_records.add(("indicator", indicator_obj.pk))
    linked_records.discard(self_key)

    factors = [
        _confidence_factor(entity_type, entity.confidence_level, max_scores["confidence"], config),
        _evidence_factor(evidence_rows, max_scores["evidence"], config, warnings),
        _relationship_factor(
            relationships, len(linked_records), max_scores["relationships"], config, warnings
        ),
        _recency_factor(date_candidates, max_scores["recency"], config, warnings, today),
        _completeness_factor(checks, max_scores["completeness"], warnings),
    ]

    overall_score = max(0, min(100, sum(factor["score"] for factor in factors)))
    return {
        "entity_type": entity_type,
        "entity_id": entity.pk,
        "entity_label": label,
        "overall_score": overall_score,
        "risk_category": risk_category_for_score(overall_score),
        "factors": factors,
        "evidence_references": evidence_references,
        "missing_data_warnings": warnings,
        "formula_version": FORMULA_VERSION,
        "factor_max_total": sum(max_scores.values()),
        "result_label": ANALYTICAL_RESULT_LABEL,
        "classification": "analytical_estimate",
        "requires_analyst_review": True,
        "disclaimer": RISK_DISCLAIMER,
    }
