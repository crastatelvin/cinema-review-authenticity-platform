"""Per-review signal computation (P1-14, plan §9).

Each signal returns ``(value, confidence, evidence)`` with value in
[0, 1]. Unavailable signals are *absent* from the result — never stored
as 0.0 (plan §9: missing ≠ clean). Interim models (S1 toxicity proxy,
S5 lexicon sentiment) carry low confidence until P2 replaces them;
the confidence column makes that honest in stored data.
"""

from __future__ import annotations

import hashlib
from collections import Counter
from dataclasses import dataclass, field

from app.engine.coordination import author_repeat_value
from app.engine.sentiment_v1 import sentiment_v1
from app.engine.templates import ALL_PHRASES
from app.engine.transliteration import canonical_form
from app.ml.fake_detector import predict_fake_probability

MODEL_VERSION_INTERIM = "interim-v1"


@dataclass
class SignalResult:
    signal: str
    value: float
    confidence: float
    evidence: dict = field(default_factory=dict)
    model_version: str | None = None


@dataclass
class FlagResult:
    code: str
    severity: str
    weight: float
    evidence: dict = field(default_factory=dict)


def content_hash_for(row: dict) -> str:
    posted = row.get("posted_at")
    basis = f"{row.get('text') or ''}|{row.get('rating')}|{posted.isoformat() if posted else ''}"
    return hashlib.sha256(basis.encode()).hexdigest()


def identity_key_for(row: dict, content_hash: str | None = None) -> str:
    """Stable review identity across edits (P1-41, plan §5.4).

    Basis: platform | external_id (preferred) | source_url. Deliberately
    excludes content so an edited review keeps its identity and the
    lifecycle detector can match old vs new versions.
    """
    basis = f"{row.get('platform')}|{row.get('external_id') or row.get('source_url') or ''}"
    return hashlib.sha256(basis.encode()).hexdigest()


def _template_matches(text: str) -> list[dict]:
    lowered = text.lower()
    matches = []
    for phrase in ALL_PHRASES:
        start = lowered.find(phrase)
        if start >= 0:
            matches.append({"phrase": phrase, "span": [start, start + len(phrase)]})
    return matches


def _max_cosines(vectors: list[list[float]]) -> list[float | None]:
    """Max cosine similarity to any *other* review, per row (P1-35)."""
    n = len(vectors)
    if n < 2:
        return [None] * n
    try:
        import numpy as np
    except ImportError:  # pragma: no cover - numpy ships with transformers
        return [None] * n
    matrix = np.asarray(vectors, dtype=np.float64)
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    matrix = matrix / norms
    result: list[float | None] = []
    chunk = 256
    for start in range(0, n, chunk):
        block = matrix[start : start + chunk]
        similarities = block @ matrix.T
        for offset in range(block.shape[0]):
            row = similarities[offset].copy()
            row[start + offset] = -np.inf  # exclude self
            result.append(float(row.max()))
    return result


