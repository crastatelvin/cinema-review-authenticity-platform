"""P1-11: IMDb fails soft with a coverage note; corpus mode works."""

import asyncio
import csv
import os
from pathlib import Path

import psycopg
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.models import Run, Title
from app.scrapers import scraped_sources
from app.scrapers.base import NormalizedReview
from app.scrapers.scraped_sources import IMDBSource, ScrapedSource
from app.services import analysis_service, run_execution, source_planner

TEST_DB_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://postgres:postgres@localhost:5432/cineverity_test",
)


def test_disabled_by_default_fails_soft(monkeypatch):
    monkeypatch.setattr(scraped_sources.settings, "imdb_reviews_mode", "disabled")
    source = IMDBSource()
    rows = asyncio.run(source.fetch_reviews("Jawan"))
    assert rows == []
    assert source.coverage_note and "not collected" in source.coverage_note


def test_corpus_mode_reads_matching_rows(tmp_path, monkeypatch):
    corpus = tmp_path / "imdb.csv"
    with corpus.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["imdb_id", "title", "rating", "review_text", "date", "author", "url"])
        writer.writerow(["tt15354916", "Jawan", "9", "An electrifying mass entertainer with a superb interval block scene.", "2023-09-07", "fan1", ""])
        writer.writerow(["tt9999999", "Other Film", "5", "Unrelated review text that should be filtered out here.", "2023-01-01", "fan2", ""])

    monkeypatch.setattr(scraped_sources.settings, "imdb_reviews_mode", "corpus")
    monkeypatch.setattr(scraped_sources.settings, "imdb_corpus_path", str(corpus))
    source = IMDBSource()
    rows = asyncio.run(source.fetch_reviews("https://www.imdb.com/title/tt15354916/reviews/"))
    assert len(rows) == 1
    assert rows[0].rating == 9.0 and rows[0].rating_scale == "10"
    assert rows[0].posted_at is not None
    assert source.coverage_note is None


def test_corpus_missing_file_fails_soft(tmp_path, monkeypatch):
    monkeypatch.setattr(scraped_sources.settings, "imdb_reviews_mode", "corpus")
    monkeypatch.setattr(scraped_sources.settings, "imdb_corpus_path", str(tmp_path / "nope.csv"))
    source = IMDBSource()
    assert asyncio.run(source.fetch_reviews("Jawan")) == []
    assert "not found" in (source.coverage_note or "")


def test_licensed_mode_delegates_to_permitted_fetch(monkeypatch):
    monkeypatch.setattr(scraped_sources.settings, "imdb_reviews_mode", "licensed")
    calls = []

    async def fake_parent_fetch(self, query):
        calls.append(query)
        return [NormalizedReview(platform="imdb", text="Licensed path review text for testing purposes.")]

    monkeypatch.setattr(ScrapedSource, "fetch_reviews", fake_parent_fetch)
    source = IMDBSource()
    rows = asyncio.run(source.fetch_reviews("https://www.imdb.com/title/tt15354916/reviews/"))
    assert len(rows) == 1 and calls


# --- executor integration: coverage note surfaces as skipped source --------


@pytest.fixture(scope="module")
def factory():
    from alembic import command
    from alembic.config import Config

    admin_url = TEST_DB_URL.rsplit("/", 1)[0] + "/postgres"
    db_name = TEST_DB_URL.rsplit("/", 1)[1]
    with psycopg.connect(admin_url.replace("postgresql+psycopg", "postgresql"), autocommit=True) as conn:
        conn.execute(f'DROP DATABASE IF EXISTS "{db_name}" WITH (FORCE)')
        conn.execute(f'CREATE DATABASE "{db_name}"')
    cfg = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    cfg.set_main_option("sqlalchemy.url", TEST_DB_URL)
    command.upgrade(cfg, "head")
    engine = create_engine(TEST_DB_URL)
    yield sessionmaker(bind=engine)
    engine.dispose()


class _Good:
    platform = "tmdb"

    async def fetch_reviews(self, query):
        return [NormalizedReview(platform="tmdb", text="An ordinary review with enough words in it.")]


def test_executor_surfaces_imdb_coverage_note(factory, monkeypatch, tmp_path):
    monkeypatch.setattr(run_execution, "SessionLocal", factory)
    monkeypatch.setattr(analysis_service, "predict_fake_probability", lambda text: 0.1)
    monkeypatch.setattr(source_planner.settings, "imdb_reviews_mode", "corpus")
    monkeypatch.setattr(scraped_sources.settings, "imdb_reviews_mode", "corpus")
    monkeypatch.setattr(scraped_sources.settings, "imdb_corpus_path", str(tmp_path / "missing.csv"))

    class _NoRedis:
        def xadd(self, *a, **k):
            pass

    monkeypatch.setattr(run_execution, "_redis_client", lambda: _NoRedis())
    monkeypatch.setattr(
        run_execution, "_source_class", lambda key: {"tmdb": _Good, "imdb": IMDBSource}.get(key)
    )

    with factory() as db:
        title = Title(name="Jawan", original_language="hi", year=2023)
        db.add(title)
        db.flush()
        run = Run(title_id=title.id, input_type="name", input_value="Jawan", status="queued", seed=42)
        db.add(run)
        db.commit()
        run_id = run.id

    assert run_execution.execute_run(run_id) == "completed"
    with factory() as db:
        coverage = db.get(Run, run_id).stats["coverage"]
    imdb_skip = [s for s in coverage["skipped"] if s["key"] == "imdb"]
    assert imdb_skip and "corpus not found" in imdb_skip[0]["reason"]
    assert coverage["status"] == "partial"
