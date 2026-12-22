
"""Day 9: End-to-end LangGraph integration tests."""

from langchain_core.messages import (
    AIMessage,
    HumanMessage,
    ToolMessage,
)
from langchain_core.tools import tool

import app.graph as graph_module


class ScriptedLLM:
    """Deterministic LLM for graph integration testing."""

    def __init__(self, responses):
        self.responses = iter(responses)
        self.invocations = []

    def bind_tools(self, tools, **kwargs):
        return self

    def invoke(self, messages, **kwargs):
        self.invocations.append(list(messages))
        return next(self.responses)


def make_config(thread_id):
    return {
        "configurable": {
            "thread_id": thread_id
        }
    }


def test_direct_response_end_to_end():
    model = ScriptedLLM([
        AIMessage(content="Welcome to PG onboarding.")
    ])

    graph = graph_module.build_graph(llm=model)

    result = graph.invoke(
        {
            "messages": [
                HumanMessage(content="Hello")
            ]
        },
        make_config("direct-response"),
    )

    response = result["structured_response"]

    assert response["status"] == "answered"
    assert response["requires_approval"] is False
    assert response["tools_used"] == []
    assert response["message"] == (
        "Welcome to PG onboarding."
    )


def test_tool_execution_end_to_end(monkeypatch):
    executions = []

    @tool
    def lookup_tenant(tenant_id: str) -> dict:
        """Look up a synthetic tenant record."""
        executions.append(tenant_id)

        return {
            "tenant_id": tenant_id,
            "name": "Test Tenant",
        }

    monkeypatch.setattr(
        graph_module, "TOOLS", [lookup_tenant]
    )

    monkeypatch.setattr(
        graph_module, "NEEDS_APPROVAL", set()
    )

    model = ScriptedLLM([
        AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "lookup_tenant",
                    "args": {"tenant_id": "TEN001"},
                    "id": "lookup-1",
                    "type": "tool_call",
                }
            ],
        ),
        AIMessage(
            content="Tenant record found."
        ),
    ])

    graph = graph_module.build_graph(llm=model)

    result = graph.invoke(
        {
            "messages": [
                HumanMessage(
                    content="Find tenant TEN001"
                )
            ]
        },
        make_config("tool-execution"),
    )

    response = result["structured_response"]

    assert executions == ["TEN001"]
    assert len(model.invocations) == 2

    assert any(
        isinstance(message, ToolMessage)
        for message in result["messages"]
    )

    assert response["status"] == "completed"
    assert response["intent"] == "record_lookup"
    assert response["tenant_id"] == "TEN001"
    assert response["tools_used"] == ["lookup_tenant"]
    assert response["requires_approval"] is False


def test_approval_required_end_to_end(monkeypatch):
    executions = []

    @tool
    def send_message(to: str, text: str) -> dict:
        """Simulate sending a tenant message."""
        executions.append((to, text))
        return {"success": True}

    monkeypatch.setattr(
        graph_module, "TOOLS", [send_message]
    )

    monkeypatch.setattr(
        graph_module,
        "NEEDS_APPROVAL",
        {"send_message"},
    )

    model = ScriptedLLM([
        AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "send_message",
                    "args": {
                        "to": "TestUser",
                        "text": "Synthetic message",
                    },
                    "id": "message-1",
                    "type": "tool_call",
                }
            ],
        )
    ])

    graph = graph_module.build_graph(llm=model)

    result = graph.invoke(
        {
            "messages": [
                HumanMessage(
                    content="send TestUser: Synthetic message"
                )
            ]
        },
        make_config("approval-required"),
    )

    response = result["structured_response"]

    assert executions == []
    assert result["pending_action"]["name"] == (
        "send_message"
    )

    assert result["approved"] is False
    assert response["status"] == "approval_required"
    assert response["requires_approval"] is True
    assert response["pending_tool"] == "send_message"
    assert response["tools_used"] == []


def test_conversation_state_persistence():
    model = ScriptedLLM([
        AIMessage(content="Tenant ID noted."),
        AIMessage(content="Continuing onboarding."),
    ])

    graph = graph_module.build_graph(llm=model)

    config = make_config("persistent-conversation")

    graph.invoke(
        {
            "messages": [
                HumanMessage(
                    content="My tenant ID is TEN001"
                )
            ]
        },
        config,
    )

    result = graph.invoke(
        {
            "messages": [
                HumanMessage(
                    content="Continue onboarding"
                )
            ]
        },
        config,
    )

    assert len(result["messages"]) == 4

    assert result["messages"][0].content == (
        "My tenant ID is TEN001"
    )

    assert result["messages"][-1].content == (
        "Continuing onboarding."
    )

    assert result["structured_response"]["status"] == (
        "answered"
    )


def test_thread_state_isolation():
    model = ScriptedLLM([
        AIMessage(content="First conversation."),
        AIMessage(content="Second conversation."),
    ])

    graph = graph_module.build_graph(llm=model)

    graph.invoke(
        {
            "messages": [
                HumanMessage(content="Thread A")
            ]
        },
        make_config("thread-a"),
    )

    result = graph.invoke(
        {
            "messages": [
                HumanMessage(content="Thread B")
            ]
        },
        make_config("thread-b"),
    )

    assert len(result["messages"]) == 2
    assert result["messages"][0].content == "Thread B"

    assert result["messages"][-1].content == (
        "Second conversation."
    )


def test_graph_node_registration():
    model = ScriptedLLM([])

    graph = graph_module.build_graph(llm=model)

    nodes = graph.get_graph().nodes

    assert {
        "__start__",
        "agent",
        "approval",
        "tools",
        "finalize",
        "__end__",
    }.issubset(nodes)
