
"""Document processing tools for PG tenant onboarding."""

import json
import re
import sqlite3
from contextlib import closing
from datetime import date

from langchain_core.tools import tool

from app.config import get_client_config
from app.tools.database import DEFAULT_DB_PATH


MINIMUM_AGE = 18

REQUIRED_DOCUMENT_TYPES = {
    "AADHAAR",
    "PHOTO",
    "COLLEGE_ID",
}


def _is_masked_id(value: str) -> bool:
    """Check the expected masked identity number format."""
    return bool(
        re.fullmatch(r"XXXX-XXXX-[0-9]{4}", value or "")
    )


def _normalize_name(value: str) -> str:
    """Normalize names for case-insensitive comparison."""
    return " ".join((value or "").split()).casefold()


def _calculate_age(date_of_birth: str) -> int:
    """Calculate age from an ISO-format date of birth."""
    dob = date.fromisoformat(date_of_birth)
    today = date.today()

    if dob > today:
        raise ValueError("Date of birth cannot be in the future")

    return (
        today.year - dob.year
        - ((today.month, today.day) < (dob.month, dob.day))
    )


@tool
def extract_id_details(document_id: str) -> str:
    """Retrieve simulated OCR results for a submitted document."""

    document_id = document_id.strip()

    if not document_id:
        return json.dumps({
            "error": "Document ID cannot be empty"
        })

    try:
        with closing(sqlite3.connect(DEFAULT_DB_PATH)) as connection, connection:
            connection.row_factory = sqlite3.Row

            document = connection.execute(
                """
                SELECT document_id, tenant_id, document_type,
                       submission_status, extracted_name,
                       extracted_date_of_birth, masked_id_number,
                       ocr_status
                FROM documents
                WHERE document_id = ?
                """,
                (document_id,),
            ).fetchone()

        if document is None:
            return json.dumps({
                "error": "Document not found"
            })

        if document["submission_status"] != "SUBMITTED":
            return json.dumps({
                "error": "Document has not been submitted"
            })

        if document["ocr_status"] != "SUCCESS":
            return json.dumps({
                "error": "OCR requires manual review"
            })

        result = dict(document)

        if not _is_masked_id(result["masked_id_number"]):
            result["masked_id_number"] = ""

        result["simulated"] = True

        return json.dumps(result, ensure_ascii=False)

    except sqlite3.Error:
        return json.dumps({
            "error": "Database lookup failed"
        })


@tool
def validate_kyc_fields(tenant_id: str) -> str:
    """Validate KYC fields without granting human approval."""

    tenant_id = tenant_id.strip()

    if not tenant_id:
        return json.dumps({
            "error": "Tenant ID cannot be empty"
        })

    cfg = get_client_config()
    minimum_age = cfg.kyc.minimum_age
    required_document_types = set(cfg.kyc.required_documents)

    try:
        with closing(sqlite3.connect(DEFAULT_DB_PATH)) as connection, connection:
            connection.row_factory = sqlite3.Row

            tenant = connection.execute(
                """
                SELECT tenant_id, full_name, date_of_birth
                FROM tenants
                WHERE tenant_id = ?
                """,
                (tenant_id,),
            ).fetchone()

            if tenant is None:
                return json.dumps({
                    "error": "Tenant not found"
                })

            documents = connection.execute(
                """
                SELECT document_type, submission_status,
                       extracted_name, extracted_date_of_birth,
                       masked_id_number, ocr_status
                FROM documents
                WHERE tenant_id = ?
                """,
                (tenant_id,),
            ).fetchall()

            guardian = connection.execute(
                """
                SELECT guardian_id
                FROM guardians
                WHERE tenant_id = ?
                AND TRIM(guardian_name) != ''
                AND TRIM(phone_number) != ''
                LIMIT 1
                """,
                (tenant_id,),
            ).fetchone()

        submitted = [
            document for document in documents
            if document["submission_status"] == "SUBMITTED"
        ]

        submitted_types = {
            document["document_type"]
            for document in submitted
        }

        missing_documents = sorted(
            required_document_types - submitted_types
        )

        relevant_documents = [
            document for document in submitted
            if document["document_type"]
            in required_document_types
        ]

        ocr_success = bool(relevant_documents) and all(
            document["ocr_status"] == "SUCCESS"
            for document in relevant_documents
        )

        name_match = bool(relevant_documents) and all(
            bool(_normalize_name(document["extracted_name"]))
            and _normalize_name(document["extracted_name"])
            == _normalize_name(tenant["full_name"])
            for document in relevant_documents
        )

        identity_documents = [
            document for document in relevant_documents
            if document["document_type"] == "AADHAAR"
        ]

        dob_match = (
            len(identity_documents) == 1
            and identity_documents[0]["extracted_date_of_birth"]
            == tenant["date_of_birth"]
        )

        masked_id_valid = (
            len(identity_documents) == 1
            and _is_masked_id(
                identity_documents[0]["masked_id_number"]
            )
        )

        try:
            age = _calculate_age(tenant["date_of_birth"])
            age_valid = age >= minimum_age
        except (ValueError, TypeError):
            age_valid = False

        checks = {
            "documents_complete": not missing_documents,
            "guardian_details_present": guardian is not None,
            "ocr_success": ocr_success,
            "name_match": name_match,
            "date_of_birth_match": dob_match,
            "age_valid": age_valid,
            "masked_id_valid": masked_id_valid,
        }

        passed = all(checks.values())

        return json.dumps({
            "tenant_id": tenant_id,
            "validation_status": (
                "PASSED" if passed else "REVIEW_REQUIRED"
            ),
            "checks": checks,
            "minimum_age": minimum_age,
            "max_retries": cfg.kyc.max_retries,
            "required_documents": list(cfg.kyc.required_documents),
            "missing_documents": missing_documents,
            "validation_errors": [
                name for name, valid in checks.items()
                if not valid
            ],
            "requires_warden_approval": True,
            "kyc_approved": False,
        })

    except sqlite3.Error:
        return json.dumps({
            "error": "Database lookup failed"
        })


