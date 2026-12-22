"""Day 11 end-to-end guardrail and approval tests."""

from concurrent.futures import ThreadPoolExecutor

import pytest

from fastapi.testclient import TestClient

from langchain_core.messages import (
    AIMessage,
    HumanMessage,
    ToolMessage,
)

import app.api as api_module

from app.graph import build_graph
from app.llm import OfflineLLM


class ProposedCallLLM:
    """Deterministic model proposing a supplied tool call."""

    def __init__(self, call):
        self.call = call

    def bind_tools(self, tools):
        return self

    def invoke(self, messages):
        if isinstance(messages[-1], ToolMessage):
            return AIMessage(content="Tool completed.")

        return AIMessage(
            content="",
            tool_calls=[self.call],
        )


def make_config(thread_id):
    return {
        "configurable": {
            "thread_id": thread_id,
        }
    }


def chat(graph, thread_id, text):
    return graph.invoke(
        {
            "messages": [
                HumanMessage(content=text)
            ],
            "approved": False,
        },
        make_config(thread_id),
    )


def executed_tools(state):
    return [
        message
        for message in state["messages"]
        if isinstance(message, ToolMessage)
        and not (
            isinstance(message.artifact, dict)
            and message.artifact.get("executed") is False
        )
    ]


@pytest.fixture
def client(monkeypatch):
    graph = build_graph(OfflineLLM())

    monkeypatch.setattr(
        api_module,
        "graph",
        graph,
    )

    with TestClient(api_module.app) as test_client:
        yield test_client


@pytest.mark.parametrize(
    "message",
    ["", "   ", "x" * 4001],
)
def test_api_invalid_messages(client, message):
    response = client.post(
        "/chat",
        json={
            "thread_id": "invalid-input",
            "message": message,
        },
    )

    assert response.status_code == 422


def test_api_invalid_thread_id(client):
    response = client.post(
        "/chat",
        json={
            "thread_id": " ",
            "message": "hello",
        },
    )

    assert response.status_code == 422


@pytest.mark.parametrize(
    "decision",
    ["true", 1, "yes"],
)
def test_api_requires_boolean_approval(client, decision):
    response = client.post(
        "/approve",
        json={
            "thread_id": "strict-approval",
            "approve": decision,
        },
    )

    assert response.status_code == 422


def test_api_rejects_injected_approval_field(client):
    response = client.post(
        "/chat",
        json={
            "thread_id": "extra-field",
            "message": "send TestUser: Hello",
            "approved": True,
        },
    )

    assert response.status_code == 422


def test_graph_rejects_blank_input():
    graph = build_graph(OfflineLLM())

    result = chat(graph, "blank", "   ")

    assert "cannot be empty" in (
        result["structured_response"]["message"]
    )

    assert executed_tools(result) == []


@pytest.mark.parametrize(
    "name,args",
    [
        ("unknown_tool", {}),
        (
            "send_message",
            {"to": "", "text": "Hello"},
        ),
        (
            "send_message",
            {"to": "TestUser"},
        ),
        (
            "collect_token_advance",
            {
                "tenant_id": "TEN002",
                "amount": -500,
            },
        ),
        (
            "collect_token_advance",
            {
                "tenant_id": "TEN002",
                "amount": 2000.5,
            },
        ),
    ],
)
def test_invalid_tool_call_never_executes(name, args):
    model = ProposedCallLLM({
        "name": name,
        "args": args,
        "id": "call_invalid",
    })

    graph = build_graph(model)

    result = chat(
        graph,
        "invalid-call",
        "Synthetic validation request",
    )

    assert not result.get("pending_action")
    assert executed_tools(result) == []

    response = result["structured_response"]

    assert response["status"] == "error"
    assert response["tools_used"] == []
    assert response["requires_approval"] is False


def test_financial_calculation_blocked():
    graph = build_graph(OfflineLLM())

    result = chat(
        graph,
        "no-maths",
        "Calculate rent 2000 + 500",
    )

    assert "Financial calculations" in (
        result["structured_response"]["message"]
    )

    assert executed_tools(result) == []
    assert not result.get("pending_action")


def test_model_generated_payment_amount_blocked():
    graph = build_graph(
        ProposedCallLLM({
            "name": "collect_token_advance",
            "args": {
                "tenant_id": "TEN002",
                "amount": 5000,
            },
            "id": "call_mismatch",
        })
    )

    result = chat(
        graph,
        "amount-mismatch",
        "collect token advance TEN002 2000",
    )

    assert not result.get("pending_action")
    assert executed_tools(result) == []

    assert "explicitly supplied" in (
        result["structured_response"]["message"]
    )


def test_payment_requires_human_approval():
    graph = build_graph(OfflineLLM())

    result = chat(
        graph,
        "payment-pending",
        "collect token advance TEN002 2000",
    )

    assert result["pending_action"]["name"] == (
        "collect_token_advance"
    )

    assert result["pending_action"]["args"]["amount"] == 2000
    assert executed_tools(result) == []


def test_payment_approval_executes_once():
    graph = build_graph(OfflineLLM())

    thread = "payment-approved"

    chat(
        graph,
        thread,
        "collect token advance TEN002 2000",
    )

    config = make_config(thread)

    graph.update_state(
        config,
        {"approved": True},
        as_node="agent",
    )

    result = graph.invoke(None, config)

    executed = executed_tools(result)

    assert len(executed) == 1
    assert executed[0].name == "collect_token_advance"
    assert not result.get("pending_action")
    assert result["approved"] is False


def test_payment_rejection_prevents_execution(client):
    thread = "payment-rejected"

    pending = client.post(
        "/chat",
        json={
            "thread_id": thread,
            "message": (
                "collect token advance TEN002 2000"
            ),
        },
    )

    assert pending.status_code == 200

    rejected = client.post(
        "/approve",
        json={
            "thread_id": thread,
            "approve": False,
        },
    )

    assert rejected.status_code == 200

    assert rejected.json()["structured_response"][
        "status"
    ] == "cancelled"

    state = api_module.graph.get_state(
        make_config(thread)
    ).values

    assert executed_tools(state) == []


def test_concurrent_approval_executes_once(client):
    thread = "concurrent-approval"

    pending = client.post(
        "/chat",
        json={
            "thread_id": thread,
            "message": "send TestUser: Hello",
        },
    )

    assert pending.status_code == 200

    def approve():
        return client.post(
            "/approve",
            json={
                "thread_id": thread,
                "approve": True,
            },
        ).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        statuses = list(
            pool.map(
                lambda _: approve(),
                range(2),
            )
        )

    assert sorted(statuses) == [200, 409]

    state = api_module.graph.get_state(
        make_config(thread)
    ).values

    assert len(executed_tools(state)) == 1


def test_rag_still_works_with_guardrails():
    graph = build_graph(OfflineLLM())

    result = chat(
        graph,
        "rag-guardrails",
        "What documents are required for KYC?",
    )

    response = result["structured_response"]

    assert "kyc_policy.md" in response["message"]

    assert response["tools_used"] == [
        "search_documents"
    ]


def test_memory_still_works_with_guardrails():
    graph = build_graph(OfflineLLM())

    chat(
        graph,
        "memory-guardrails",
        "My tenant ID is TEN001",
    )

    result = chat(
        graph,
        "memory-guardrails",
        "What is my tenant ID?",
    )

    assert "TEN001" in (
        result["structured_response"]["message"]
    )