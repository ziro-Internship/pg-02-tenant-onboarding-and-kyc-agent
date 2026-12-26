"""Public demo access controls with synthetic credentials and data."""

import pytest
from fastapi.testclient import TestClient

import app.api as api
from app import demo_security
from app.graph import build_graph
from app.llm import OfflineLLM


@pytest.fixture
def protected(monkeypatch):
    monkeypatch.setenv("PG02_DEMO_AUTH_REQUIRED", "true")
    monkeypatch.setenv("PG02_DEMO_USER", "demo")
    monkeypatch.setenv("PG02_DEMO_PASSWORD", "test-password-123456")
    monkeypatch.setenv("PG02_DEMO_SESSION_SECRET", "test-session-secret-0123456789-abcdefgh")
    monkeypatch.setattr(api, "graph", build_graph(OfflineLLM()))
    demo_security._requests.clear()
    yield
    demo_security._requests.clear()


def test_health_public_other_routes_protected(protected):
    with TestClient(api.app, base_url="https://demo.test") as client:
        assert client.get("/health").status_code == 200
        for path in ("/", "/static/chat.js", "/docs"):
            assert client.get(path).status_code == 401
        assert client.post("/chat", json={}).status_code == 401
        assert client.get("/", auth=("demo", "bad")).status_code == 401
        assert client.get("/", auth=("demo", "test-password-123456")).status_code == 200
        cookie = client.cookies.get(demo_security.COOKIE)
        assert cookie


def test_session_isolation_and_approval(protected):
    auth = ("demo", "test-password-123456")
    with TestClient(api.app, base_url="https://demo.test") as first, TestClient(
        api.app, base_url="https://demo.test"
    ) as second:
        first.get("/", auth=auth)
        second.get("/", auth=auth)
        pending = first.post("/chat", auth=auth, json={
            "thread_id": "same", "message": "send TestUser: synthetic message"
        }).json()["pending_action"]
        other = second.post("/approve", auth=auth, json={
            "thread_id": "same", "approve": True, "tool_call_id": pending["id"]
        })
        assert other.status_code == 409
        accepted = first.post("/approve", auth=auth, json={
            "thread_id": "same", "approve": True, "tool_call_id": pending["id"]
        })
        assert accepted.status_code == 200
        assert accepted.json()["structured_response"]["status"] == "completed"


def test_rate_limit_and_cross_origin(protected, monkeypatch):
    auth = ("demo", "test-password-123456")
    monkeypatch.setattr(demo_security, "MAX_REQUESTS", 2)
    with TestClient(api.app, base_url="https://demo.test") as client:
        assert client.post("/chat", auth=auth, headers={"Origin": "https://evil.test"}, json={}).status_code == 403
        assert client.get("/", auth=auth).status_code == 200
        assert client.get("/", auth=auth).status_code == 429
        assert client.get("/health").status_code == 200


def test_missing_configuration_fails_closed(protected, monkeypatch):
    monkeypatch.delenv("PG02_DEMO_PASSWORD")
    with pytest.raises(RuntimeError):
        demo_security.validate_configuration()
    with TestClient(api.app, base_url="https://demo.test") as client:
        assert client.get("/").status_code == 503
