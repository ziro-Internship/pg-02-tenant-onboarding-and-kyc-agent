
"""Day 12 web channel integration tests."""

import pytest

from fastapi.testclient import TestClient
from langchain_core.messages import ToolMessage

import app.api as api_module

from app.graph import build_graph
from app.llm import OfflineLLM
from app.tools import payment_tools
from app.tools.database import initialize_database


@pytest.fixture
def client(monkeypatch, tmp_path):
    db_path = tmp_path / "test_web_channel.db"
    initialize_database(db_path)

    monkeypatch.setattr(
        payment_tools,
        "DEFAULT_DB_PATH",
        db_path,
    )

    graph = build_graph(OfflineLLM())

    monkeypatch.setattr(
        api_module,
        "graph",
        graph,
    )

    with TestClient(api_module.app) as test_client:
        yield test_client


def chat(client, thread, message):
    return client.post(
        "/chat",
        json={
            "thread_id": thread,
            "message": message,
        },
    )


def approve(client, thread, decision, call_id):
    return client.post(
        "/approve",
        json={
            "thread_id": thread,
            "approve": decision,
            "tool_call_id": call_id,
        },
    )


def executed_tools(thread):
    state = api_module.graph.get_state({
        "configurable": {
            "thread_id": thread,
        }
    }).values

    return [
        message
        for message in state.get("messages", [])
        if isinstance(message, ToolMessage)
        and not (
            isinstance(message.artifact, dict)
            and message.artifact.get("executed") is False
        )
    ]


def test_web_chat_page(client):
    response = client.get("/")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "Tenant Onboarding Assistant" in response.text
    assert 'id="chat-form"' in response.text


def test_web_chat_css(client):
    response = client.get("/static/styles.css")

    assert response.status_code == 200
    assert "text/css" in response.headers["content-type"]
    assert ".app-layout" in response.text


def test_web_chat_javascript(client):
    response = client.get("/static/chat.js")

    assert response.status_code == 200
    assert "javascript" in response.headers["content-type"]
    assert 'postJSON("/chat"' in response.text
    assert 'postJSON("/approve"' in response.text


def test_web_chat_required_controls(client):
    html = client.get("/").text

    for control in [
        "message-input",
        "send-button",
        "new-chat",
        "approval-panel",
        "approve-button",
        "reject-button",
        "messages",
        "error-banner",
    ]:
        assert f'id="{control}"' in html


def test_web_chat_missing_asset(client):
    response = client.get("/static/not-found.js")

    assert response.status_code == 404


def test_web_chat_health(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"ok": True}


def test_web_chat_message(client):
    response = chat(
        client,
        "web-hello",
        "hello",
    )

    assert response.status_code == 200

    data = response.json()

    assert data["structured_response"]["message"]
    assert data["structured_response"]["status"] == "answered"
    assert data["pending_action"] is None


def test_web_chat_rag(client):
    response = chat(
        client,
        "web-rag",
        "What documents are required for KYC?",
    )

    assert response.status_code == 200

    data = response.json()["structured_response"]

    assert "kyc_policy.md" in data["message"]
    assert "search_documents" in data["tools_used"]


def test_web_chat_memory(client):
    chat(
        client,
        "web-memory",
        "My tenant ID is TEN001",
    )

    response = chat(
        client,
        "web-memory",
        "What is my tenant ID?",
    )

    assert "TEN001" in response.json()[
        "structured_response"
    ]["message"]


def test_web_chat_thread_isolation(client):
    chat(
        client,
        "web-thread-a",
        "My tenant ID is TEN001",
    )

    response = chat(
        client,
        "web-thread-b",
        "What is my tenant ID?",
    )

    message = response.json()[
        "structured_response"
    ]["message"]

    assert "TEN001" not in message
    assert "No tenant ID" in message


def test_web_chat_message_pending(client):
    thread = "web-pending"

    response = chat(
        client,
        thread,
        "send TestUser: Synthetic message",
    )

    data = response.json()

    assert data["pending_action"]["name"] == "send_message"

    assert data["structured_response"][
        "requires_approval"
    ] is True

    assert executed_tools(thread) == []