def _prepare_document(
    tenant_id: str,
    document_type: str,
) -> dict:
    """Prepare a draft using existing approved KYC records."""

    tenant_id = tenant_id.strip()

    if not tenant_id:
        return {"error": "Tenant ID cannot be empty"}

    try:
        with closing(sqlite3.connect(DEFAULT_DB_PATH)) as connection, connection:
            connection.row_factory = sqlite3.Row

            tenant = connection.execute(
                """
                SELECT tenant_id, full_name, property_id,
                       onboarding_status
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

            if (
                tenant["onboarding_status"]
                not in {"KYC_APPROVED", "BED_ALLOCATED"}
                or len(reviews) != 1
                or reviews[0]["warden_decision"] != "APPROVED"
            ):
                return {
                    "error": "Warden KYC approval is required"
                }

            agreements = connection.execute(
                """
                SELECT agreement_id, bed_id, start_date,
                       end_date, monthly_rent,
                       owner_approval_status
                FROM agreements
                WHERE tenant_id = ?
                """,
                (tenant_id,),
            ).fetchall()

            if len(agreements) != 1:
                return {
                    "error": "A unique agreement record is required"
                }

            agreement = agreements[0]

            allocation_table = connection.execute(
                """
                SELECT 1
                FROM sqlite_master
                WHERE type = 'table' AND name = 'bed_allocations'
                """
            ).fetchone()

            if allocation_table is not None:
                tenant_allocation = connection.execute(
                    """
                    SELECT bed_id
                    FROM bed_allocations
                    WHERE tenant_id = ?
                    LIMIT 1
                    """,
                    (tenant_id,),
                ).fetchone()

                if (
                    tenant_allocation is not None
                    and tenant_allocation["bed_id"] != agreement["bed_id"]
                ):
                    return {
                        "error": (
                            "Agreement bed conflicts with the persisted "
                            "allocated bed"
                        ),
                        "allocated_bed_id": tenant_allocation["bed_id"],
                        "agreement_bed_id": agreement["bed_id"],
                    }

                bed_allocation = connection.execute(
                    """
                    SELECT tenant_id
                    FROM bed_allocations
                    WHERE bed_id = ?
                    LIMIT 1
                    """,
                    (agreement["bed_id"],),
                ).fetchone()

                if (
                    bed_allocation is not None
                    and bed_allocation["tenant_id"] != tenant_id
                ):
                    return {
                        "error": (
                            "Agreement bed is allocated to another tenant"
                        ),
                        "agreement_bed_id": agreement["bed_id"],
                    }

        draft = {
            "document_type": document_type,
            "document_status": "DRAFT",
            "tenant_id": tenant_id,
            "tenant_name": tenant["full_name"],
            "property_id": tenant["property_id"],
            "agreement_id": agreement["agreement_id"],
            "bed_id": agreement["bed_id"],
            "start_date": agreement["start_date"],
            "end_date": agreement["end_date"],
            "owner_approval_status": (
                agreement["owner_approval_status"]
            ),
            "requires_owner_review": True,
            "simulated": True,
            "official_document": False,
        }

        if document_type == "RENTAL_AGREEMENT":
            draft["monthly_rent"] = agreement["monthly_rent"]
            draft["currency"] = get_client_config().agreement.currency

        draft["message"] = (
            "Structured draft prepared for human review. "
            "No official document has been issued."
        )

        return draft

    except sqlite3.Error:
        return {"error": "Database lookup failed"}


@tool
def generate_agreement(tenant_id: str) -> str:
    """Prepare a structured rental agreement draft."""
    return json.dumps(
        _prepare_document(tenant_id, "RENTAL_AGREEMENT"),
        ensure_ascii=False,
    )


@tool
def generate_police_verification(tenant_id: str) -> str:
    """Prepare a structured police-verification draft."""
    return json.dumps(
        _prepare_document(tenant_id, "POLICE_VERIFICATION"),
        ensure_ascii=False,
    )
