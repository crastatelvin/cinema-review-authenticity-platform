"""P3-07: Parquet + PDF exports round-trip."""

import io

import pyarrow.parquet as pq
from fastapi.testclient import TestClient

from app.db.models import Movie, Platform, Review, ReviewFlag, ReviewSignal, Run
from app.main import app

KEY = {"x-api-key": "dev-key"}


def _seed(factory):
    with factory() as db:
        movie = Movie(title="Export2 Film")
        db.add(movie)
        db.flush()
        run = Run(
            input_type="name",
            input_value="Export2 Film",
            status="completed",
            seed=42,
            stats={
                "coverage": {"status": "partial"},
                "aggregation": {
                    "risk_overall": 55.0,
                    "band": "elevated",
                    "ci_low": 50.0,
                    "ci_high": 60.0,
                    "platforms": {"tmdb": {"risk": 55.0, "band": "elevated", "n": 1}},
                },
            },
        )
        db.add(run)
        db.flush()
        review = Review(
            movie_id=movie.id, run_id=run.id, platform=Platform.tmdb, language="en",
            text="Exportable review body with enough words to be realistic content here.",
        )
        db.add(review)
        db.flush()
        db.add(ReviewSignal(review_id=review.id, signal="S1", value=0.4, confidence=0.5, available=True))
        db.add(ReviewFlag(review_id=review.id, code="template_phrase", severity="high", weight=1.0, evidence={}))
        db.commit()
        return run.id


def test_parquet_export(factory, monkeypatch):
    from app.api.routes import runs as runs_module

    monkeypatch.setattr(runs_module, "SessionLocal", factory)
    run_id = _seed(factory)
    client = TestClient(app, raise_server_exceptions=False)
    response = client.get(f"/api/v1/runs/{run_id}/export?format=parquet", headers=KEY)
    assert response.status_code == 200
    assert "parquet" in response.headers["content-type"]
    table = pq.read_table(io.BytesIO(response.content))
    assert table.num_rows == 1
    assert table.column_names[0] == "review_id"
    assert table.column("flags").to_pylist() == ["template_phrase"]


def test_pdf_export(factory, monkeypatch):
    from app.api.routes import runs as runs_module

    monkeypatch.setattr(runs_module, "SessionLocal", factory)
    run_id = _seed(factory)
    client = TestClient(app, raise_server_exceptions=False)
    response = client.get(f"/api/v1/runs/{run_id}/export?format=pdf", headers=KEY)
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.content[:4] == b"%PDF"
    assert len(response.content) > 1000
    # Producer string is uncompressed in the trailer; text streams are
    # Flate/ASCII85-encoded by ReportLab.
    assert b"ReportLab" in response.content
