"""Explainable TF-IDF + cosine similarity over public/fictional intelligence.

Safety contract:
- Reads only existing ThreatActor, Indicator, Activity, Evidence and
  Relationship records that are backed by public or simulated evidence.
- Produces *possible associations requiring analyst review* only.
- Never claims or infers real-world identity, attribution, or deanonymization.
- Performs no network access and no database writes.
"""

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize

from apps.common import DataClassification
from apps.intelligence.models import Activity, Evidence, Indicator

from .text_utils import build_record_text, clean_text

ENTITY_TYPES = ("actor", "indicator", "activity", "evidence", "relationship")
ENTITY_ORDER = {name: index for index, name in enumerate(ENTITY_TYPES)}
ALLOWED_CLASSIFICATIONS = frozenset(DataClassification.values)

ASSOCIATION_DISCLAIMER = (
    "Possible associations only, derived from lexical TF-IDF similarity over "
    "public or fictional/simulated records. These are NOT confirmed identities, "
    "attribution, or proof of any real-world link; analyst review is required."
)
RESULT_NOTE = "Possible association requiring analyst review; not identity proof."

MAX_CORPUS_RECORDS = 500
MAX_TEXT_LENGTH = 2000
MAX_FEATURES = 5000
MAX_TOP_K = 10
DEFAULT_TOP_K = 5
DEFAULT_MIN_SCORE = 0.05
MAX_MATCHING_TERMS = 6

CORPUS_COLUMNS = ("entity_type", "id", "label", "text", "evidence_ids")


def _allowed_evidence(evidence_iterable):
    return sorted(
        {
            ev.pk
            for ev in evidence_iterable
            if ev is not None and ev.data_classification in ALLOWED_CLASSIFICATIONS
        }
    )


def _relationship_evidence(relationships):
    """Yield the linked Evidence objects from a Relationship iterable."""
    for rel in relationships:
        if rel.evidence_id:
            yield rel.evidence


def _record_text_and_evidence(entity_type, obj):
    """Return (label, cleaned_text, allowed_evidence_ids) for one ORM object."""
    if entity_type == "actor":
        label = obj.name
        text = build_record_text(obj.name, obj.aliases, obj.description)
        evidence_ids = set(_allowed_evidence(_relationship_evidence(obj.relationships.all())))
        for activity in obj.activities.all():
            evidence_ids.update(_allowed_evidence(activity.evidence.all()))
    elif entity_type == "indicator":
        label = f"{obj.get_indicator_type_display()}: {obj.value}"
        text = build_record_text(
            obj.indicator_type, obj.value, obj.description
        )
        evidence_ids = set(_allowed_evidence(_relationship_evidence(obj.relationships.all())))
        for activity in obj.activities.all():
            evidence_ids.update(_allowed_evidence(activity.evidence.all()))
    elif entity_type == "activity":
        label = obj.title
        text = build_record_text(
            obj.title, obj.activity_type, obj.description
        )
        evidence_ids = set(_allowed_evidence(obj.evidence.all()))
        evidence_ids.update(_allowed_evidence(_relationship_evidence(obj.relationships.all())))
    elif entity_type == "evidence":
        label = obj.title
        text = build_record_text(
            obj.title, obj.source_name, obj.description
        )
        evidence_ids = (
            [obj.pk] if obj.data_classification in ALLOWED_CLASSIFICATIONS else []
        )
    elif entity_type == "relationship":
        parts = [obj.relationship_type, obj.description]
        labels = []
        if obj.actor_id:
            labels.append(obj.actor.name)
        if obj.indicator_id:
            labels.append(obj.indicator.value)
        if obj.activity_id:
            labels.append(obj.activity.title)
        if obj.evidence_id and obj.evidence.data_classification in ALLOWED_CLASSIFICATIONS:
            labels.append(obj.evidence.title)
        label = (
            f"{obj.get_relationship_type_display()}: "
            + ", ".join(labels)
            if labels
            else obj.get_relationship_type_display()
        )
        text = build_record_text(*parts, *labels)
        evidence_ids = (
            [obj.evidence_id]
            if obj.evidence_id
            and obj.evidence.data_classification in ALLOWED_CLASSIFICATIONS
            else []
        )
    else:
        raise ValueError(f"Unsupported entity type: {entity_type}")

    return label, text, sorted(evidence_ids)


def build_corpus(max_records=MAX_CORPUS_RECORDS):
    """Build a bounded DataFrame of clean text from fictional/public records."""
    from apps.actors.models import ThreatActor
    from apps.relationships.models import Relationship

    querysets = {
        "actor": (
            ThreatActor.objects.all()
            .prefetch_related("relationships__evidence", "activities__evidence")
            .order_by("pk")[:max_records]
        ),
        "indicator": (
            Indicator.objects.all()
            .prefetch_related("relationships__evidence", "activities__evidence")
            .order_by("pk")[:max_records]
        ),
        "activity": (
            Activity.objects.all()
            .prefetch_related("evidence", "relationships__evidence")
            .order_by("pk")[:max_records]
        ),
        "evidence": Evidence.objects.all().order_by("pk")[:max_records],
        "relationship": (
            Relationship.objects.select_related(
                "actor", "indicator", "activity", "evidence"
            )
            .order_by("pk")[:max_records]
        ),
    }

    rows = []
    for entity_type, queryset in querysets.items():
        for obj in queryset:
            label, text, evidence_ids = _record_text_and_evidence(entity_type, obj)
            if not text:
                continue
            rows.append(
                {
                    "entity_type": entity_type,
                    "id": obj.pk,
                    "label": label,
                    "text": text,
                    "evidence_ids": evidence_ids,
                }
            )

    return pd.DataFrame(rows, columns=CORPUS_COLUMNS)


