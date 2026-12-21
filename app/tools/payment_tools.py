
"""Simulated payment tools for PG tenant onboarding."""

import json
import sqlite3
from uuid import uuid4

from langchain_core.tools import tool

from app.tools.database import DEFAULT_DB_PATH


@tool
def collect_token_advance(tenant_id: str, amount: int) -> str:
    """Prepare a simulated Razorpay token advance request in INR."""
    tenant_id = tenant_id.strip()

    if not tenant_id:
        return json.dumps({
            "error": "Tenant ID cannot be empty"
        })

    if amount <= 0:
        return json.dumps({
            "error": "Amount must be greater than zero"
        })

    try:
        with sqlite3.connect(DEFAULT_DB_PATH) as connection:
            tenant = connection.execute(
                "SELECT tenant_id FROM tenants WHERE tenant_id = ?",
                (tenant_id,),
            ).fetchone()

        if tenant is None:
            return json.dumps({
                "error": "Tenant not found"
            })

    except sqlite3.Error:
        return json.dumps({
            "error": "Database lookup failed"
        })

    return json.dumps({
        "tenant_id": tenant_id,
        "payment_type": "TOKEN_ADVANCE",
        "amount": amount,
        "currency": "INR",
        "payment_status": "PENDING",
        "payment_gateway": "RAZORPAY",
        "gateway_reference": f"SIM_{uuid4().hex}",
        "simulated": True,
        "message": "Simulated payment request created. No money collected.",
    })


@tool
def check_payment_status(payment_id: str) -> str:
    """Retrieve the status of an existing payment using its payment ID."""
    payment_id = payment_id.strip()

    if not payment_id:
        return json.dumps({
            "error": "Payment ID cannot be empty"
        })

    try:
        with sqlite3.connect(DEFAULT_DB_PATH) as connection:
            connection.row_factory = sqlite3.Row

            payment = connection.execute(
                """
                SELECT payment_id, tenant_id, agreement_id,
                       payment_type, amount, payment_status,
                       payment_gateway
                FROM payments
                WHERE payment_id = ?
                LIMIT 1
                """,
                (payment_id,),
            ).fetchone()

        if payment is None:
            return json.dumps({
                "error": "Payment not found"
            })

        return json.dumps(dict(payment), ensure_ascii=False)

    except sqlite3.Error:
        return json.dumps({
            "error": "Database lookup failed"
        })
