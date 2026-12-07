"""P1-35: embeddings persisted with model tag; S2 vector path fires."""

from app.db.models import Review, ReviewEmbedding, ReviewFlag, ReviewSignal, Run, Title
from app.engine.signals import compute_signals
from app.scrapers.base import NormalizedReview
from app.services import run_execution


def _row(text):
    return {
        "platform": "tmdb",
        "text": text,
        "rating": None,
        "author_hash": None,
        "language": "en",
        "script": "latin",
        "posted_at": None,
        "timestamp_precision": "approximate",
        "source_url": None,
        "verified": None,
    }


def _vec(seed_byte):
    # Deterministic 384-dim unit-ish vectors: same seed -> cosine 1.
    return [1.0 if j % 32 == seed_byte else 0.0 for j in range(384)]


def test_s2_vector_path_flags_paraphrase_duplicate(monkeypatch):
    monkeypatch.setattr("app.engine.signals.predict_fake_probability", lambda t: 0.1)
    rows = [
        _row("The interval block scene gave me goosebumps in the theatre hall"),
        _row("Interval block moment was thunderous for the crowd assembled there"),
        _row("A completely unrelated remark about the background score design"),
    ]
    vectors = [_vec(1), _vec(1), _vec(7)]
    results = compute_signals(rows, embedding_vectors=vectors)

    first_signals, first_flags = results[0]
    s2 = next(s for s in first_signals if s.signal == "S2")
    assert s2.value == 1.0
    assert s2.evidence["method"] == "embedding"
    assert s2.evidence["max_cosine"] >= 0.92
    assert any(f.code == "near_duplicate" for f in first_flags)

    third_signals, third_flags = results[2]
    s2_third = next(s for s in third_signals if s.signal == "S2")
    assert s2_third.value == 0.0
    assert not any(f.code == "near_duplicate" for f in third_flags)


class _StubSource:
    platform = "tmdb"

    async def fetch_reviews(self, query):
        return [
            NormalizedReview(platform="tmdb", text="The interval block gave me goosebumps in the hall", author="A", source_url="https://example.com/stub"),
            NormalizedReview(platform="tmdb", text="Interval block moment thundered through the crowd", author="B", source_url="https://example.com/stub"),
            NormalizedReview(platform="tmdb", text="Quiet character drama with gentle humour throughout", author="C", source_url="https://example.com/stub"),
        ]


class _NoRedis:
    def xadd(self, *a, **k):
        pass


def test_embeddings_persisted_with_model_tag(factory, monkeypatch):
    monkeypatch.setattr(run_execution, "SessionLocal", factory)
    monkeypatch.setattr(run_execution, "_redis_client", lambda: _NoRedis())
    monkeypatch.setattr(run_execution, "_source_class", lambda key: _StubSource if key == "tmdb" else None)
    monkeypatch.setattr("app.engine.signals.predict_fake_probability", lambda t: 0.1)
    monkeypatch.setattr("app.services.analysis_service.predict_fake_probability", lambda t: 0.1)

    with factory() as db:
        title = Title(name="Embed Film", original_language="en", year=2023)
        db.add(title)
        db.flush()
        run = Run(title_id=title.id, input_type="name", input_value="Embed Film", status="queued", seed=42)
        db.add(run)
        db.commit()
        run_id = run.id

    assert run_execution.execute_run(run_id) == "completed"

    with factory() as db:
        run = db.get(Run, run_id)
        assert run.stats["persisted"]["embeddings_written"] == 3
        embeddings = (
            db.query(ReviewEmbedding)
            .join(Review, ReviewEmbedding.review_id == Review.id)
            .filter(Review.run_id == run_id)
            .all()
        )
        assert len(embeddings) == 3
        assert all(e.model == "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2" for e in embeddings)
        assert all(e.dim == 384 for e in embeddings)

        # The interval pair (conftest fake encoder maps both to one vector)
        # must carry S2=1 via the embedding method + near_duplicate flag.
        interval_reviews = db.query(Review).filter(Review.run_id == run_id, Review.text.ilike("%interval%")).all()
        assert len(interval_reviews) == 2
        for review in interval_reviews:
            s2 = (
                db.query(ReviewSignal)
                .filter(ReviewSignal.review_id == review.id, ReviewSignal.signal == "S2")
                .one()
            )
            assert s2.value == 1.0 and s2.evidence["method"] == "embedding"
        codes = {
            f.code
            for f in db.query(ReviewFlag)
            .join(Review, ReviewFlag.review_id == Review.id)
            .filter(Review.run_id == run_id)
            .all()
        }
        assert "near_duplicate" in codes


def test_embedding_failure_is_not_fatal(factory, monkeypatch):
    def boom(texts):
        raise RuntimeError("model unavailable")

    monkeypatch.setattr(run_execution, "encode_texts", boom)
    monkeypatch.setattr(run_execution, "SessionLocal", factory)
    monkeypatch.setattr(run_execution, "_redis_client", lambda: _NoRedis())
    monkeypatch.setattr(run_execution, "_source_class", lambda key: _StubSource if key == "tmdb" else None)
    monkeypatch.setattr("app.engine.signals.predict_fake_probability", lambda t: 0.1)
    monkeypatch.setattr("app.services.analysis_service.predict_fake_probability", lambda t: 0.1)

    with factory() as db:
        title = Title(name="Embed Fail Film", original_language="en", year=2023)
        db.add(title)
        db.flush()
        run = Run(title_id=title.id, input_type="name", input_value="Embed Fail Film", status="queued", seed=42)
        db.add(run)
        db.commit()
        run_id = run.id

    assert run_execution.execute_run(run_id) == "completed"
    with factory() as db:
        assert db.get(Run, run_id).stats["persisted"]["embeddings_written"] == 0