def resolve_evidence(evidence_ids):
    """Resolve evidence IDs into safe, minimal reference dictionaries."""
    if not evidence_ids:
        return []
    unique_ids = sorted(set(int(eid) for eid in evidence_ids))
    evidence = Evidence.objects.filter(
        pk__in=unique_ids, data_classification__in=ALLOWED_CLASSIFICATIONS
    ).order_by("pk")
    return [
        {
            "id": ev.pk,
            "title": ev.title,
            "source_name": ev.source_name,
            "data_classification": ev.data_classification,
        }
        for ev in evidence
    ]


def sparse_cosine_similarity(query_vec, doc_vecs):
    """Compute cosine similarity via L2-normalized sparse matrix product."""
    if doc_vecs.shape[0] == 0:
        return np.empty(0, dtype=float)
    q = normalize(query_vec, norm="l2", copy=False)
    d = normalize(doc_vecs, norm="l2", copy=False)
    return (q @ d.T).toarray().ravel()


def find_similar(query_text, *, exclude=None, top_k=DEFAULT_TOP_K,
                 min_score=DEFAULT_MIN_SCORE, corpus=None):
    """Rank corpus records by lexical similarity to ``query_text``.

    ``exclude`` is an optional ``(entity_type, id)`` tuple to omit the source
    record itself. Duplicate texts are intentionally kept as separate entries
    (score 1.0) so analysts can see duplicate-content candidates.
    """
    query_text = clean_text((query_text or "")[:MAX_TEXT_LENGTH])
    top_k = max(1, min(int(top_k), MAX_TOP_K))
    min_score = max(0.0, min(float(min_score), 1.0))

    if corpus is None:
        corpus = build_corpus()
    if not query_text or corpus.empty:
        return []

    usable = corpus[
        corpus["text"].map(lambda value: bool(clean_text(value)))
    ].reset_index(drop=True)
    if usable.empty:
        return []

    texts = [query_text] + usable["text"].tolist()
    vectorizer = TfidfVectorizer(
        stop_words="english",
        min_df=1,
        ngram_range=(1, 2),
        sublinear_tf=True,
        max_features=MAX_FEATURES,
    )
    matrix = vectorizer.fit_transform(texts)
    query_vec = matrix[0:1]
    doc_vecs = matrix[1:]
    scores = sparse_cosine_similarity(query_vec, doc_vecs)
    feature_names = vectorizer.get_feature_names_out()

    candidates = []
    for idx, score in enumerate(scores):
        score = float(score)
        if score < min_score:
            continue
        row = usable.iloc[idx]
        if exclude and (row["entity_type"], row["id"]) == exclude:
            continue

        # Sparse element-wise product gives the shared TF-IDF features and
        # their joint weights, which is used as the explanation.
        joint = query_vec.multiply(doc_vecs[idx]).tocoo()
        ranked = sorted(
            zip(joint.col.tolist(), joint.data.tolist()),
            key=lambda pair: pair[1],
            reverse=True,
        )
        matched_terms = [
            str(feature_names[col])
            for col, weight in ranked
            if weight > 0
        ][:MAX_MATCHING_TERMS]

        candidates.append(
            {
                "entity_type": row["entity_type"],
                "id": int(row["id"]),
                "label": row["label"],
                "similarity_score": round(score, 4),
                "matching_terms": matched_terms,
                "supporting_evidence": resolve_evidence(row["evidence_ids"]),
                "classification": "possible_association",
                "requires_analyst_review": True,
                "note": RESULT_NOTE,
            }
        )

    candidates.sort(
        key=lambda item: (
            -item["similarity_score"],
            ENTITY_ORDER.get(item["entity_type"], 99),
            item["id"],
        )
    )
    return candidates[:top_k]


def suggest_associations(entity_type, record_id, *,
                         top_k=DEFAULT_TOP_K, min_score=DEFAULT_MIN_SCORE):
    """Return a bounded, explainable suggestion payload for one record."""
    from apps.actors.models import ThreatActor
    from apps.relationships.models import Relationship

    model_map = {
        "actor": ThreatActor,
        "indicator": Indicator,
        "activity": Activity,
        "evidence": Evidence,
        "relationship": Relationship,
    }
    if entity_type not in model_map:
        raise ValueError(f"Unsupported entity type: {entity_type}")

    obj = model_map[entity_type].objects.get(pk=record_id)
    label, text, evidence_ids = _record_text_and_evidence(entity_type, obj)
    results = find_similar(
        text,
        exclude=(entity_type, obj.pk),
        top_k=top_k,
        min_score=min_score,
    )

    return {
        "analysis_type": "tfidf_cosine_similarity",
        "query": {
            "mode": "record",
            "entity_type": entity_type,
            "id": obj.pk,
            "label": label,
            "supporting_evidence": resolve_evidence(evidence_ids),
        },
        "disclaimer": ASSOCIATION_DISCLAIMER,
        "requires_analyst_review": True,
        "total_suggestions": len(results),
        "results": results,
    }
