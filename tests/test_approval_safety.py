
"""Tests for human approval safeguards."""

import pytest

from langchain_core.messages import (
    AIMessage,
    HumanMessage,
    ToolMessage,
)

from app.graph import build_graph
from app.llm import OfflineLLM


class MockToolLLM:
    """Deterministic LLM for testing tool-call batches."""

    def __init__(self, calls):
        self.calls = calls

    def bind_tools(self, tools):
        return self

    def invoke(self, messages):
        if isinstance(messages[-1], ToolMessage):
            return AIMessage(
                content="Simulated operations processed."
            )

        return AIMessage(
            content="",
            tool_calls=self.calls,
        )


def message_call(call_id, recipient):
    return {
        "name": "send_message",
        "args": {
            "to": recipient,
            "text": "Synthetic test message",
        },
        "id": call_id,
    }


def executed_tools(state):
    """Exclude blocked calls from actual execution results."""

    results = []

    for message in state["messages"]:
        if not isinstance(message, ToolMessage):
            continue

        artifact = getattr(message, "artifact", None)

        if (
            isinstance(artifact, dict)
            and artifact.get("executed") is False
        ):
            continue

        results.append(message)

    return results


@pytest.mark.parametrize(
    "calls",
    [
        [
            message_call("call_a", "TestUserA"),
            message_call("call_b", "TestUserB"),
        ],
        [
            message_call("call_a", "TestUserA"),
            {
                "name": "lookup_record",
                "args": {"query": "Hyderabad"},
                "id": "call_lookup",
            },
        ],
    ],
    ids=[
        "multiple_risky_calls",
        "mixed_risky_and_read_only_calls",
    ],
)
def test_unsafe_batch_is_rejected(calls):
    graph = build_graph(MockToolLLM(calls))

    config = {
        "configurable": {
            "thread_id": "unsafe-batch"
        }
    }

    state = graph.invoke(
        {
            "messages": [
                HumanMessage(content="Synthetic batch test")
            ]
        },
        config,
    )

    response = state["structured_response"]

    assert not state.get("pending_action")
    assert state.get("approved") is False
    assert executed_tools(state) == []
    assert response["status"] == "error"
    assert response["tools_used"] == []
    assert response["requires_approval"] is False

    blocked = [
        message
        for message in state["messages"]
        if isinstance(message, ToolMessage)
    ]

    assert len(blocked) == len(calls)

    assert all(
        message.artifact == {"executed": False}
        for message in blocked
    )

    assert {
        message.tool_call_id for message in blocked
    } == {
        call["id"] for call in calls
    }


def test_single_risky_call_waits_for_approval():
    graph = build_graph(OfflineLLM())

    config = {
        "configurable": {
            "thread_id": "single-pending"
        }
    }

    state = graph.invoke(
        {
            "messages": [
                HumanMessage(
                    content="send TestUser: synthetic message"
                )
            ]
        },
        config,
    )

    assert state["pending_action"]["name"] == "send_message"
    assert executed_tools(state) == []

    response = state["structured_response"]

    assert response["status"] == "approval_required"
    assert response["requires_approval"] is True
    assert response["tools_used"] == []


def test_valid_approval_executes_exactly_one_tool():
    graph = build_graph(OfflineLLM())

    config = {
        "configurable": {
            "thread_id": "valid-approval"
        }
    }

    state = graph.invoke(
        {
            "messages": [
                HumanMessage(
                    content="send TestUser: synthetic message"
                )
            ]
        },
        config,
    )

    pending_id = state["pending_action"]["id"]

    graph.update_state(
        config,
        {"approved": True},
        as_node="agent",
    )

    state = graph.invoke(None, config)

    executed = executed_tools(state)

    assert len(executed) == 1
    assert executed[0].name == "send_message"
    assert executed[0].tool_call_id == pending_id

    assert not state.get("pending_action")
    assert state.get("approved") is False

    response = state["structured_response"]

    assert response["status"] == "completed"
    assert response["tools_used"] == ["send_message"]
    assert response["requires_approval"] is False


def test_unsolicited_approval_cannot_bypass_gate():
    graph = build_graph(OfflineLLM())

    config = {
        "configurable": {
            "thread_id": "unsolicited-approval"
        }
    }

    state = graph.invoke(
        {
            "messages": [
                HumanMessage(
                    content="send TestUser: synthetic message"
                )
            ],
            "approved": True,
        },
        config,
    )

    assert state.get("pending_action")
    assert state.get("approved") is False
    assert executed_tools(state) == []

    response = state["structured_response"]

    assert response["status"] == "approval_required"
    assert response["requires_approval"] is True
    assert response["tools_used"] == []
