
"""Day 13 reliability, timeout and failure-handling tests."""

from unittest.mock import patch

from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.tools import tool
from langgraph.errors import GraphRecursionError
from langgraph.graph import (
    START,
    END,
    MessagesState,
    StateGraph,
)
from langgraph.prebuilt import ToolNode

from app.api import app
from app.graph import handle_tool_error
from app.llm import (
    OfflineLLM,
    get_llm,
    LLM_TIMEOUT_SECONDS,
    LLM_MAX_RETRIES,
)


client = TestClient(
    app,
    raise_server_exceptions=False,
)


def test_llm_timeout_configuration():
    assert LLM_TIMEOUT_SECONDS == 30.0


def test_llm_retry_configuration():
    assert LLM_MAX_RETRIES == 2


def test_live_model_receives_reliability_settings(
    monkeypatch,
):
    monkeypatch.setenv(
        "LLM_MODEL",
        "openai:gpt-4o-mini",
    )

    with patch(
        "langchain.chat_models.init_chat_model"
    ) as factory:
        result = get_llm()

    factory.assert_called_once_with(
        "openai:gpt-4o-mini",
        temperature=0,
        timeout=30.0,
        max_retries=2,
    )

    assert result is factory.return_value


def test_offline_mode_does_not_initialize_live_model(
    monkeypatch,
):
    monkeypatch.delenv(
        "LLM_MODEL",
        raising=False,
    )

    with patch(
        "langchain.chat_models.init_chat_model"
    ) as factory:
        result = get_llm()

    assert isinstance(result, OfflineLLM)
    factory.assert_not_called()


def test_empty_offline_message_history():
    model = OfflineLLM()

    reply = model.invoke([])

    assert isinstance(reply, AIMessage)
    assert reply.content == "Please provide a message."
    assert not reply.tool_calls


def test_tool_error_handler_hides_internal_details(
    caplog,
):
    secret = "synthetic-private-database-error"

    response = handle_tool_error(
        RuntimeError(secret)
    )

    assert secret not in response
    assert secret not in caplog.text
    assert "could not complete" in response
    assert "Check the operation status" in response


def test_tool_failure_is_not_retried():
    attempts = []

    @tool
    def failing_tool(query: str) -> str:
        """Simulate a failing tool."""

        attempts.append(query)

        raise RuntimeError(
            "synthetic-private-tool-error"
        )

    node = ToolNode(
        [failing_tool],
        handle_tool_errors=handle_tool_error,
    )

    builder = StateGraph(MessagesState)
    builder.add_node("tools", node)
    builder.add_edge(START, "tools")
    builder.add_edge("tools", END)

    compiled_graph = builder.compile()

    result = compiled_graph.invoke(
        {
            "messages": [
                AIMessage(
                    content="",
                    tool_calls=[
                        {
                            "name": "failing_tool",
                            "args": {"query": "test"},
                            "id": "call_failure_test",
                        }
                    ],
                )
            ]
        }
    )

    message = result["messages"][-1]

    assert isinstance(message, ToolMessage)
    assert message.status == "error"
    assert message.tool_call_id == "call_failure_test"
    assert "could not complete" in message.content
    assert "synthetic-private-tool-error" not in (
        message.content
    )

    assert attempts == ["test"]


def test_graph_recursion_error_returns_503():
    with patch(
        "app.api._chat_locked",
        side_effect=GraphRecursionError(
            "synthetic-internal-graph-details"
        ),
    ):
        response = client.post(
            "/chat",
            json={
                "thread_id": "day13-recursion",
                "message": "Hello",
            },
        )

    assert response.status_code == 503
    assert "execution limit" in response.json()["detail"]
    assert "synthetic-internal-graph-details" not in (
        response.text
    )


def test_unknown_field_name_is_not_exposed():
    secret = "synthetic-private-field-name"

    response = client.post(
        "/chat",
        json={
            "thread_id": "day13-private-field",
            "message": "Hello",
            secret: "test",
        },
    )

    assert response.status_code == 422
    assert secret not in response.text
    assert "unknown_field" in response.text
