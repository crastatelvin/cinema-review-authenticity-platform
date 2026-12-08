"""P3-10: AI gateway — provider config, tool loop, template fallback."""

import json

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.db.models import Run
from app.main import app
from app.services import ai_gateway

KEY = {"x-api-key": "dev-key"}
PROVIDERS = json.dumps(
    [{"name": "fakecloud", "base_url": "https://ai.example.com/v1", "api_key": "sk-test", "model": "fake-1"}]
)


class _FakeResponse:
    def __init__(self, payload):
        self._payload = payload

    def raise_for_status(self):
        pass

    def json(self):
        return self._payload


class _FakeClient:
    """First call: tool_call; second call: final answer echoing tool data."""

    calls: list[dict] = []

    def __init__(self, *a, **k):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *e):
        return False

    async def post(self, url, **kwargs):
        payload = kwargs.get("json")
        self.calls.append(payload)
        messages = payload["messages"]
        if any(m.get("role") == "tool" for m in messages):
            tool_content = next(m["content"] for m in messages if m.get("role") == "tool")
            parsed = json.loads(tool_content)
            risk = parsed["aggregation"]["risk_overall"]
            return _FakeResponse(
                {"choices": [{"message": {"role": "assistant", "content": f"Risk is {risk} per stored data."}}]}
            )
        return _FakeResponse(
            {
                "choices": [
                    {
                        "message": {
                            "role": "assistant",
                            "content": None,
                            "tool_calls": [
                                {
                                    "id": "call_1",
                                    "type": "function",
                                    "function": {"name": "get_run_summary", "arguments": json.dumps({"run_id": 7})},
                                }
                            ],
                        }
                    }
                ]
            }
        )


@pytest.fixture
def _providers(monkeypatch):
    monkeypatch.setattr(settings, "ai_providers_json", PROVIDERS)


def test_providers_listing_hides_keys(_providers):
    listed = ai_gateway.list_providers()
    assert listed == [{"name": "fakecloud", "model": "fake-1", "base_url": "https://ai.example.com/v1"}]
    assert "sk-test" not in json.dumps(listed)


def test_chat_tool_loop_uses_stored_aggregates(factory, monkeypatch, _providers):
    monkeypatch.setattr(ai_gateway.httpx, "AsyncClient", _FakeClient)
    _FakeClient.calls = []
    with factory() as db:
        run = Run(
            id=7,
            input_type="name",
            input_value="Tool Film",
            status="completed",
            seed=42,
            stats={"aggregation": {"risk_overall": 55.0}},
        )
        db.add(run)
        db.commit()
    from app.api.routes import chat_v1 as chat_module

    monkeypatch.setattr(chat_module, "SessionLocal", factory)
    client = TestClient(app, raise_server_exceptions=False)
    response = client.post("/api/v1/chat", json={"message": "What is the risk?", "run_id": 7}, headers=KEY)
    assert response.status_code == 200
    assert response.json()["reply"] == "Risk is 55.0 per stored data."
    assert len(_FakeClient.calls) == 2  # tool round-trip happened


def test_chat_falls_back_to_template_without_providers(monkeypatch):
    monkeypatch.setattr(settings, "ai_providers_json", "")
    client = TestClient(app, raise_server_exceptions=False)
    response = client.post("/api/v1/chat", json={"message": "hello there"}, headers=KEY)
    assert response.status_code == 200
    assert response.json()["provider"] == "template"
    assert response.json()["reply"]

    streamed = client.post("/api/v1/chat/stream", json={"message": "hello there"}, headers=KEY)
    assert streamed.status_code == 200
    assert "data:" in streamed.text
