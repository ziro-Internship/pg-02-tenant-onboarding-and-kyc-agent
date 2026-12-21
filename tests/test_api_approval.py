
"""Tests for API approval, cancellation and structured responses."""

import pytest

from fastapi.testclient import TestClient
from langchain_core.messages import ToolMessage

import app.api as api_module

from app.graph import build_graph
from app.llm import OfflineLLM
from app.prompts.output_schema import AgentResponse


@pytest.fixture
def client(monkeypatch):
    """Use an isolated offline graph for every test."""

    test_graph = build_graph(OfflineLLM())

    monkeypatch.setattr(
        api_module,
        "graph",
        test_graph,
    )

    with TestClient(api_module.app) as test_client:
        yield test_client


def request_message(client, thread_id):
    """Create a simulated message awaiting approval."""

    response = client.post(
        "/chat",
        json={
            "thread_id": thread_id,
            "message": "send TestUser: synthetic message",
        },
    )

    assert response.status_code == 200

    return response.json()


def test_chat_returns_structured_response(client):
    response = client.post(
        "/chat",
        json={
            "thread_id": "structured-chat",
            "message": "hello",
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert "reply" in data
    assert "pending_action" in data
    assert "structured_response" in data

    structured = AgentResponse.model_validate(
        data["structured_response"]
    )

    assert structured.status.value == "answered"
    assert structured.requires_approval is False


def test_pending_action_returns_structured_response(client):
    data = request_message(
        client,
        "pending-structured",
    )

    structured = AgentResponse.model_validate(
        data["structured_response"]
    )

    assert data["pending_action"]["name"] == "send_message"

    assert structured.status.value == "approval_required"
    assert structured.requires_approval is True
    assert structured.pending_tool == "send_message"
    assert structured.tools_used == []


@pytest.mark.parametrize("decision", [True, False])
def test_decision_without_pending_action_is_rejected(
    client,
    decision,
):
    response = client.post(
        "/approve",
        json={
            "thread_id": "no-pending",
            "approve": decision,
        },
    )

    assert response.status_code == 409

    assert (
        response.json()["detail"]
        == "No action is awaiting approval."
    )


def test_new_chat_blocked_while_approval_pending(client):
    thread_id = "pending-conflict"

    original = request_message(client, thread_id)

    response = client.post(
        "/chat",
        json={
            "thread_id": thread_id,
            "message": "hello",
        },
    )

    assert response.status_code == 409

    state = api_module.graph.get_state(
        api_module.make_config(thread_id)
    ).values

    assert (
        state["pending_action"]
        == original["pending_action"]
    )


def test_approval_returns_completed_response(client):
    thread_id = "approve-completed"

    request_message(client, thread_id)

    response = client.post(
        "/approve",
        json={
            "thread_id": thread_id,
            "approve": True,
        },
    )

    assert response.status_code == 200

    data = response.json()

    structured = AgentResponse.model_validate(
        data["structured_response"]
    )

    assert data["pending_action"] is None
    assert structured.status.value == "completed"
    assert structured.requires_approval is False
    assert structured.tools_used == ["send_message"]


def test_rejection_returns_cancelled_response(client):
    thread_id = "cancel-response"

    request_message(client, thread_id)

    response = client.post(
        "/approve",
        json={
            "thread_id": thread_id,
            "approve": False,
        },
    )

    assert response.status_code == 200

    data = response.json()

    structured = AgentResponse.model_validate(
        data["structured_response"]
    )

    assert data["pending_action"] is None
    assert structured.status.value == "cancelled"
    assert structured.requires_approval is False
    assert structured.pending_tool is None
    assert structured.tools_used == []
    assert structured.intent.value == "messaging"


def test_cancelled_tool_was_not_executed(client):
    thread_id = "cancel-no-execution"

    original = request_message(client, thread_id)

    response = client.post(
        "/approve",
        json={
            "thread_id": thread_id,
            "approve": False,
        },
    )

    assert response.status_code == 200

    state = api_module.graph.get_state(
        api_module.make_config(thread_id)
    ).values

    results = [
        message
        for message in state["messages"]
        if isinstance(message, ToolMessage)
    ]

    assert len(results) == 1

    assert results[0].artifact == {"executed": False}
    assert results[0].status == "error"

    assert (
        results[0].tool_call_id
        == original["pending_action"]["id"]
    )

    assert state["approved"] is False
    assert state["pending_action"] is None


def test_chat_can_continue_after_cancellation(client):
    thread_id = "continue-after-cancel"

    request_message(client, thread_id)

    cancelled = client.post(
        "/approve",
        json={
            "thread_id": thread_id,
            "approve": False,
        },
    )

    assert cancelled.status_code == 200

    response = client.post(
        "/chat",
        json={
            "thread_id": thread_id,
            "message": "hello",
        },
    )

    assert response.status_code == 200

    structured = AgentResponse.model_validate(
        response.json()["structured_response"]
    )

    assert structured.status.value == "answered"
    assert structured.tools_used == []
    assert structured.requires_approval is False


def test_duplicate_approval_is_rejected(client):
    thread_id = "duplicate-approval"

    request_message(client, thread_id)

    first = client.post(
        "/approve",
        json={
            "thread_id": thread_id,
            "approve": True,
        },
    )

    assert first.status_code == 200

    second = client.post(
        "/approve",
        json={
            "thread_id": thread_id,
            "approve": True,
        },
    )

    assert second.status_code == 409

    state = api_module.graph.get_state(
        api_module.make_config(thread_id)
    ).values

    results = [
        message
        for message in state["messages"]
        if isinstance(message, ToolMessage)
    ]

    assert len(results) == 1


def test_pending_actions_are_isolated_by_thread(client):
    request_message(client, "thread-a")

    response = client.post(
        "/chat",
        json={
            "thread_id": "thread-b",
            "message": "hello",
        },
    )

    assert response.status_code == 200

    assert (
        response.json()["structured_response"]["status"]
        == "answered"
    )

    approval = client.post(
        "/approve",
        json={
            "thread_id": "thread-b",
            "approve": True,
        },
    )

    assert approval.status_code == 409

    state = api_module.graph.get_state(
        api_module.make_config("thread-a")
    ).values

    assert state["pending_action"] is not None