def test_web_chat_approve_message(client):
    thread = "web-approve"

    pending = chat(
        client,
        thread,
        "send TestUser: Synthetic message",
    ).json()["pending_action"]

    response = approve(
        client,
        thread,
        True,
        pending["id"],
    )

    assert response.status_code == 200

    data = response.json()

    assert data["pending_action"] is None

    assert data["structured_response"][
        "status"
    ] == "completed"

    assert len(executed_tools(thread)) == 1


def test_web_chat_reject_message(client):
    thread = "web-reject"

    pending = chat(
        client,
        thread,
        "send TestUser: Synthetic message",
    ).json()["pending_action"]

    response = approve(
        client,
        thread,
        False,
        pending["id"],
    )

    assert response.status_code == 200

    assert response.json()["structured_response"][
        "status"
    ] == "cancelled"

    assert executed_tools(thread) == []


def test_web_chat_wrong_approval_id(client):
    thread = "web-wrong-id"

    pending = chat(
        client,
        thread,
        "send TestUser: Synthetic message",
    ).json()["pending_action"]

    response = approve(
        client,
        thread,
        True,
        "incorrect-call-id",
    )

    assert response.status_code == 409
    assert executed_tools(thread) == []

    state = api_module.graph.get_state({
        "configurable": {
            "thread_id": thread,
        }
    }).values

    assert state["pending_action"] == pending


def test_web_chat_duplicate_approval(client):
    thread = "web-duplicate"

    pending = chat(
        client,
        thread,
        "send TestUser: Synthetic message",
    ).json()["pending_action"]

    first = approve(
        client,
        thread,
        True,
        pending["id"],
    )

    second = approve(
        client,
        thread,
        True,
        pending["id"],
    )

    assert first.status_code == 200
    assert second.status_code == 409
    assert len(executed_tools(thread)) == 1


def test_web_chat_payment_approval(client):
    thread = "web-payment"

    pending = chat(
        client,
        thread,
        "collect token advance TEN002 2000",
    ).json()["pending_action"]

    assert pending["name"] == "collect_token_advance"
    assert pending["args"]["amount"] == 2000
    assert executed_tools(thread) == []

    response = approve(
        client,
        thread,
        True,
        pending["id"],
    )

    assert response.status_code == 200

    data = response.json()["structured_response"]

    assert data["status"] == "completed"
    assert "No money collected" in data["message"]
    assert len(executed_tools(thread)) == 1


def test_web_chat_blank_input(client):
    response = chat(
        client,
        "web-blank",
        "   ",
    )

    assert response.status_code == 422


def test_web_chat_financial_guardrail(client):
    response = chat(
        client,
        "web-financial",
        "Calculate rent 2000 + 500",
    )

    assert response.status_code == 200

    data = response.json()["structured_response"]

    assert "Financial calculations" in data["message"]
    assert data["tools_used"] == []


def test_web_chat_blocks_chat_while_pending(client):
    thread = "web-pending-chat"

    chat(
        client,
        thread,
        "send TestUser: Synthetic message",
    )

    response = chat(
        client,
        thread,
        "hello",
    )

    assert response.status_code == 409


def test_web_chat_legacy_approval_compatibility(client):
    thread = "web-legacy"

    chat(
        client,
        thread,
        "send TestUser: Synthetic message",
    )

    response = client.post(
        "/approve",
        json={
            "thread_id": thread,
            "approve": False,
        },
    )

    assert response.status_code == 200

    assert response.json()["structured_response"][
        "status"
    ] == "cancelled"


def test_web_chat_stale_approval_cannot_approve_new_action(client):
    thread = "web-stale"

    first = chat(
        client,
        thread,
        "send TestUser: First synthetic message",
    ).json()["pending_action"]

    cancelled = approve(
        client,
        thread,
        False,
        first["id"],
    )

    assert cancelled.status_code == 200

    second = chat(
        client,
        thread,
        "send TestUser: Second synthetic message",
    ).json()["pending_action"]

    assert first["id"] != second["id"]

    stale = approve(
        client,
        thread,
        True,
        first["id"],
    )

    assert stale.status_code == 409
    assert executed_tools(thread) == []
