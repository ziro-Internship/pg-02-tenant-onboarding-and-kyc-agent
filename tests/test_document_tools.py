
"""Unit tests for PG onboarding document tools."""

import json
import sqlite3
from datetime import date

import pytest

from app.tools import document_tools
from app.tools.database import initialize_database
from app.tools.document_tools import (
    extract_id_details,
    validate_kyc_fields,
    generate_agreement,
    generate_police_verification,
)


@pytest.fixture(autouse=True)
def test_database(tmp_path, monkeypatch):
    db_path = tmp_path / "test_documents.db"
    initialize_database(db_path)

    monkeypatch.setattr(
        document_tools,
        "DEFAULT_DB_PATH",
        db_path,
    )

    return db_path


# ----------------------------------------
# OCR extraction tests
# ----------------------------------------

def test_extract_id_details():
    result = json.loads(
        extract_id_details.invoke({
            "document_id": "DOC004",
        })
    )

    assert result["document_id"] == "DOC004"
    assert result["tenant_id"] == "TEN002"
    assert result["document_type"] == "AADHAAR"
    assert result["masked_id_number"] == "XXXX-XXXX-1241"
    assert result["ocr_status"] == "SUCCESS"
    assert result["simulated"] is True


def test_extract_unknown_document():
    result = json.loads(
        extract_id_details.invoke({
            "document_id": "DOC999",
        })
    )

    assert result["error"] == "Document not found"


def test_extract_empty_document_id():
    result = json.loads(
        extract_id_details.invoke({
            "document_id": " ",
        })
    )

    assert result["error"] == "Document ID cannot be empty"


def test_extract_unsubmitted_document(test_database):
    with sqlite3.connect(test_database) as connection:
        connection.execute(
            """
            UPDATE documents
            SET submission_status = 'PENDING'
            WHERE document_id = 'DOC004'
            """
        )

    result = json.loads(
        extract_id_details.invoke({
            "document_id": "DOC004",
        })
    )

    assert result["error"] == "Document has not been submitted"


def test_extract_failed_ocr(test_database):
    with sqlite3.connect(test_database) as connection:
        connection.execute(
            """
            UPDATE documents
            SET ocr_status = 'FAILED'
            WHERE document_id = 'DOC004'
            """
        )

    result = json.loads(
        extract_id_details.invoke({
            "document_id": "DOC004",
        })
    )

    assert result["error"] == "OCR requires manual review"


def test_extract_hides_unmasked_identity(test_database):
    with sqlite3.connect(test_database) as connection:
        connection.execute(
            """
            UPDATE documents
            SET masked_id_number = 'UNMASKED_TEST_VALUE'
            WHERE document_id = 'DOC004'
            """
        )

    result = json.loads(
        extract_id_details.invoke({
            "document_id": "DOC004",
        })
    )

    assert result["masked_id_number"] == ""


# ----------------------------------------
# KYC validation tests
# ----------------------------------------

def test_validate_kyc_success():
    result = json.loads(
        validate_kyc_fields.invoke({
            "tenant_id": "TEN002",
        })
    )

    assert result["validation_status"] == "PASSED"
    assert all(result["checks"].values())
    assert result["missing_documents"] == []
    assert result["validation_errors"] == []
    assert result["requires_warden_approval"] is True
    assert result["kyc_approved"] is False


def test_validate_missing_document(test_database):
    with sqlite3.connect(test_database) as connection:
        connection.execute(
            """
            DELETE FROM documents
            WHERE tenant_id = 'TEN002'
            AND document_type = 'COLLEGE_ID'
            """
        )

    result = json.loads(
        validate_kyc_fields.invoke({
            "tenant_id": "TEN002",
        })
    )

    assert result["validation_status"] == "REVIEW_REQUIRED"
    assert result["checks"]["documents_complete"] is False
    assert "COLLEGE_ID" in result["missing_documents"]


def test_validate_name_mismatch(test_database):
    with sqlite3.connect(test_database) as connection:
        connection.execute(
            """
            UPDATE documents
            SET extracted_name = 'Different Test Name'
            WHERE document_id = 'DOC004'
            """
        )

    result = json.loads(
        validate_kyc_fields.invoke({
            "tenant_id": "TEN002",
        })
    )

    assert result["checks"]["name_match"] is False
    assert result["validation_status"] == "REVIEW_REQUIRED"


