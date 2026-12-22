"""Day 10: Conversation memory and RAG integration tests."""

from langchain_core.messages import (
    HumanMessage,
    ToolMessage,
)

from app.graph import build_graph
from app.llm import OfflineLLM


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


def test_remember_tenant_id():
    graph = build_graph(OfflineLLM())

    chat(
        graph,
        "memory-1",
        "My tenant ID is TEN001",
    )

    result = chat(
        graph,
        "memory-1",
        "What is my tenant ID?",
    )

    response = result["structured_response"]

    assert "TEN001" in response["message"]
    assert response["status"] == "answered"
    assert response["tools_used"] == []


def test_memory_thread_isolation():
    graph = build_graph(OfflineLLM())

    chat(
        graph,
        "thread-a",
        "My tenant ID is TEN001",
    )

    result = chat(
        graph,
        "thread-b",
        "What is my tenant ID?",
    )

    message = result["structured_response"]["message"]

    assert "TEN001" not in message
    assert "No tenant ID" in message


def test_latest_tenant_id_is_remembered():
    graph = build_graph(OfflineLLM())

    chat(
        graph,
        "memory-update",
        "My tenant ID is TEN001",
    )

    chat(
        graph,
        "memory-update",
        "My tenant ID is TEN002",
    )

    result = chat(
        graph,
        "memory-update",
        "What is my tenant ID?",
    )

    message = result["structured_response"]["message"]

    assert "TEN002" in message
    assert "TEN001" not in message


def test_rag_end_to_end():
    graph = build_graph(OfflineLLM())

    result = chat(
        graph,
        "rag-1",
        "What documents are required for KYC?",
    )

    response = result["structured_response"]

    assert response["status"] == "completed"
    assert response["tools_used"] == ["search_documents"]
    assert response["requires_approval"] is False
    assert "Aadhaar" in response["message"]
    assert "kyc_policy.md" in response["message"]

    assert any(
        isinstance(message, ToolMessage)
        and message.name == "search_documents"
        for message in result["messages"]
    )


def test_rag_no_matching_documents():
    graph = build_graph(OfflineLLM())

    result = chat(
        graph,
        "rag-empty",
        "search documents quantum astronomy galaxies",
    )

    response = result["structured_response"]

    assert "No relevant policy documents" in (
        response["message"]
    )

    assert response["tools_used"] == ["search_documents"]


def test_memory_and_rag_same_conversation():
    graph = build_graph(OfflineLLM())

    chat(
        graph,
        "combined",
        "My tenant ID is TEN002",
    )

    policy = chat(
        graph,
        "combined",
        "What documents are required for KYC?",
    )

    assert "kyc_policy.md" in (
        policy["structured_response"]["message"]
    )

    result = chat(
        graph,
        "combined",
        "What is my tenant ID?",
    )

    assert "TEN002" in (
        result["structured_response"]["message"]
    )

    assert result["structured_response"]["tools_used"] == []


def test_existing_lookup_still_works():
    graph = build_graph(OfflineLLM())

    result = chat(
        graph,
        "lookup-regression",
        "find Hyderabad",
    )

    assert result["structured_response"]["tools_used"] == [
        "lookup_record"
    ]


def test_rag_does_not_bypass_approval():
    graph = build_graph(OfflineLLM())

    chat(
        graph,
        "approval-regression",
        "What is the KYC policy?",
    )

    result = chat(
        graph,
        "approval-regression",
        "send TestUser: synthetic message",
    )

    response = result["structured_response"]

    assert response["requires_approval"] is True
    assert response["status"] == "approval_required"
    assert response["pending_tool"] == "send_message"
    assert response["tools_used"] == []