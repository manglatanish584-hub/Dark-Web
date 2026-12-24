"""Defensive text preprocessing for explainable lexical similarity.

Only public or fictional/simulated intelligence text is ever processed here.
Preprocessing removes fictional/simulated boilerplate so that shared markers
do not create artificial similarity between otherwise unrelated records.
"""

import re

# Exact marker prepended to every fictional sample description.
FICTIONAL_MARKER = "[FICTIONAL SIMULATED DATA - NOT A REAL THREAT]"

# Repetitive boilerplate fragments used by the fictional sample dataset.
BOILERPLATE_PATTERNS = (
    re.compile(r"\[FICTIONAL SIMULATED DATA\s*-\s*NOT A REAL THREAT\]", re.IGNORECASE),
    re.compile(r"\bFictional Report\s+[A-Z0-9]+\s*[-:]\s*", re.IGNORECASE),
    re.compile(r"\bGenerated locally for testing;?\s*no external source\.?", re.IGNORECASE),
    re.compile(r"\bFictional (?:simulated )?(?:sample )?data(?:set)?\b", re.IGNORECASE),
    re.compile(r"\bnot (?:a real threat|identity proof|confirmed)\b", re.IGNORECASE),
)

NON_ALNUM_PATTERN = re.compile(r"[^a-z0-9]+")

# Domain-specific filler words plus safety-boilerplate words that appear in
# nearly every sample record and carry no discriminative signal.
CUSTOM_STOP_WORDS = frozenset(
    {
        "fictional",
        "simulated",
        "simulation",
        "sample",
        "dataset",
        "local",
        "locally",
        "testing",
        "test",
        "exercise",
        "demo",
        "demonstration",
        "example",
        "not",
        "real",
        "threat",
        "proof",
        "identity",
        "attribution",
        "only",
        "entry",
        "record",
        "data",
        "report",
        "reports",
        "source",
        "external",
        "generated",
        "api",
        "graph",
        "ui",
        "crm",
        "rfc",
        "reserved",
        "routable",
        "documentation",
        "synthetic",
        "sha",
        "md5",
        "shape",
        "public",
        "sim",
        "2606",
        "5737",
        "net",
        "org",
        "com",
    }
)


def clean_text(value):
    """Normalize raw text for TF-IDF and return a space-joined token string.

    Steps: strip fictional/report boilerplate, lowercase, replace non-alphanumeric
    characters with spaces, collapse whitespace, and drop custom stop words.
    Returns an empty string when no meaningful terms remain.
    """
    if not value:
        return ""

    text = str(value)
    for pattern in BOILERPLATE_PATTERNS:
        text = pattern.sub(" ", text)

    text = NON_ALNUM_PATTERN.sub(" ", text.lower()).strip()
    if not text:
        return ""

    tokens = [
        token
        for token in text.split()
        if len(token) > 1 and token not in CUSTOM_STOP_WORDS
    ]
    return " ".join(tokens)


def build_record_text(*parts):
    """Clean and join multiple text fields of a single intelligence record."""
    cleaned = [clean_text(part) for part in parts]
    return " ".join(chunk for chunk in cleaned if chunk)
