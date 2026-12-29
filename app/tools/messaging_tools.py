"""Simulated messaging tools for PG tenant onboarding."""

import json

from langchain_core.tools import tool

from app.config import get_client_config
from app.guardrails import validate_identifier


DOCUMENT_LABELS = {
    "AADHAAR": "Masked Aadhaar or other identity proof",
    "PHOTO": "Passport-size photograph",
    "COLLEGE_ID": "College ID",
    "OFFICE_ID": "Office ID",
}


REQUIRED_DOCUMENTS = [
    "Masked Aadhaar or other identity proof",
    "Passport-size photograph",
    "College or office ID",
    "Guardian contact details",
]


ONBOARDING_MESSAGES = {
    "KYC_PENDING": (
        "Your KYC verification is pending."
    ),
    "KYC_APPROVED": (
        "Your KYC verification has been approved."
    ),
    "KYC_REJECTED": (
        "Your KYC requires correction. "
        "Please contact the warden."
    ),
    "BED_ALLOCATED": (
        "Your bed has been allocated."
    ),
    "PAYMENT_PENDING": (
        "Your token advance payment is pending."
    ),
    "COMPLETED": (
        "Your onboarding has been completed."
    ),
}


@tool
def request_documents(tenant_id: str) -> str:
    """Prepare a simulated request for required KYC documents."""

    tenant_id = tenant_id.strip()

    if not tenant_id:
        return json.dumps({
            "error": "Tenant ID cannot be empty"
        })

    error = validate_identifier(
        "tenant_id",
        tenant_id,
    )

    if error:
        return json.dumps({"error": error})

    cfg = get_client_config()
    required_documents = [
        DOCUMENT_LABELS.get(doc_type, doc_type)
        for doc_type in cfg.kyc.required_documents
    ] + ["Guardian contact details"]

    message = (
        "Please submit the following documents "
        f"for {cfg.client.display_name} onboarding: "
        + ", ".join(required_documents)
        + ". Submit them through an approved secure channel."
    )

    return json.dumps({
        "tenant_id": tenant_id,
        "client_id": cfg.client.client_id,
        "channel": "simulated_whatsapp",
        "status": "SIMULATED",
        "required_documents": required_documents,
        "message": message,
    })


@tool
def send_onboarding_update(
    tenant_id: str,
    status: str,
) -> str:
    """Prepare a simulated onboarding status notification."""

    tenant_id = tenant_id.strip()
    status = status.strip().upper()

    if not tenant_id:
        return json.dumps({
            "error": "Tenant ID cannot be empty"
        })

    error = validate_identifier(
        "tenant_id",
        tenant_id,
    )

    if error:
        return json.dumps({"error": error})

    if status not in ONBOARDING_MESSAGES:
        return json.dumps({
            "error": "Unsupported onboarding status",
            "allowed_statuses": list(
                ONBOARDING_MESSAGES
            ),
        })

    return json.dumps({
        "tenant_id": tenant_id,
        "channel": "simulated_whatsapp",
        "status": "SIMULATED",
        "onboarding_status": status,
        "message": ONBOARDING_MESSAGES[status],
    })