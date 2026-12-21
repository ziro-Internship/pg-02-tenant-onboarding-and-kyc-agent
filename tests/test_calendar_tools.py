
"""Unit tests for PG onboarding calendar tools."""

import json
import sqlite3
from datetime import date, timedelta

import pytest

from app.tools import calendar_tools
from app.tools.database import initialize_database
from app.tools.calendar_tools import (
    check_move_in_eligibility,
    schedule_move_in,
)


@pytest.fixture(autouse=True)
def test_database(tmp_path, monkeypatch):
    db_path = tmp_path / "test_calendar.db"
    initialize_database(db_path)

    monkeypatch.setattr(
        calendar_tools,
        "DEFAULT_DB_PATH",
        db_path,
    )

    # Use relative dates so tests remain valid in the future.
    with sqlite3.connect(db_path) as connection:
        connection.execute(
            """
            UPDATE agreements
            SET start_date = ?, end_date = ?
            WHERE agreement_id = ?
            """,
            (
                date.today().isoformat(),
                (date.today() + timedelta(days=365)).isoformat(),
                "AGR001",
            ),
        )

    return db_path


def test_move_in_eligible():
    result = json.loads(
        check_move_in_eligibility.invoke({
            "tenant_id": "TEN002",
        })
    )

    assert result["eligible"] is True
    assert all(result["checks"].values())
    assert result["missing_requirements"] == []


def test_move_in_rejected_kyc():
    result = json.loads(
        check_move_in_eligibility.invoke({
            "tenant_id": "TEN001",
        })
    )

    assert result["eligible"] is False
    assert "warden_approved" in result["missing_requirements"]


def test_move_in_unknown_tenant():
    result = json.loads(
        check_move_in_eligibility.invoke({
            "tenant_id": "TEN999",
        })
    )

    assert result["error"] == "Tenant not found"


def test_move_in_empty_tenant():
    result = json.loads(
        check_move_in_eligibility.invoke({
            "tenant_id": " ",
        })
    )

    assert result["error"] == "Tenant ID cannot be empty"


def test_move_in_unpaid_token():
    result = json.loads(
        check_move_in_eligibility.invoke({
            "tenant_id": "TEN005",
        })
    )

    assert result["eligible"] is False
    assert "token_advance_paid" in result["missing_requirements"]


def test_move_in_owner_not_approved(test_database):
    with sqlite3.connect(test_database) as connection:
        connection.execute(
            """
            UPDATE agreements
            SET owner_approval_status = 'PENDING'
            WHERE agreement_id = 'AGR001'
            """
        )

    result = json.loads(
        check_move_in_eligibility.invoke({
            "tenant_id": "TEN002",
        })
    )

    assert result["eligible"] is False
    assert "agreement_approved" in result["missing_requirements"]


def test_move_in_warden_not_approved(test_database):
    with sqlite3.connect(test_database) as connection:
        connection.execute(
            """
            UPDATE kyc_reviews
            SET warden_decision = 'PENDING'
            WHERE tenant_id = 'TEN002'
            """
        )

    result = json.loads(
        check_move_in_eligibility.invoke({
            "tenant_id": "TEN002",
        })
    )

    assert result["eligible"] is False
    assert "warden_approved" in result["missing_requirements"]


def test_schedule_move_in():
    move_in_date = (
        date.today() + timedelta(days=7)
    ).isoformat()

    result = json.loads(
        schedule_move_in.invoke({
            "tenant_id": "TEN002",
            "move_in_date": move_in_date,
        })
    )

    assert result["tenant_id"] == "TEN002"
    assert result["move_in_date"] == move_in_date
    assert result["calendar_status"] == "SIMULATED"
    assert result["simulated"] is True
    assert result["appointment_id"].startswith("SIM_CAL_")


def test_schedule_invalid_date():
    result = json.loads(
        schedule_move_in.invoke({
            "tenant_id": "TEN002",
            "move_in_date": "invalid-date",
        })
    )

    assert result["error"] == "Invalid date. Use YYYY-MM-DD"


def test_schedule_past_date():
    past_date = (
        date.today() - timedelta(days=1)
    ).isoformat()

    result = json.loads(
        schedule_move_in.invoke({
            "tenant_id": "TEN002",
            "move_in_date": past_date,
        })
    )

    assert result["error"] == "Move-in date cannot be in the past"


def test_schedule_outside_agreement():
    future_date = (
        date.today() + timedelta(days=366)
    ).isoformat()

    result = json.loads(
        schedule_move_in.invoke({
            "tenant_id": "TEN002",
            "move_in_date": future_date,
        })
    )

    assert result["error"] == (
        "Move-in date is outside the agreement period"
    )


def test_calendar_database_error(tmp_path, monkeypatch):
    monkeypatch.setattr(
        calendar_tools,
        "DEFAULT_DB_PATH",
        tmp_path / "uninitialized.db",
    )

    result = json.loads(
        check_move_in_eligibility.invoke({
            "tenant_id": "TEN002",
        })
    )

    assert result["error"] == "Database lookup failed"
