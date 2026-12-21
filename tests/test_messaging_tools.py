
"""Unit tests for PG onboarding messaging tools."""

import json

from app.tools.messaging_tools import (
    request_documents,
    send_onboarding_update,
)


def test_request_documents():
    result = json.loads(
        request_documents.invoke({"tenant_id": "TEN001"})
    )

    assert result["tenant_id"] == "TEN001"
    assert result["status"] == "SIMULATED"
    assert result["channel"] == "simulated_whatsapp"
    assert len(result["required_documents"]) == 4
    assert "secure channel" in result["message"]


def test_request_documents_empty_tenant_id():
    result = json.loads(
        request_documents.invoke({"tenant_id": "   "})
    )

    assert result["error"] == "Tenant ID cannot be empty"


def test_send_onboarding_update():
    result = json.loads(
        send_onboarding_update.invoke({
            "tenant_id": "TEN002",
            "status": "KYC_APPROVED",
        })
    )

    assert result["tenant_id"] == "TEN002"
    assert result["status"] == "SIMULATED"
    assert result["onboarding_status"] == "KYC_APPROVED"
    assert "approved" in result["message"]


def test_send_onboarding_update_invalid_status():
    result = json.loads(
        send_onboarding_update.invoke({
            "tenant_id": "TEN001",
            "status": "INVALID_STATUS",
        })
    )

    assert result["error"] == "Unsupported onboarding status"


def test_send_onboarding_update_empty_tenant_id():
    result = json.loads(
        send_onboarding_update.invoke({
            "tenant_id": "",
            "status": "KYC_APPROVED",
        })
    )

    assert result["error"] == "Tenant ID cannot be empty"


def test_send_onboarding_update_normalizes_status():
    result = json.loads(
        send_onboarding_update.invoke({
            "tenant_id": " TEN002 ",
            "status": " kyc_approved ",
        })
    )

    assert result["tenant_id"] == "TEN002"
    assert result["onboarding_status"] == "KYC_APPROVED"
