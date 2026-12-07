"""P1-22: review explorer API — cursor pagination, filters, detail."""

import pytest
from fastapi.testclient import TestClient

from app.db.models import Movie, Platform, Review, ReviewFlag, ReviewSignal, Run
from app.main import app

KEY = {"x-api-key": "dev-key"}


def _seed(factory):
    with factory() as db:
        movie = Movie(title="Explorer Film")
        db.add(movie)
        db.flush()
        run = Run(input_type="name", input_value="Explorer Film", status="completed", seed=42)
        db.add(run)
        db.flush()
        specs = [
            # platform, language, s1, extra signals, flags
            ("tmdb", "en", 0.1, {}, []),
            ("tmdb", "en", 0.5, {}, [("template_phrase", "medium", 0.5)]),
            ("reddit", "hinglish", 0.9, {"S3": 1.0}, [("template_phrase", "high", 1.0), ("deceptive_probability_high", "high", 0.9)]),
            ("bookmyshow", "hi", 0.3, {"S5": 0.9}, [("rating_text_mismatch", "medium", 0.9)]),
            ("tmdb", "en", 0.7, {}, []),
        ]
        ids = []
        for idx, (platform, language, s1, extra, flags) in enumerate(specs):
            review = Review(
                movie_id=movie.id,
                run_id=run.id,
                platform=Platform(platform),
                language=language,
                rating=10.0 if idx == 3 else None,
                text=f"Seeded review body number {idx} with enough words to matter here.",
                author_hash=f"hash-{idx}",
            )
            db.add(review)
            db.flush()
            ids.append(review.id)
            db.add(ReviewSignal(review_id=review.id, signal="S1", value=s1, confidence=0.5, available=True))
            db.add(ReviewSignal(review_id=review.id, signal="S2", value=0.0, confidence=1.0, available=True))
            for code, value in extra.items():
                db.add(ReviewSignal(review_id=review.id, signal=code, value=value, confidence=0.5, available=True))
            for code, severity, weight in flags:
                db.add(ReviewFlag(review_id=review.id, code=code, severity=severity, weight=weight, evidence={}))
        db.commit()
        return run.id, ids


@pytest.fixture
def seeded(factory, monkeypatch):
    from app.api.routes import runs as runs_module

    monkeypatch.setattr(runs_module, "SessionLocal", factory)
    run_id, ids = _seed(factory)
    return TestClient(app, raise_server_exceptions=False), run_id, ids


def test_pagination_walks_all_reviews_without_duplicates(seeded):
    client, run_id, ids = seeded
    seen: list[int] = []
    cursor = None
    for _ in range(10):
        url = f"/api/v1/runs/{run_id}/reviews?limit=2"
        if cursor:
            url += f"&cursor={cursor}"
        response = client.get(url, headers=KEY)
        assert response.status_code == 200
        body = response.json()
        seen.extend(item["review_id"] for item in body["items"])
        if not body["has_more"]:
            break
        cursor = body["next_cursor"]
        assert cursor
    assert sorted(seen) == sorted(ids)
    assert len(seen) == len(set(seen))


def test_sorted_by_risk_descending(seeded):
    client, run_id, _ids = seeded
    from app.core.limiter import limiter

    limiter.reset()
    body = client.get(f"/api/v1/runs/{run_id}/reviews?limit=50", headers=KEY).json()
    risks = [item["risk"] for item in body["items"]]
    assert risks == sorted(risks, reverse=True)
    assert body["total_estimate"] == 5


def test_platform_and_risk_filters(seeded):
    client, run_id, _ids = seeded
    body = client.get(f"/api/v1/runs/{run_id}/reviews?platform=tmdb", headers=KEY).json()
    assert body["total_estimate"] == 3
    assert all(i["platform"] == "tmdb" for i in body["items"])

    body = client.get(f"/api/v1/runs/{run_id}/reviews?min_risk=60", headers=KEY).json()
    assert body["total_estimate"] >= 1
    assert all(i["risk"] >= 60 for i in body["items"])


def test_signal_filter_and_detail_endpoint(seeded):
    client, run_id, ids = seeded
    body = client.get(f"/api/v1/runs/{run_id}/reviews?signal=S3", headers=KEY).json()
    assert body["total_estimate"] == 1  # only the reddit spec carries an S3 signal row

    detail = client.get(f"/api/v1/runs/{run_id}/reviews/{ids[2]}", headers=KEY)
    assert detail.status_code == 200
    payload = detail.json()
    assert {s["signal"] for s in payload["signals"]} >= {"S1", "S2", "S3"}
    assert {f["code"] for f in payload["flags"]} == {"template_phrase", "deceptive_probability_high"}
    assert payload["risk"] is not None and payload["band"] == "high"


def test_cross_run_review_is_404(seeded):
    client, run_id, ids = seeded
    assert client.get(f"/api/v1/runs/{run_id + 999}/reviews/{ids[0]}", headers=KEY).status_code == 404
    assert client.get(f"/api/v1/runs/{run_id}/reviews/999999", headers=KEY).status_code == 404
    assert client.get(f"/api/v1/runs/{run_id}/reviews?cursor=bad.cursor", headers=KEY).status_code == 400
