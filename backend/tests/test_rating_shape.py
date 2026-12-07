"""P2-07: S6 rating shape + computed cohort baselines."""

from app.db.models import Baseline, Movie, Platform, Review, Run, Title
from app.engine.aggregation import aggregate_run
from app.engine.baselines import compute_rating_shape_baselines, get_rating_shape_baseline
from app.engine.rating_shape import rating_shape, s6_value


def test_rating_shape_metrics():
    shape = rating_shape([10.0] * 25 + [1.0] * 25)
    assert shape["mid_share"] == 0.0
    assert shape["extreme_share"] == 1.0
    assert shape["bimodality"] > 0.55  # strongly bimodal
    normal = rating_shape([5.0, 6.0, 7.0, 6.0, 5.0, 7.0, 6.0, 5.0, 6.0, 7.0])
    assert normal["mid_share"] >= 0.6


def test_s6_value_against_baseline():
    bimodal = [{"rating": 10.0}] * 25 + [{"rating": 1.0}] * 25
    baseline = {"mid_share": 0.4, "extreme_share": 0.3}
    assert s6_value(bimodal, baseline) > 0.8
    organic = [{"rating": r} for r in [8, 7, 6, 9, 5, 8, 7, 6, 8, 7] * 5]
    assert s6_value(organic, {"mid_share": 0.3, "extreme_share": 0.1}) < 0.5
    assert s6_value(bimodal, None) is None


def _seed_cohort(factory, language, genre_ids, ratings):
    with factory() as db:
        title = Title(
            name=f"Cohort {language}",
            original_language=language,
            year=2023,
            extra_metadata={"genres": genre_ids},
        )
        db.add(title)
        db.flush()
        movie = Movie(title=title.name)
        db.add(movie)
        db.flush()
        run = Run(title_id=title.id, input_type="name", input_value=title.name, status="completed", seed=42)
        db.add(run)
        db.flush()
        for r in ratings:
            db.add(
                Review(
                    movie_id=movie.id,
                    run_id=run.id,
                    platform=Platform.tmdb,
                    language=language,
                    rating=r,
                    text=f"seeded cohort review with rating {r} and enough words",
                )
            )
            db.flush()  # per-row flush avoids ORM batch-cast against the VARCHAR column
        db.commit()


def test_compute_baselines_per_language_genre(factory):
    _seed_cohort(factory, "hi", [28], [8.0] * 30 + [6.0] * 20 + [9.0] * 10)  # n=60
    _seed_cohort(factory, "ta", [18], [7.0] * 10)  # n=10 < 50 gate
    with factory() as db:
        written = compute_rating_shape_baselines(db)
        assert written >= 3  # mid/extreme/entropy for hi:28
        baseline = get_rating_shape_baseline(db, "hi", "28")
        assert baseline is not None
        assert baseline["mid_share"] == 0.3333 or abs(baseline["mid_share"] - 20 / 60) < 0.001
        # Small cohort not computed.
        assert get_rating_shape_baseline(db, "ta", "18") is None


def test_aggregation_s6_present_with_baseline():
    reviews = []
    for i in range(40):
        rating = 10.0 if i % 2 == 0 else 1.0
        reviews.append(
            {
                "platform": "tmdb",
                "author_hash": f"u{i}",
                "rating": rating,
                "verified": None,
                "language": "hi",
                "posted_at": None,
                "timestamp_precision": "approximate",
                "release_relative_hours": None,
                "signals": {"S1": 0.2, "S2": 0.0, "S3": 0.0},
            }
        )
    baseline = {"mid_share": 0.4, "extreme_share": 0.3}
    result = aggregate_run(reviews, rating_baseline=baseline, bootstrap_iterations=20)
    s6 = result["platforms"]["tmdb"]["signals"]["S6"]
    assert s6 is not None and s6 > 0.8
    # Without baseline S6 stays unavailable (None), never an invented zero.
    result2 = aggregate_run(reviews, bootstrap_iterations=20)
    assert result2["platforms"]["tmdb"]["signals"]["S6"] is None
