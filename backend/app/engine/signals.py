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

from app.engine.sentiment_v1 import sentiment_v1
from app.engine.templates import ALL_PHRASES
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


def identity_key_for(row: dict, content_hash: str) -> str:
    basis = f"{row.get('platform')}|{row.get('source_url')}|{content_hash}"
    return hashlib.sha256(basis.encode()).hexdigest()


def _template_matches(text: str) -> list[dict]:
    lowered = text.lower()
    matches = []
    for phrase in ALL_PHRASES:
        start = lowered.find(phrase)
        if start >= 0:
            matches.append({"phrase": phrase, "span": [start, start + len(phrase)]})
    return matches


def compute_signals(rows: list[dict]) -> list[tuple[list[SignalResult], list[FlagResult]]]:
    """Compute S1-S5 per review. Input rows are normalized dicts."""
    normalized_texts = [" ".join((r.get("text") or "").lower().split()) for r in rows]
    text_counts = Counter(normalized_texts)

    results: list[tuple[list[SignalResult], list[FlagResult]]] = []
    for row, normalized in zip(rows, normalized_texts):
        text = row.get("text") or ""
        signals: list[SignalResult] = []
        flags: list[FlagResult] = []

        # S1 — deception probability (interim toxicity proxy, low confidence)
        fake_probability = float(predict_fake_probability(text))
        fake_probability = max(0.0, min(1.0, fake_probability))
        signals.append(
            SignalResult("S1", fake_probability, 0.5, {"model": "martin-ha/toxic-comment-model (interim)"}, MODEL_VERSION_INTERIM)
        )
        if fake_probability >= 0.8:
            flags.append(FlagResult("deceptive_probability_high", "high", fake_probability, {"value": fake_probability}))

        # S2 — exact-duplicate membership within the run (near-dup in P2-06)
        dup_count = text_counts[normalized]
        signals.append(
            SignalResult("S2", 1.0 if dup_count > 1 else 0.0, 1.0, {"exact_duplicate_count": dup_count}, MODEL_VERSION_INTERIM)
        )
        if dup_count > 1:
            flags.append(FlagResult("exact_duplicate", "medium", 1.0, {"exact_duplicate_count": dup_count}))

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
            sentiment, lexicon = sentiment_v1(text, row.get("language"))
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

        results.append((signals, flags))
    return results
