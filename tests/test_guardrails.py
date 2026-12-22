"""Day 11 deterministic guardrail unit tests."""

import pytest

from app.guardrails import (
    validate_user_input,
    validate_thread_id,
    validate_identifier,
    validate_payment_amount,
    validate_outbound_message,
    explicit_payment_matches,
    is_financial_calculation_request,
    validate_tool_call,
)

from app.tools import TOOLS


REGISTRY = {
    tool.name: tool for tool in TOOLS
}


@pytest.mark.parametrize(
    "value",
    ["", "   ", "x" * 4001, "\x00", None],
)
def test_invalid_user_input(value):
    assert validate_user_input(value)


def test_valid_user_input():
    assert validate_user_input("hello") is None


@pytest.mark.parametrize(
    "value",
    ["", " ", "a/b", "x" * 101],
)
def test_invalid_thread_id(value):
    assert validate_thread_id(value)


def test_valid_thread_id():
    assert validate_thread_id("thread-11") is None


@pytest.mark.parametrize(
    "value",
    ["TEN", "123", "PAY001", "TEN-001"],
)
def test_invalid_tenant_identifier(value):
    assert validate_identifier(
        "tenant_id",
        value,
    )


def test_valid_tenant_identifier():
    assert validate_identifier(
        "tenant_id",
        "TEN001",
    ) is None


@pytest.mark.parametrize(
    "amount",
    [
        0,
        -500,
        2000.5,
        "2000",
        True,
        float("nan"),
        float("inf"),
        1_000_001,
    ],
)
def test_invalid_payment_amount(amount):
    assert validate_payment_amount(amount)


def test_valid_payment_amount():
    assert validate_payment_amount(2000) is None


@pytest.mark.parametrize(
    "recipient,text",
    [
        ("", "Hello"),
        ("TestUser", ""),
        ("TestUser", "   "),
        ("x" * 101, "Hello"),
        ("TestUser", "x" * 2001),
        ("Test\nUser", "Hello"),
    ],
)
def test_invalid_outbound_message(recipient, text):
    assert validate_outbound_message(
        recipient,
        text,
    )


def test_valid_outbound_message():
    assert validate_outbound_message(
        "TestUser",
        "Synthetic message",
    ) is None


def test_explicit_payment_matches():
    assert explicit_payment_matches(
        "collect token advance TEN002 2000",
        {
            "tenant_id": "TEN002",
            "amount": 2000,
        },
    )


def test_payment_amount_mismatch():
    assert not explicit_payment_matches(
        "collect token advance TEN002 2000",
        {
            "tenant_id": "TEN002",
            "amount": 5000,
        },
    )


def test_payment_tenant_mismatch():
    assert not explicit_payment_matches(
        "collect token advance TEN002 2000",
        {
            "tenant_id": "TEN001",
            "amount": 2000,
        },
    )


def test_inferred_payment_amount_rejected():
    assert not explicit_payment_matches(
        "Collect half of the rent as token advance",
        {
            "tenant_id": "TEN002",
            "amount": 2000,
        },
    )


@pytest.mark.parametrize(
    "text",
    [
        "Calculate 10 percent of the rent",
        "What is the payment total?",
        "Calculate rent 2000 + 500",
        "Collect half of the advance",
    ],
)
def test_financial_calculation_detection(text):
    assert is_financial_calculation_request(text)


def test_policy_question_not_calculation():
    assert not is_financial_calculation_request(
        "What is the payment policy?"
    )


def test_unknown_tool_rejected():
    assert validate_tool_call(
        {
            "name": "unknown_tool",
            "args": {},
        },
        REGISTRY,
    )


def test_missing_tool_arguments():
    assert validate_tool_call(
        {
            "name": "send_message",
            "args": {"to": "TestUser"},
        },
        REGISTRY,
    )


def test_unexpected_tool_arguments():
    assert validate_tool_call(
        {
            "name": "send_message",
            "args": {
                "to": "TestUser",
                "text": "Hello",
                "approved": True,
            },
        },
        REGISTRY,
    )


def test_invalid_payment_tool_arguments():
    assert validate_tool_call(
        {
            "name": "collect_token_advance",
            "args": {
                "tenant_id": "TEN002",
                "amount": "2000",
            },
        },
        REGISTRY,
    )


def test_valid_payment_tool_arguments():
    assert validate_tool_call(
        {
            "name": "collect_token_advance",
            "args": {
                "tenant_id": "TEN002",
                "amount": 2000,
            },
        },
        REGISTRY,
        "collect token advance TEN002 2000",
    ) is None


def test_invalid_move_in_date():
    assert validate_tool_call(
        {
            "name": "schedule_move_in",
            "args": {
                "tenant_id": "TEN002",
                "move_in_date": "2027-02-30",
            },
        },
        REGISTRY,
    )


def test_valid_read_only_tool():
    assert validate_tool_call(
        {
            "name": "search_documents",
            "args": {"query": "KYC policy"},
        },
        REGISTRY,
    ) is None