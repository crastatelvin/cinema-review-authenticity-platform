"""P1-41: edited/deleted review detection across re-runs of one title."""

from app.db.models import Review, Run, Title
from app.scrapers.base import NormalizedReview
from app.services import run_execution


class _NoRedis:
    def xadd(self, *a, **k):
        pass


def _source(reviews):
    class _Source:
        platform = "tmdb"

        async def fetch_reviews(self, query):
            return reviews

    return _Source


def _run(factory, title_id, reviews):
    with factory() as db:
        run = Run(title_id=title_id, input_type="name", input_value="Lifecycle Film", status="queued", seed=42)
        db.add(run)
        db.commit()
        run_id = run.id
    monkeypatch_class = _source(reviews)
    return run_id, monkeypatch_class


def _review(text, url):
    return NormalizedReview(platform="tmdb", text=text, source_url=url, author="someone")


def test_edited_and_removed_reviews_detected(factory, monkeypatch):
    monkeypatch.setattr(run_execution, "SessionLocal", factory)
    monkeypatch.setattr(run_execution, "_redis_client", lambda: _NoRedis())
    monkeypatch.setattr("app.engine.signals.predict_fake_probability", lambda t: 0.1)
    monkeypatch.setattr("app.services.analysis_service.predict_fake_probability", lambda t: 0.1)

    with factory() as db:
        title = Title(name="Lifecycle Film", original_language="en", year=2023)
        db.add(title)
        db.commit()
        title_id = title.id

    url_a, url_b = "https://example.com/a", "https://example.com/b"
    v1 = [
        _review("Original wording of review alpha with enough length to store", url_a),
        _review("Review bravo wording that will vanish by the second run here", url_b),
    ]
    run1, cls1 = _run(factory, title_id, v1)
    monkeypatch.setattr(run_execution, "_source_class", lambda key: cls1 if key == "tmdb" else None)
    assert run_execution.execute_run(run1) == "completed"

    v2 = [
        # Same URL (identity), edited text.
        _review("Completely rewritten wording for review alpha after an edit spree", url_a),
        _review("Brand new review charlie discussing the film at some length here", "https://example.com/c"),
    ]
    _run2, cls2 = _run(factory, title_id, v2)
    monkeypatch.setattr(run_execution, "_source_class", lambda key: cls2 if key == "tmdb" else None)
    assert run_execution.execute_run(_run2) == "completed"

    with factory() as db:
        run2 = db.get(Run, _run2)
        lifecycle = run2.stats["persisted"]["lifecycle"]
        assert lifecycle["edited"] == 1
        assert lifecycle["removed"] == 1  # bravo vanished
        assert lifecycle["new"] == 1  # charlie

        old_a = db.query(Review).filter(Review.run_id == run1, Review.source_url == url_a).one()
        assert old_a.is_deleted is True  # superseded by the edit
        old_b = db.query(Review).filter(Review.run_id == run1, Review.source_url == url_b).one()
        assert old_b.is_deleted is True  # removed upstream

        new_a = db.query(Review).filter(Review.run_id == _run2, Review.source_url == url_a).one()
        assert new_a.identity_key == old_a.identity_key  # stable across the edit
        assert new_a.first_seen_at == old_a.first_seen_at  # lineage carried over
        assert new_a.content_hash != old_a.content_hash
