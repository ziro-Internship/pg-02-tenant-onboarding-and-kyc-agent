
"""Day 13 tests for API validation and error handling."""

from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.api import app


client = TestClient(
    app,
    raise_server_exceptions=False,
)


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"thread_id": "edge-test"},
        {"message": "Hello"},
        {"thread_id": "", "message": "Hello"},
        {"thread_id": "edge-test", "message": ""},
        {"thread_id": "edge-test", "message": "   "},
        {"thread_id": "edge-test", "message": None},
        {"thread_id": "edge-test", "message": 123},
        {"thread_id": 123, "message": "Hello"},
        {
            "thread_id": "edge-test",
            "message": "a" * 4001,
        },
        {
            "thread_id": "a" * 101,
            "message": "Hello",
        },
        {
            "thread_id": "edge-test",
            "message": "Hello",
            "unexpected_field": True,
        },
    ],
)
def test_invalid_chat_payload(payload):
    response = client.post("/chat", json=payload)

    assert response.status_code == 422
    assert "detail" in response.json()


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"thread_id": "edge-test"},
        {"approve": True},
        {"thread_id": "", "approve": True},
        {"thread_id": "edge-test", "approve": "true"},
        {"thread_id": "edge-test", "approve": 1},
        {"thread_id": "edge-test", "approve": None},
        {
            "thread_id": "edge-test",
            "approve": True,
            "tool_call_id": "",
        },
        {
            "thread_id": "edge-test",
            "approve": True,
            "tool_call_id": "a" * 201,
        },
        {
            "thread_id": "edge-test",
            "approve": True,
            "unexpected_field": True,
        },
    ],
)
def test_invalid_approval_payload(payload):
    response = client.post("/approve", json=payload)

    assert response.status_code == 422
    assert "detail" in response.json()


def test_malformed_json():
    response = client.post(
        "/chat",
        content='{"thread_id":',
        headers={"Content-Type": "application/json"},
    )

    assert response.status_code == 422


def test_validation_error_does_not_expose_input():
    secret = "synthetic-sensitive-kyc-value"

    response = client.post(
        "/chat",
        json={
            "thread_id": "edge-test",
            "message": {"private_data": secret},
        },
    )

    assert response.status_code == 422
    assert secret not in response.text

    for error in response.json()["detail"]:
        assert "input" not in error
        assert "ctx" not in error


def test_unexpected_chat_failure():
    secret = "synthetic-internal-error-detail"

    with patch(
        "app.api._chat_locked",
        side_effect=RuntimeError(secret),
    ):
        response = client.post(
            "/chat",
            json={
                "thread_id": "edge-test",
                "message": "Hello",
            },
        )

    assert response.status_code == 500
    assert secret not in response.text
    assert "unexpected error" in response.json()["detail"]


def test_unexpected_approval_failure():
    with patch(
        "app.api._approve_locked",
        side_effect=RuntimeError("Internal failure"),
    ):
        response = client.post(
            "/approve",
            json={
                "thread_id": "edge-test",
                "approve": True,
            },
        )

    assert response.status_code == 500
    assert "Internal failure" not in response.text


def test_approval_without_pending_action():
    response = client.post(
        "/approve",
        json={
            "thread_id": "day13-no-pending-action",
            "approve": True,
        },
    )

    assert response.status_code == 409
    assert response.json()["detail"] == (
        "No action is awaiting approval."
    )