def test_validate_age_failure(test_database):
    underage_dob = date.today().replace(day=1).isoformat()

    with sqlite3.connect(test_database) as connection:
        connection.execute(
            """
            UPDATE tenants
            SET date_of_birth = ?
            WHERE tenant_id = 'TEN002'
            """,
            (underage_dob,),
        )

        connection.execute(
            """
            UPDATE documents
            SET extracted_date_of_birth = ?
            WHERE tenant_id = 'TEN002'
            """,
            (underage_dob,),
        )

    result = json.loads(
        validate_kyc_fields.invoke({
            "tenant_id": "TEN002",
        })
    )

    assert result["checks"]["age_valid"] is False
    assert result["validation_status"] == "REVIEW_REQUIRED"


def test_validate_invalid_masked_id(test_database):
    with sqlite3.connect(test_database) as connection:
        connection.execute(
            """
            UPDATE documents
            SET masked_id_number = 'INVALID'
            WHERE document_id = 'DOC004'
            """
        )

    result = json.loads(
        validate_kyc_fields.invoke({
            "tenant_id": "TEN002",
        })
    )

    assert result["checks"]["masked_id_valid"] is False
    assert result["validation_status"] == "REVIEW_REQUIRED"


def test_validate_missing_guardian(test_database):
    with sqlite3.connect(test_database) as connection:
        connection.execute(
            """
            DELETE FROM guardians
            WHERE tenant_id = 'TEN002'
            """
        )

    result = json.loads(
        validate_kyc_fields.invoke({
            "tenant_id": "TEN002",
        })
    )

    assert result["checks"]["guardian_details_present"] is False
    assert result["validation_status"] == "REVIEW_REQUIRED"


def test_validate_unknown_tenant():
    result = json.loads(
        validate_kyc_fields.invoke({
            "tenant_id": "TEN999",
        })
    )

    assert result["error"] == "Tenant not found"


def test_validate_empty_tenant():
    result = json.loads(
        validate_kyc_fields.invoke({
            "tenant_id": "",
        })
    )

    assert result["error"] == "Tenant ID cannot be empty"


# ----------------------------------------
# Document generation tests
# ----------------------------------------

def test_generate_agreement():
    result = json.loads(
        generate_agreement.invoke({
            "tenant_id": "TEN002",
        })
    )

    assert result["document_type"] == "RENTAL_AGREEMENT"
    assert result["document_status"] == "DRAFT"
    assert result["agreement_id"] == "AGR001"
    assert result["monthly_rent"] == "12500"
    assert result["currency"] == "INR"
    assert result["requires_owner_review"] is True
    assert result["official_document"] is False
    assert result["simulated"] is True


def test_generate_police_verification():
    result = json.loads(
        generate_police_verification.invoke({
            "tenant_id": "TEN002",
        })
    )

    assert result["document_type"] == "POLICE_VERIFICATION"
    assert result["document_status"] == "DRAFT"
    assert result["agreement_id"] == "AGR001"
    assert result["requires_owner_review"] is True
    assert result["official_document"] is False
    assert result["simulated"] is True


def test_generate_agreement_rejected_kyc():
    result = json.loads(
        generate_agreement.invoke({
            "tenant_id": "TEN001",
        })
    )

    assert result["error"] == "Warden KYC approval is required"


def test_generate_without_warden_approval(test_database):
    with sqlite3.connect(test_database) as connection:
        connection.execute(
            """
            UPDATE kyc_reviews
            SET warden_decision = 'PENDING'
            WHERE tenant_id = 'TEN002'
            """
        )

    result = json.loads(
        generate_police_verification.invoke({
            "tenant_id": "TEN002",
        })
    )

    assert result["error"] == "Warden KYC approval is required"


def test_generate_missing_agreement(test_database):
    with sqlite3.connect(test_database) as connection:
        connection.execute(
            """
            DELETE FROM agreements
            WHERE tenant_id = 'TEN002'
            """
        )

    result = json.loads(
        generate_agreement.invoke({
            "tenant_id": "TEN002",
        })
    )

    assert result["error"] == (
        "A unique agreement record is required"
    )


def test_document_database_error(tmp_path, monkeypatch):
    monkeypatch.setattr(
        document_tools,
        "DEFAULT_DB_PATH",
        tmp_path / "uninitialized.db",
    )

    result = json.loads(
        extract_id_details.invoke({
            "document_id": "DOC004",
        })
    )

    assert result["error"] == "Database lookup failed"
