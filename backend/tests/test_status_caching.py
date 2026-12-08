"""P4-02 regressions: status payload/worker checks are cached (no per-request inspect)."""

from fastapi.testclient import TestClient

from app.api.routes import status as status_module
from app.main import app


def test_status_cached_and_worker_inspect_throttled(monkeypatch):
    calls = {"inspect": 0}

    def fake_inspect():
        calls["inspect"] += 1
        return "ok"

    monkeypatch.setattr(status_module, "_inspect_worker", fake_inspect)
    status_module._STATUS_CACHE.update({"value": None, "at": 0.0})
    status_module._WORKER_CACHE.update({"value": "unknown", "at": 0.0})

    client = TestClient(app)
    first = client.get("/api/v1/status")
    assert first.status_code == 200
    assert first.json()["components"]["worker"] == "ok"
    second = client.get("/api/v1/status")
    assert second.json() == first.json()
    # One inspection total across both calls (payload cache + worker cache).
    assert calls["inspect"] == 1
    # Leave no cached payload behind for other tests using this process.
    status_module._STATUS_CACHE.update({"value": None, "at": 0.0})
    status_module._WORKER_CACHE.update({"value": "unknown", "at": 0.0})
