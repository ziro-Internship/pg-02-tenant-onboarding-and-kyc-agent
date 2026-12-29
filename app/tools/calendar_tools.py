
"""Simulated calendar tools for PG tenant onboarding."""

import json
import sqlite3
from contextlib import closing
from datetime import date, timedelta
from uuid import uuid4

from langchain_core.tools import tool

from app.config import get_client_config
from app.tools.database import DEFAULT_DB_PATH


def _check_eligibility(tenant_id: str) -> dict:
    """Check database-backed move-in prerequisites."""
    tenant_id = tenant_id.strip()

    if not tenant_id:
        return {"error": "Tenant ID cannot be empty"}

    try:
        with closing(sqlite3.connect(DEFAULT_DB_PATH)) as connection, connection:
            connection.row_factory = sqlite3.Row

            tenant = connection.execute(
                """
                SELECT tenant_id, onboarding_status
                FROM tenants
                WHERE tenant_id = ?
                """,
                (tenant_id,),
            ).fetchone()

            if tenant is None:
                return {"error": "Tenant not found"}

            reviews = connection.execute(
                """
                SELECT warden_decision
                FROM kyc_reviews
                WHERE tenant_id = ?
                """,
                (tenant_id,),
            ).fetchall()

            agreements = connection.execute(
                """
                SELECT agreement_id, bed_id, start_date, end_date
                FROM agreements
                WHERE tenant_id = ?
                AND owner_approval_status = 'APPROVED'
                AND agreement_status = 'ACTIVE'
                """,
                (tenant_id,),
            ).fetchall()

            agreement = (
                agreements[0] if len(agreements) == 1 else None
            )

            payment = None

            if agreement is not None:
                payment = connection.execute(
                    """
                    SELECT payment_id
                    FROM payments
                    WHERE tenant_id = ?
                    AND agreement_id = ?
                    AND payment_type = 'TOKEN_ADVANCE'
                    AND payment_status = 'SUCCESS'
                    LIMIT 1
                    """,
                    (tenant_id, agreement["agreement_id"]),
                ).fetchone()

        checks = {
            "kyc_approved": (
                tenant["onboarding_status"]
                in {"KYC_APPROVED", "BED_ALLOCATED"}
            ),
            "warden_approved": (
                len(reviews) == 1
                and reviews[0]["warden_decision"] == "APPROVED"
            ),
            "agreement_approved": agreement is not None,
            "token_advance_paid": payment is not None,
        }

        result = {
            "tenant_id": tenant_id,
            "eligible": all(checks.values()),
            "checks": checks,
            "missing_requirements": [
                name for name, passed in checks.items()
                if not passed
            ],
        }

        if agreement is not None:
            result.update({
                "agreement_id": agreement["agreement_id"],
                "bed_id": agreement["bed_id"],
                "start_date": agreement["start_date"],
                "end_date": agreement["end_date"],
            })

        return result

    except sqlite3.Error:
        return {"error": "Database lookup failed"}


@tool
def check_move_in_eligibility(tenant_id: str) -> str:
    """Check whether a tenant meets move-in prerequisites."""
    return json.dumps(_check_eligibility(tenant_id))


@tool
def schedule_move_in(tenant_id: str, move_in_date: str) -> str:
    """Prepare a simulated move-in appointment using YYYY-MM-DD."""

    tenant_id = tenant_id.strip()
    move_in_date = move_in_date.strip()

    try:
        requested_date = date.fromisoformat(move_in_date)

        if requested_date.isoformat() != move_in_date:
            raise ValueError

    except ValueError:
        return json.dumps({
            "error": "Invalid date. Use YYYY-MM-DD"
        })

    if requested_date < date.today():
        return json.dumps({
            "error": "Move-in date cannot be in the past"
        })

    cfg = get_client_config()
    latest_allowed = date.today() + timedelta(days=cfg.scheduling.max_advance_days)

    if requested_date > latest_allowed:
        return json.dumps({
            "error": (
                "Move-in date exceeds the maximum advance booking window "
                f"({cfg.scheduling.max_advance_days} days)"
            )
        })

    eligibility = _check_eligibility(tenant_id)

    if "error" in eligibility:
        return json.dumps(eligibility)

    if not eligibility["eligible"]:
        return json.dumps({
            "error": "Tenant is not eligible for move-in",
            "missing_requirements": (
                eligibility["missing_requirements"]
            ),
        })

    try:
        start_date = date.fromisoformat(
            eligibility["start_date"]
        )
        end_date = date.fromisoformat(
            eligibility["end_date"]
        )

    except ValueError:
        return json.dumps({
            "error": "Invalid agreement dates"
        })

    if not start_date <= requested_date <= end_date:
        return json.dumps({
            "error": "Move-in date is outside the agreement period"
        })

    return json.dumps({
        "appointment_id": f"SIM_CAL_{uuid4().hex}",
        "tenant_id": tenant_id,
        "agreement_id": eligibility["agreement_id"],
        "bed_id": eligibility["bed_id"],
        "event_type": "TENANT_MOVE_IN",
        "move_in_date": requested_date.isoformat(),
        "calendar_status": "SIMULATED",
        "simulated": True,
        "message": "Simulated move-in appointment prepared.",
    })
