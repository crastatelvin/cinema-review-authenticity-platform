"""P1-14: per-review signals S1-S5 computed and persisted with flags."""

import asyncio
import os
from pathlib import Path

import psycopg
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.models import Review, ReviewFlag, ReviewSignal, Run, Title
from app.engine.signals import compute_signals
from app.scrapers.base import NormalizedReview
from app.services import run_execution

DUP_TEXT = "An enjoyable one-time watch with solid production values overall."
TEMPLATE_TEXT = "boring waste awful blockbuster of the year must watch gymnastics show"


@pytest.fixture(scope="module")
def factory():
    from alembic import command
    from alembic.config import Config

    test_db_url = os.environ.get(
        "TEST_DATABASE_URL",
        "postgresql+psycopg://postgres:postgres@localhost:5432/cineverity_test",
    )
    admin_url = test_db_url.rsplit("/", 1)[0] + "/postgres"
    db_name = test_db_url.rsplit("/", 1)[1]
    with psycopg.connect(admin_url.replace("postgresql+psycopg", "postgresql"), autocommit=True) as conn:
        conn.execute(f'DROP DATABASE IF EXISTS "{db_name}" WITH (FORCE)')
        conn.execute(f'CREATE DATABASE "{db_name}"')
    cfg = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    cfg.set_main_option("sqlalchemy.url", test_db_url)
    command.upgrade(cfg, "head")
    engine = create_engine(test_db_url)
    yield sessionmaker(bind=engine)
    engine.dispose()


def _row(text, rating=None, platform="tmdb"):
    return {
        "platform": platform,
        "text": text,
        "rating": rating,
        "rating_scale": "10" if rating is not None else None,
        "author": None,
        "author_hash": None,
        "language": "en",
        "script": "latin",
        "posted_at": None,
        "timestamp_precision": "approximate",
        "source_url": None,
        "verified": None,
    }


def test_engine_signals_unit(monkeypatch):
    monkeypatch.setattr("app.engine.signals.predict_fake_probability", lambda t: 0.9)
    rows = [_row(DUP_TEXT), _row(DUP_TEXT), _row(TEMPLATE_TEXT, rating=10)]
    results = compute_signals(rows)

    for signals, _flags in results:
        codes = {s.signal for s in signals}
        assert {"S1", "S2", "S3"} <= codes  # S1-S3 always available

    dup_signals, dup_flags = results[0]
    assert next(s for s in dup_signals if s.signal == "S2").value == 1.0
    assert any(f.code == "exact_duplicate" for f in dup_flags)
    assert any(f.code == "deceptive_probability_high" for f in dup_flags)  # S1=0.9 stub

    tmpl_signals, tmpl_flags = results[2]
    assert next(s for s in tmpl_signals if s.signal == "S3").value == 1.0
    flag_codes = {f.code for f in tmpl_flags}
    assert "template_phrase" in flag_codes
    assert "rating_text_mismatch" in flag_codes  # 10/10 with negative text
    # No rating on dup rows -> no S5 row (missing, not zero)
    assert "S5" not in {s.signal for s in dup_signals}


class _StubSource:
    platform = "tmdb"

    async def fetch_reviews(self, query):
        return [
            NormalizedReview(platform="tmdb", text=DUP_TEXT, author="Alice"),
            NormalizedReview(platform="tmdb", text=DUP_TEXT, author="Bob"),
            NormalizedReview(platform="tmdb", text=TEMPLATE_TEXT, rating=10.0, author="Carol"),
        ]


def test_signals_persisted_for_every_review(factory, monkeypatch):
    monkeypatch.setattr(run_execution, "SessionLocal", factory)
    monkeypatch.setattr("app.engine.signals.predict_fake_probability", lambda t: 0.2)
    # Legacy headline scorer also calls the (interim) model; stub both paths.
    monkeypatch.setattr("app.services.analysis_service.predict_fake_probability", lambda t: 0.2)
    monkeypatch.setattr(run_execution, "_source_class", lambda key: _StubSource if key == "tmdb" else None)

    class _NoRedis:
        def xadd(self, *a, **k):
            pass

    monkeypatch.setattr(run_execution, "_redis_client", lambda: _NoRedis())

    with factory() as db:
        title = Title(name="Signals Film", original_language="en", year=2023)
        db.add(title)
        db.flush()
        run = Run(title_id=title.id, input_type="name", input_value="Signals Film", status="queued", seed=42)
        db.add(run)
        db.commit()
        run_id = run.id

    assert run_execution.execute_run(run_id) == "completed"

    with factory() as db:
        reviews = db.query(Review).filter(Review.run_id == run_id).all()
        assert len(reviews) == 3
        for review in reviews:
            codes = {
                s.signal
                for s in db.query(ReviewSignal).filter(ReviewSignal.review_id == review.id).all()
            }
            assert {"S1", "S2", "S3"} <= codes, f"review {review.id} missing signals: {codes}"
            assert review.author is None  # raw names never stored in v2 rows
        assert {r.author_hash for r in reviews} == {
            r.author_hash for r in reviews if r.author_hash
        }
        assert all(r.author_hash for r in reviews)

        flag_codes = {
            f.code for f in db.query(ReviewFlag).join(Review, ReviewFlag.review_id == Review.id).filter(Review.run_id == run_id).all()
        }
        assert {"exact_duplicate", "template_phrase", "rating_text_mismatch"} <= flag_codes

        run = db.get(Run, run_id)
        assert run.stats["persisted"]["reviews_persisted"] == 3
        assert run.stats["persisted"]["signals"] >= 9
