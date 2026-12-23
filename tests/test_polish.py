
"""Final Day 13 edge-case and code-polish tests."""

import pytest

from fastapi.testclient import TestClient

from app.api import app, ChatIn, ApproveIn
from app.guardrails import (
    MAX_MESSAGE_LENGTH,
    MAX_THREAD_ID_LENGTH,
    is_financial_calculation_request,
)


client = TestClient(
    app,
    raise_server_exceptions=False,
)


@pytest.mark.parametrize(
    "message",
    [
        "\x00",
        "Hello\x00World",
    ],
)
def test_chat_rejects_null_characters(message):
    response = client.post(
        "/chat",
        json={
            "thread_id": "day13-polish",
            "message": message,
        },
    )

    assert response.status_code == 422


@pytest.mark.parametrize(
    "thread_id",
    [
        "   ",
        "thread with spaces",
        "../invalid/thread",
        "thread\ninvalid",
        "thread\x00invalid",
    ],
)
def test_chat_rejects_invalid_thread_ids(thread_id):
    response = client.post(
        "/chat",
        json={
            "thread_id": thread_id,
            "message": "Hello",
        },
    )

    assert response.status_code == 422


@pytest.mark.parametrize(
    "tool_call_id",
    [
        " ",
        "   ",
        "\t",
        "call_\x00invalid",
        "call_\ninvalid",
        "call_\x7finvalid",
    ],
)
def test_approval_rejects_invalid_tool_call_ids(
    tool_call_id,
):
    response = client.post(
        "/approve",
        json={
            "thread_id": "day13-polish",
            "approve": True,
            "tool_call_id": tool_call_id,
        },
    )

    assert response.status_code == 422


def test_optional_tool_call_id_remains_supported():
    request = ApproveIn(
        thread_id="day13-polish",
        approve=True,
    )

    assert request.tool_call_id is None


def test_valid_tool_call_id_is_preserved():
    request = ApproveIn(
        thread_id="day13-polish",
        approve=True,
        tool_call_id="call_valid123",
    )

    assert request.tool_call_id == "call_valid123"


def test_maximum_message_length_is_accepted():
    request = ChatIn(
        thread_id="day13-polish",
        message="a" * MAX_MESSAGE_LENGTH,
    )

    assert len(request.message) == MAX_MESSAGE_LENGTH


def test_maximum_thread_id_length_is_accepted():
    request = ChatIn(
        thread_id="a" * MAX_THREAD_ID_LENGTH,
        message="Hello",
    )

    assert len(request.thread_id) == MAX_THREAD_ID_LENGTH


def test_approval_thread_id_boundary():
    request = ApproveIn(
        thread_id="a" * MAX_THREAD_ID_LENGTH,
        approve=False,
    )

    assert len(request.thread_id) == MAX_THREAD_ID_LENGTH


@pytest.mark.parametrize(
    "message",
    [
        "Calculate \u20b9500 + 200",
        "Compute \u20b91000 minus 200",
        "Calculate rent discount",
    ],
)
def test_financial_calculation_detection(message):
    assert is_financial_calculation_request(message)


@pytest.mark.parametrize(
    "message",
    [
        "What is the payment status?",
        "Find tenant TEN001",
        "What is the move-in policy?",
    ],
)
def test_normal_requests_are_not_calculations(message):
    assert not is_financial_calculation_request(message)
