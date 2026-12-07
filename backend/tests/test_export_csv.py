"""P1-26: CSV export of reviews with signals matches the API data."""

import csv
import io

from fastapi.testclient import TestClient

from app.db.models import Movie, Platform, Review, ReviewFlag, ReviewSignal, Run
from app.main import app

KEY = {"x-api-key": "dev-key"}


def test_csv_export(factory, monkeypatch):
    from app.api.routes import runs as runs_module

    monkeypatch.setattr(runs_module, "SessionLocal", factory)
    with factory() as db:
        movie = Movie(title="Export Film")
        db.add(movie)
        db.flush()
        run = Run(input_type="name", input_value="Export Film", status="completed", seed=42)
        db.add(run)
        db.flush()
        review = Review(
            movie_id=movie.id, run_id=run.id, platform=Platform.tmdb, language="en",
            text="Exportable review body with enough words to be realistic content.",
        )
        db.add(review)
        db.flush()
        db.add(ReviewSignal(review_id=review.id, signal="S1", value=0.4, confidence=0.5, available=True))
        db.add(ReviewSignal(review_id=review.id, signal="S3", value=1.0, confidence=0.9, available=True))
        db.add(ReviewFlag(review_id=review.id, code="template_phrase", severity="high", weight=1.0, evidence={}))
        db.commit()
        run_id = run.id

    client = TestClient(app, raise_server_exceptions=False)
    response = client.get(f"/api/v1/runs/{run_id}/export", headers=KEY)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert "run-" in response.headers["content-disposition"]

    rows = list(csv.DictReader(io.StringIO(response.text)))
    assert len(rows) == 1
    row = rows[0]
    assert row["platform"] == "tmdb"
    assert row["S1"] == "0.4"
    assert row["S3"] == "1.0"
    assert row["S5"] == ""
    assert row["flags"] == "template_phrase"
    assert row["risk"] != ""

    # Unsupported format is a clean problem response, missing run is 404.
    assert client.get(f"/api/v1/runs/{run_id}/export?format=parquet", headers=KEY).status_code == 400
    assert client.get("/api/v1/runs/999999/export", headers=KEY).status_code == 404