def compute_signals(
    rows: list[dict],
    embedding_vectors: list[list[float]] | None = None,
    deception_predictor=None,
    sentiment_predictor=None,
    cluster_sizes: dict[int, int] | None = None,
) -> list[tuple[list[SignalResult], list[FlagResult]]]:
    """Compute S1-S5 per review. Input rows are normalized dicts.

    ``embedding_vectors`` (aligned with rows) enables the S2 vector
    path: near-duplicates by cosine >= 0.92, complementing exact text
    matching (full clustering lands in P2-06).
    """
    normalized_texts = [" ".join((r.get("text") or "").lower().split()) for r in rows]
    text_counts = Counter(normalized_texts)
    author_counts = Counter(r.get("author_hash") for r in rows if r.get("author_hash"))
    canonical_texts = [canonical_form(r.get("text") or "") for r in rows]
    canonical_counts = Counter(canonical_texts)
    max_cosines = _max_cosines(embedding_vectors) if embedding_vectors else [None] * len(rows)

    results: list[tuple[list[SignalResult], list[FlagResult]]] = []
    for index, (row, normalized) in enumerate(zip(rows, normalized_texts)):
        text = row.get("text") or ""
        signals: list[SignalResult] = []
        flags: list[FlagResult] = []

        # S1 — deception probability: approved artifact model when the
        # executor resolved one (P2-03), else interim toxicity proxy.
        if deception_predictor is not None:
            fake_probability = float(deception_predictor(text))
            fake_probability = max(0.0, min(1.0, fake_probability))
            signals.append(
                SignalResult(
                    "S1",
                    fake_probability,
                    0.8,
                    {"model": getattr(deception_predictor, "model_label", "artifact")},
                    MODEL_VERSION_INTERIM,
                )
            )
        else:
            fake_probability = float(predict_fake_probability(text))
            fake_probability = max(0.0, min(1.0, fake_probability))
            signals.append(
                SignalResult("S1", fake_probability, 0.5, {"model": "martin-ha/toxic-comment-model (interim)"}, MODEL_VERSION_INTERIM)
            )
        if fake_probability >= 0.8:
            flags.append(FlagResult("deceptive_probability_high", "high", fake_probability, {"value": fake_probability}))

        # S2 — duplicate membership: exact text, embedding near-duplicate
        # (P1-35), or cross-script transliteration match (P1-43).
        dup_count = text_counts[normalized]
        canonical_count = canonical_counts[canonical_texts[index]]
        translit_dup = canonical_count > 1 and dup_count == 1
        max_cosine = max_cosines[index] if index < len(max_cosines) else None
        vector_dup = max_cosine is not None and max_cosine >= 0.92
        s2_evidence: dict = {"exact_duplicate_count": dup_count}
        if max_cosine is not None:
            s2_evidence["max_cosine"] = round(max_cosine, 4)
        if translit_dup:
            s2_evidence["canonical_duplicate_count"] = canonical_count
        cluster_size = (cluster_sizes or {}).get(index, 0)
        cluster_dup = cluster_size >= 2
        if cluster_dup:
            s2_evidence["cluster_size"] = cluster_size
        methods = []
        if dup_count > 1:
            methods.append("exact")
        if vector_dup:
            methods.append("embedding")
        if translit_dup:
            methods.append("transliteration")
        if cluster_dup:
            methods.append("cluster")
        s2_evidence["method"] = "+".join(methods) if methods else "none"
        signals.append(
            SignalResult(
                "S2",
                1.0 if (dup_count > 1 or vector_dup or translit_dup or cluster_dup) else 0.0,
                1.0,
                s2_evidence,
                MODEL_VERSION_INTERIM,
            )
        )
        if dup_count > 1:
            flags.append(FlagResult("exact_duplicate", "medium", 1.0, {"exact_duplicate_count": dup_count}))
        elif vector_dup:
            flags.append(
                FlagResult("near_duplicate", "medium", round(max_cosine, 4), {"max_cosine": round(max_cosine, 4)})
            )
        elif translit_dup:
            flags.append(
                FlagResult(
                    "cross_script_duplicate",
                    "medium",
                    1.0,
                    {"canonical_duplicate_count": canonical_count, "method": "transliteration"},
                )
            )
        elif cluster_dup:
            flags.append(
                FlagResult("near_duplicate", "medium", 1.0, {"cluster_size": cluster_size, "method": "cluster"})
            )

        # S3 — template / PR phrase reuse
        matches = _template_matches(text)
        if len(matches) >= 2:
            s3_value = 1.0
        elif len(matches) == 1:
            s3_value = 0.5
        else:
            s3_value = 0.0
        signals.append(SignalResult("S3", s3_value, 0.9, {"phrases": matches}, MODEL_VERSION_INTERIM))
        if s3_value >= 0.5:
            severity = "high" if s3_value >= 1.0 else "medium"
            flags.append(FlagResult("template_phrase", severity, s3_value, {"phrases": matches}))

        # S4-individual — pre-release review (only when release-relative
        # timing was computed by the executor, P1-34 calendar).
        rel_hours = row.get("release_relative_hours")
        if rel_hours is not None:
            s4_value = 0.9 if rel_hours < 0 else 0.0
            signals.append(
                SignalResult("S4", s4_value, 0.9, {"release_relative_hours": rel_hours, "release_basis": row.get("release_basis")}, MODEL_VERSION_INTERIM)
            )
            if rel_hours < 0:
                flags.append(
                    FlagResult("pre_release_review", "high", s4_value, {"release_relative_hours": rel_hours, "release_basis": row.get("release_basis")})
                )

        # S5 — rating/text consistency (only when a rating exists)
        rating = row.get("rating")
        if rating is not None:
            sentiment, lexicon = sentiment_v1(text, row.get("language"), predictor=sentiment_predictor)
            r_norm = 2 * (float(rating) / 10) - 1
            raw_mismatch = abs(r_norm - sentiment)  # [0, 2] per plan §9
            signals.append(
                SignalResult(
                    "S5",
                    round(raw_mismatch / 2, 4),
                    0.5,
                    {"sentiment": sentiment, "lexicon": lexicon, "rating_normalized": r_norm, "raw_mismatch": raw_mismatch},
                    MODEL_VERSION_INTERIM,
                )
            )
            if raw_mismatch > 0.6:
                flags.append(
                    FlagResult(
                        "rating_text_mismatch",
                        "medium",
                        round(raw_mismatch / 2, 4),
                        {"sentiment": sentiment, "rating": float(rating)},
                    )
                )

        # S7 — author concentration (per-review repeat-author component)
        s7_value = author_repeat_value(author_counts, row.get("author_hash"))
        signals.append(
            SignalResult(
                "S7",
                s7_value,
                0.8,
                {"author_review_count": author_counts.get(row.get("author_hash"), 0)},
                MODEL_VERSION_INTERIM,
            )
        )
        if s7_value >= 0.8:
            flags.append(
                FlagResult(
                    "author_concentration",
                    "medium",
                    s7_value,
                    {"author_review_count": author_counts.get(row.get("author_hash"), 0)},
                )
            )

        results.append((signals, flags))
    return results
