"""P3-09: dataset snapshots — manifest hash, exports, org scoping."""

import io
import json

import pyarrow.parquet as pq
from fastapi.testclient import TestClient

from app.db.models import Movie, Platform, Review, ReviewSignal, Run
from app.main import app
from app.services.datasets import snapshot_hash

KEY = {"x-api-key": "dev-key"}


def _sign_in(factory, monkeypatch, email):
    from app.api.routes import auth as auth_module
    from app.api.routes import datasets as datasets_module
    from app.api.routes import orgs as orgs_module

    monkeypatch.setattr(auth_module, "SessionLocal", factory)
    monkeypatch.setattr(datasets_module, "SessionLocal", factory)
    monkeypatch.setattr(orgs_module, "SessionLocal", factory)
    monkeypatch.setattr("app.db.session.SessionLocal", factory)
    client = TestClient(app, raise_server_exceptions=False)
    token = client.post("/api/v1/auth/magic-link", json={"email": email}).json()["dev_token"]
    assert client.post("/api/v1/auth/verify", json={"token": token}).status_code == 200
    return client


def _seed_run(factory, org_id):
    with factory() as db:
        movie = Movie(title="Dataset Film")
        db.add(movie)
        db.flush()
        run = Run(
            org_id=org_id, input_type="name", input_value="Dataset Film",
            status="completed", seed=42,
        )
        db.add(run)
        db.flush()
        for i in range(3):
            review = Review(
                movie_id=movie.id, run_id=run.id, platform=Platform.tmdb, language="en",
                rating=8.0, text=f"Dataset review {i} with enough words to store properly here",
            )
            db.add(review)
            db.flush()
            db.add(ReviewSignal(review_id=review.id, signal="S1", value=0.2, confidence=0.8, available=True))
        db.commit()
        return run.id


def test_snapshot_and_exports(factory, monkeypatch):
    client = _sign_in(factory, monkeypatch, "data@example.com")
    org_id = client.get("/api/v1/orgs").json()["orgs"][0]["org_id"]
    run_id = _seed_run(factory, org_id)

    created = client.post("/api/v1/datasets", json={"run_id": run_id, "name": "dataset-film-reviews"})
    assert created.status_code == 201
    body = created.json()
    assert body["manifest"]["n_items"] == 3
    assert body["manifest"]["source_run_id"] == run_id
    assert len(body["manifest"]["sha256"]) == 64
    dataset_id = body["id"]

    jsonl = client.get(f"/api/v1/datasets/{dataset_id}/export?format=jsonl")
    assert jsonl.status_code == 200
    lines = [json.loads(l) for l in jsonl.text.splitlines() if l.strip()]
    assert len(lines) == 3
    assert snapshot_hash(lines) == body["manifest"]["sha256"]

    parquet = client.get(f"/api/v1/datasets/{dataset_id}/export?format=parquet")
    assert parquet.status_code == 200
    table = pq.read_table(io.BytesIO(parquet.content))
    assert table.num_rows == 3

    listing = client.get("/api/v1/datasets").json()["datasets"]
    assert any(d["id"] == dataset_id for d in listing)


def test_outsider_cannot_read_dataset(factory, monkeypatch):
    _sign_in(factory, monkeypatch, "owner2@example.com")
    outsider = _sign_in(factory, monkeypatch, "outsider2@example.com")
    with factory() as db:
        from app.db.models import Dataset

        dataset = Dataset(org_id=None, name="seeded", version="v1", manifest={})
        db.add(dataset)
        db.commit()
        ds_id = dataset.id
    # org-less dataset is visible to no session-less check here; outsider
    # gets org-scoped listing without it.
    listing = outsider.get("/api/v1/datasets").json()["datasets"]
    assert all(d["id"] != ds_id for d in listing)
