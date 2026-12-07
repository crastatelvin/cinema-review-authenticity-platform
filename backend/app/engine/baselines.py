"""Cohort baselines v0 (P1-36, plan §10.7).

Day-one priors, explicitly labelled ``v1-prior-assumption`` with n=0 —
they are placeholders with known provenance, replaced by computed
cohort baselines (P2-07 nightly job) as real runs accumulate. Lookup
is hierarchical: language_genre_year -> language -> global. Absent
everywhere means "signal unavailable", never an invented zero.
"""

from __future__ import annotations

PRIOR_VERSION = "v0-priors"

# (dimension, cohort_key, metric, value) — reviews/hour during the
# release week for a mid-size theatrical release, by language.
_REVIEWS_PER_HOUR: dict[str, float] = {
    "hi": 6.0,
    "en": 8.0,
    "ta": 3.0,
    "te": 3.0,
    "ml": 2.0,
    "kn": 2.0,
    "bn": 2.0,
    "mr": 2.0,
    "pa": 1.5,
}
_GLOBAL_REVIEWS_PER_HOUR = 4.0

# Expected language shares per title language (v1 prior; mirrors the
# language_mix v1 prior distribution).
_LANGUAGE_SHARES: dict[str, dict[str, float]] = {
    "hi": {"hi": 0.55, "hinglish": 0.25, "en": 0.15, "other": 0.05},
    "en": {"en": 0.85, "hi": 0.05, "hinglish": 0.03, "other": 0.07},
    "ta": {"ta": 0.80, "en": 0.15, "other": 0.05},
    "te": {"te": 0.80, "en": 0.15, "other": 0.05},
}

prior_rows: list[dict] = [
    {
        "dimension": "global",
        "cohort_key": "all",
        "metric": "reviews_per_hour_mean",
        "value": _GLOBAL_REVIEWS_PER_HOUR,
        "n": 0,
        "source": "v1-prior-assumption",
        "version": PRIOR_VERSION,
    }
]
for _lang, _value in _REVIEWS_PER_HOUR.items():
    prior_rows.append(
        {
            "dimension": "language",
            "cohort_key": _lang,
            "metric": "reviews_per_hour_mean",
            "value": _value,
            "n": 0,
            "source": "v1-prior-assumption",
            "version": PRIOR_VERSION,
        }
    )
for _expected_lang, _shares in _LANGUAGE_SHARES.items():
    for _lang, _share in _shares.items():
        prior_rows.append(
            {
                "dimension": "language_share",
                "cohort_key": _expected_lang,
                "metric": f"share:{_lang}",
                "value": _share,
                "n": 0,
                "source": "v1-prior-assumption",
                "version": PRIOR_VERSION,
            }
        )


def compute_rating_shape_baselines(db, min_cohort_n: int = 50) -> int:
    """Compute rating-shape cohort baselines from stored reviews (P2-07).

    Groups by (title language, first genre or "unknown"); writes
    mid_share/extreme_share/entropy_mean with n and a dated version.
    Returns the number of cohorts written.
    """
    from datetime import datetime, timezone

    from app.db.models import Baseline, Review, Run, Title
    from app.engine.rating_shape import rating_shape

    version = f"computed-{datetime.now(timezone.utc).date().isoformat()}"
    cohorts: dict[tuple[str, str], list[float]] = {}
    rows = (
        db.query(Review.rating, Title.original_language, Title.extra_metadata)
        .join(Run, Review.run_id == Run.id)
        .join(Title, Run.title_id == Title.id)
        .filter(Review.rating.isnot(None))
        .all()
    )
    for rating, language, metadata in rows:
        genre = "unknown"
        if isinstance(metadata, dict) and metadata.get("genres"):
            genre = str(metadata["genres"][0])
        cohorts.setdefault((language or "unknown", genre), []).append(float(rating))

    written = 0
    for (language, genre), ratings in cohorts.items():
        if len(ratings) < min_cohort_n:
            continue
        shape = rating_shape(ratings)
        cohort_key = f"{language}:{genre}"
        for metric in ("mid_share", "extreme_share", "entropy"):
            value = shape[metric]
            if value is None:
                continue
            field = "entropy_mean" if metric == "entropy" else metric
            existing = (
                db.query(Baseline)
                .filter(
                    Baseline.dimension == "rating_shape",
                    Baseline.cohort_key == cohort_key,
                    Baseline.metric == field,
                    Baseline.version == version,
                )
                .one_or_none()
            )
            if existing is None:
                db.add(
                    Baseline(
                        dimension="rating_shape",
                        cohort_key=cohort_key,
                        metric=field,
                        value=value,
                        n=len(ratings),
                        source="computed-from-runs",
                        version=version,
                    )
                )
            else:
                existing.value = value
                existing.n = len(ratings)
            written += 1
    db.commit()
    return written


def get_rating_shape_baseline(db, language: str | None, genre: str | None = None) -> dict | None:
    """Latest computed rating-shape baseline for a language/genre cohort."""
    from app.db.models import Baseline

    candidates = []
    if language:
        if genre:
            candidates.append(f"{language}:{genre}")
        candidates.append(f"{language}:unknown")
    result: dict[str, float] = {}
    for cohort in candidates:
        rows = (
            db.query(Baseline)
            .filter(Baseline.dimension == "rating_shape", Baseline.cohort_key == cohort)
            .all()
        )
        for row in rows:
            result[row.metric] = row.value
        if result:
            return result
    return None


def seed_baselines(db) -> int:
    """Idempotently upsert v0 priors. Returns rows written."""
    from app.db.models import Baseline

    written = 0
    for row in prior_rows:
        existing = (
            db.query(Baseline)
            .filter(
                Baseline.dimension == row["dimension"],
                Baseline.cohort_key == row["cohort_key"],
                Baseline.metric == row["metric"],
                Baseline.version == row["version"],
            )
            .one_or_none()
        )
        if existing is None:
            db.add(Baseline(**row))
        else:
            existing.value = row["value"]
            existing.n = row["n"]
            existing.source = row["source"]
        written += 1
    db.commit()
    return written


def get_baseline(db, dimension: str, cohort_key: str | None, metric: str):
    """Hierarchical lookup: exact cohort, then language, then global."""
    from app.db.models import Baseline

    candidates: list[tuple[str, str]] = []
    if cohort_key:
        candidates.append((dimension, cohort_key))
    if dimension == "language_genre_year" and cohort_key:
        language = cohort_key.split(":")[0]
        candidates.append(("language", language))
    candidates.append(("global", "all"))
    for dim, key in candidates:
        row = (
            db.query(Baseline)
            .filter(Baseline.dimension == dim, Baseline.cohort_key == key, Baseline.metric == metric)
            .order_by(Baseline.version.desc())
            .first()
        )
        if row is not None:
            return row
    return None


def expected_language_distribution(db, expected_language: str | None) -> dict[str, float] | None:
    """Stored language-share prior for a title language, if present."""
    if not expected_language:
        return None
    from app.db.models import Baseline

    rows = (
        db.query(Baseline)
        .filter(
            Baseline.dimension == "language_share",
            Baseline.cohort_key == expected_language,
            Baseline.metric.like("share:%"),
        )
        .all()
    )
    if not rows:
        return None
    distribution = {row.metric.split(":", 1)[1]: row.value for row in rows}
    return distribution or None
