
"""Unit tests for PG onboarding payment tools."""

import json

import pytest

from app.tools import payment_tools
from app.tools.database import initialize_database
from app.tools.payment_tools import (
    collect_token_advance,
    check_payment_status,
)


@pytest.fixture(autouse=True)
def test_database(tmp_path, monkeypatch):
    db_path = tmp_path / "test_payments.db"
    initialize_database(db_path)

    monkeypatch.setattr(
        payment_tools,
        "DEFAULT_DB_PATH",
        db_path,
    )


def test_collect_token_advance():
    result = json.loads(
        collect_token_advance.invoke({
            "tenant_id": "TEN002",
            "amount": 2000,
        })
    )

    assert result["tenant_id"] == "TEN002"
    assert result["amount"] == 2000
    assert result["currency"] == "INR"
    assert result["payment_type"] == "TOKEN_ADVANCE"
    assert result["payment_status"] == "PENDING"
    assert result["payment_gateway"] == "RAZORPAY"
    assert result["simulated"] is True
    assert result["gateway_reference"].startswith("SIM_")


def test_collect_token_advance_empty_tenant():
    result = json.loads(
        collect_token_advance.invoke({
            "tenant_id": " ",
            "amount": 2000,
        })
    )

    assert result["error"] == "Tenant ID cannot be empty"


def test_collect_token_advance_invalid_amount():
    result = json.loads(
        collect_token_advance.invoke({
            "tenant_id": "TEN002",
            "amount": -500,
        })
    )

    assert result["error"] == "Amount must be greater than zero"


def test_collect_token_advance_unknown_tenant():
    result = json.loads(
        collect_token_advance.invoke({
            "tenant_id": "TEN999",
            "amount": 2000,
        })
    )

    assert result["error"] == "Tenant not found"


def test_check_payment_status():
    result = json.loads(
        check_payment_status.invoke({
            "payment_id": "PAY001",
        })
    )

    assert result["payment_id"] == "PAY001"
    assert result["tenant_id"] == "TEN002"
    assert result["payment_status"] == "SUCCESS"
    assert result["payment_type"] == "TOKEN_ADVANCE"
    assert result["amount"] == "2000"


def test_check_payment_status_not_found():
    result = json.loads(
        check_payment_status.invoke({
            "payment_id": "PAY999",
        })
    )

    assert result["error"] == "Payment not found"


def test_check_payment_status_empty_id():
    result = json.loads(
        check_payment_status.invoke({
            "payment_id": "",
        })
    )

    assert result["error"] == "Payment ID cannot be empty"


def test_payment_database_error(tmp_path, monkeypatch):
    monkeypatch.setattr(
        payment_tools,
        "DEFAULT_DB_PATH",
        tmp_path / "uninitialized.db",
    )

    result = json.loads(
        check_payment_status.invoke({
            "payment_id": "PAY001",
        })
    )

    assert result["error"] == "Database lookup failed"
