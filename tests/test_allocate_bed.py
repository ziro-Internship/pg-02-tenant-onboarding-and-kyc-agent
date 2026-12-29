"""Regression tests for atomic allocate_bed tool and approval workflow."""

import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import date, timedelta
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import HumanMessage

import app.api as api_module
from app.graph import build_graph
from app.guardrails import validate_tool_call
from app.llm import OfflineLLM
from app.tools import TOOLS, calendar_tools, document_tools, payment_tools, pg_tools
from app.tools.database import initialize_database


def _insert_approved_tenant(
    db_path,
    tenant_id="TEN900",
    full_name="Synthetic Approved Tenant",
    property_id="PG001",
    onboarding_status="KYC_APPROVED",
    warden_decision="APPROVED",
    include_review=True,
):
    """Insert an isolated synthetic tenant without an existing agreement."""
    with closing(sqlite3.connect(db_path)) as connection, connection:
        connection.execute(
            """
            INSERT INTO tenants (
                tenant_id, full_name, date_of_birth, gender,
                phone_number, email, occupation, institution_or_company,
                property_id, onboarding_status, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                tenant_id,
                full_name,
                "2000-01-15",
                "Other",
                "9000009000",
                f"{tenant_id.lower()}@example.test",
                "Student",
                "Synthetic Institute",
                property_id,
                onboarding_status,
                "2026-12-29T00:00:00",
            ),
        )
        if include_review:
            connection.execute(
                """
                INSERT INTO kyc_reviews (
                    review_id, tenant_id, completeness_status,
                    name_match_status, age_validation_status,
                    validation_notes, retry_count, warden_decision,
                    reviewed_by, reviewed_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    f"KYC_{tenant_id}",
                    tenant_id,
                    "COMPLETE",
                    "MATCH",
                    "PASS",
                    "Synthetic KYC decision for tests.",
                    "0",
                    warden_decision,
                    "Warden_Test" if warden_decision != "PENDING" else "",
                    "2026-12-29T00:00:00" if warden_decision != "PENDING" else "",
                ),
            )
        connection.execute(
            """
            INSERT INTO guardians (
                guardian_id, tenant_id, guardian_name,
                relationship, phone_number, address
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                f"GUA_{tenant_id}",
                tenant_id,
                "Synthetic Guardian",
                "Parent",
                "9000009001",
                "Synthetic Address",
            ),
        )
        for index, (doc_type, masked) in enumerate(
            [
                ("AADHAAR", "XXXX-XXXX-9000"),
                ("PHOTO", ""),
                ("COLLEGE_ID", ""),
            ],
            start=1,
        ):
            connection.execute(
                """
                INSERT INTO documents (
                    document_id, tenant_id, document_type, file_path,
                    submission_status, extracted_name,
                    extracted_date_of_birth, masked_id_number,
                    ocr_status, submitted_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    f"DOC_{tenant_id}_{index}",
                    tenant_id,
                    doc_type,
                    f"synthetic/{tenant_id}/{doc_type.lower()}.png",
                    "SUBMITTED",
                    full_name,
                    "2000-01-15",
                    masked,
                    "SUCCESS",
                    "2026-12-29T00:00:00",
                ),
            )


def _fetch_scalar(db_path, query, params=()):
    with closing(sqlite3.connect(db_path)) as connection:
        row = connection.execute(query, params).fetchone()
    return row[0] if row else None


@pytest.fixture
def isolated_db(tmp_path, monkeypatch):
    """Create an isolated SQLite DB and point all DB-backed tools to it."""
    db_path = tmp_path / "test_allocate_bed.db"
    initialize_database(db_path)

    for module in (pg_tools, document_tools, payment_tools, calendar_tools):
        monkeypatch.setattr(module, "DEFAULT_DB_PATH", db_path)

    _insert_approved_tenant(db_path, "TEN900", property_id="PG001")
    return db_path


@pytest.fixture
def api_client(isolated_db, monkeypatch):
    """Create a FastAPI TestClient bound to an isolated graph and database."""
    graph = build_graph(OfflineLLM())
    monkeypatch.setattr(api_module, "graph", graph)

    with TestClient(api_module.app) as client:
        yield client, isolated_db


# ------------------------------------------------------------------
# Direct tool unit & database persistence tests
# ------------------------------------------------------------------

def test_allocate_bed_success_and_persistence(isolated_db):
    result = json.loads(
        pg_tools.allocate_bed.invoke(
            {"tenant_id": "TEN900", "bed_id": "BED003"}
        )
    )

    assert result["allocation_status"] == "ALLOCATED"
    assert result["bed_status"] == "OCCUPIED"
    assert result["onboarding_status"] == "BED_ALLOCATED"
    assert result["property_id"] == "PG001"
    assert result["persisted"] is True
    assert result["allocation_id"].startswith("ALLOC_")
    assert result["event_id"].startswith("EVT_")

    # Verify persistence with fresh connections.
    assert _fetch_scalar(
        isolated_db,
        "SELECT status FROM beds WHERE bed_id = ?",
        ("BED003",),
    ) == "OCCUPIED"
    assert _fetch_scalar(
        isolated_db,
        "SELECT onboarding_status FROM tenants WHERE tenant_id = ?",
        ("TEN900",),
    ) == "BED_ALLOCATED"
    assert _fetch_scalar(
        isolated_db,
        "SELECT bed_id FROM bed_allocations WHERE tenant_id = ?",
        ("TEN900",),
    ) == "BED003"
    assert _fetch_scalar(
        isolated_db,
        "SELECT COUNT(*) FROM onboarding_events "
        "WHERE tenant_id = ? AND event_type = 'BED_ALLOCATED'",
        ("TEN900",),
    ) == 1


@pytest.mark.parametrize("tenant_id", ["TEN001", "TEN004", "TEN009"])
def test_allocate_bed_blocked_before_kyc_approval(isolated_db, tenant_id):
    result = json.loads(
        pg_tools.allocate_bed.invoke(
            {"tenant_id": tenant_id, "bed_id": "BED003"}
        )
    )

    assert result["error"] == "Warden KYC approval is required"
    assert _fetch_scalar(
        isolated_db, "SELECT status FROM beds WHERE bed_id = 'BED003'"
    ) == "VACANT"
    assert _fetch_scalar(
        isolated_db, "SELECT COUNT(*) FROM bed_allocations"
    ) == 0


def test_allocate_bed_blocked_when_review_not_approved(isolated_db):
    _insert_approved_tenant(
        isolated_db,
        "TEN901",
        property_id="PG001",
        onboarding_status="KYC_APPROVED",
        warden_decision="PENDING",
    )

    result = json.loads(
        pg_tools.allocate_bed.invoke(
            {"tenant_id": "TEN901", "bed_id": "BED003"}
        )
    )

    assert result["error"] == "Warden KYC approval is required"
    assert _fetch_scalar(
        isolated_db, "SELECT status FROM beds WHERE bed_id = 'BED003'"
    ) == "VACANT"


def test_allocate_bed_blocked_when_review_missing(isolated_db):
    _insert_approved_tenant(
        isolated_db,
        "TEN902",
        property_id="PG001",
        onboarding_status="KYC_APPROVED",
        include_review=False,
    )

    result = json.loads(
        pg_tools.allocate_bed.invoke(
            {"tenant_id": "TEN902", "bed_id": "BED003"}
        )
    )

    assert result["error"] == "Warden KYC approval is required"


@pytest.mark.parametrize(
    "tenant_id, expected_error",
    [
        ("TEN999", "Tenant not found"),
        ("   ", "Tenant ID cannot be empty"),
        ("BAD-ID", "Invalid tenant_id format."),
    ],
)
def test_allocate_bed_missing_or_invalid_tenant(
    isolated_db, tenant_id, expected_error
):
    result = json.loads(
        pg_tools.allocate_bed.invoke(
            {"tenant_id": tenant_id, "bed_id": "BED003"}
        )
    )

    assert result["error"] == expected_error
    assert _fetch_scalar(
        isolated_db, "SELECT status FROM beds WHERE bed_id = 'BED003'"
    ) == "VACANT"


@pytest.mark.parametrize(
    "bed_id, expected_error",
    [
        ("BED999", "Bed not found"),
        ("   ", "Bed ID cannot be empty"),
        ("BAD-BED", "Invalid bed_id format."),
    ],
)
def test_allocate_bed_missing_or_invalid_bed(
    isolated_db, bed_id, expected_error
):
    result = json.loads(
        pg_tools.allocate_bed.invoke(
            {"tenant_id": "TEN900", "bed_id": bed_id}
        )
    )

    assert result["error"] == expected_error
    assert _fetch_scalar(
        isolated_db,
        "SELECT onboarding_status FROM tenants WHERE tenant_id = 'TEN900'",
    ) == "KYC_APPROVED"


def test_allocate_bed_occupied_bed_rejected(isolated_db):
    result = json.loads(
        pg_tools.allocate_bed.invoke(
            {"tenant_id": "TEN900", "bed_id": "BED001"}
        )
    )

    assert "already allocated" in result["error"].lower()
    assert _fetch_scalar(
        isolated_db,
        "SELECT onboarding_status FROM tenants WHERE tenant_id = 'TEN900'",
    ) == "KYC_APPROVED"


def test_allocate_bed_maintenance_bed_rejected(isolated_db):
    with closing(sqlite3.connect(isolated_db)) as connection, connection:
        connection.execute(
            "UPDATE beds SET status = 'MAINTENANCE' WHERE bed_id = 'BED003'"
        )

    result = json.loads(
        pg_tools.allocate_bed.invoke(
            {"tenant_id": "TEN900", "bed_id": "BED003"}
        )
    )

    assert result["error"] == "Bed is not vacant"
    assert result["bed_status"] == "MAINTENANCE"


def test_allocate_bed_property_mismatch_rejected(isolated_db):
    # TEN900 is in PG001; BED012 is a vacant bed in PG002.
    result = json.loads(
        pg_tools.allocate_bed.invoke(
            {"tenant_id": "TEN900", "bed_id": "BED012"}
        )
    )

    assert result["error"] == "Bed does not belong to the tenant's property"
    assert result["tenant_property_id"] == "PG001"
    assert result["bed_property_id"] == "PG002"
    assert _fetch_scalar(
        isolated_db, "SELECT status FROM beds WHERE bed_id = 'BED012'"
    ) == "VACANT"


def test_allocate_bed_duplicate_tenant_allocation_rejected(isolated_db):
    first = json.loads(
        pg_tools.allocate_bed.invoke(
            {"tenant_id": "TEN900", "bed_id": "BED003"}
        )
    )
    assert first["allocation_status"] == "ALLOCATED"

    second = json.loads(
        pg_tools.allocate_bed.invoke(
            {"tenant_id": "TEN900", "bed_id": "BED003"}
        )
    )
    assert second["error"] == "Tenant already has an allocated bed"
    assert second["existing_bed_id"] == "BED003"


def test_allocate_bed_preexisting_agreement_blocks_duplicate(isolated_db):
    # TEN002 already has AGR001 -> BED011 in the CSV fixtures.
    result = json.loads(
        pg_tools.allocate_bed.invoke(
            {"tenant_id": "TEN002", "bed_id": "BED012"}
        )
    )

    assert result["error"] == "Tenant already has an allocated bed"
    assert result["existing_bed_id"] == "BED011"
    assert _fetch_scalar(
        isolated_db, "SELECT status FROM beds WHERE bed_id = 'BED012'"
    ) == "VACANT"


def test_allocate_bed_double_booking_prevented(isolated_db):
    _insert_approved_tenant(isolated_db, "TEN901", property_id="PG001")

    first = json.loads(
        pg_tools.allocate_bed.invoke(
            {"tenant_id": "TEN900", "bed_id": "BED003"}
        )
    )
    second = json.loads(
        pg_tools.allocate_bed.invoke(
            {"tenant_id": "TEN901", "bed_id": "BED003"}
        )
    )

    assert first["allocation_status"] == "ALLOCATED"
    assert "already allocated" in second["error"].lower()
    assert _fetch_scalar(
        isolated_db, "SELECT COUNT(*) FROM bed_allocations WHERE bed_id = 'BED003'"
    ) == 1
    assert _fetch_scalar(
        isolated_db,
        "SELECT onboarding_status FROM tenants WHERE tenant_id = 'TEN901'",
    ) == "KYC_APPROVED"


def test_allocate_bed_concurrent_race_allows_single_winner(isolated_db):
    tenant_ids = [f"TEN91{i}" for i in range(6)]
    for tenant_id in tenant_ids:
        _insert_approved_tenant(isolated_db, tenant_id, property_id="PG001")

    barrier = Barrier(len(tenant_ids))

    def attempt(tenant_id):
        barrier.wait()
        return json.loads(
            pg_tools.allocate_bed.invoke(
                {"tenant_id": tenant_id, "bed_id": "BED003"}
            )
        )

    with ThreadPoolExecutor(max_workers=len(tenant_ids)) as executor:
        results = list(executor.map(attempt, tenant_ids))

    successes = [r for r in results if r.get("allocation_status") == "ALLOCATED"]
    failures = [r for r in results if "error" in r]

    assert len(successes) == 1
    assert len(failures) == len(tenant_ids) - 1
    assert _fetch_scalar(
        isolated_db, "SELECT COUNT(*) FROM bed_allocations WHERE bed_id = 'BED003'"
    ) == 1
    assert _fetch_scalar(
        isolated_db, "SELECT COUNT(*) FROM tenants WHERE onboarding_status = 'BED_ALLOCATED'"
    ) == 1
    assert _fetch_scalar(
        isolated_db, "SELECT status FROM beds WHERE bed_id = 'BED003'"
    ) == "OCCUPIED"


def test_allocate_bed_rolls_back_on_transaction_failure(isolated_db):
    # Force an ABORT on the final INSERT into onboarding_events.
    with closing(sqlite3.connect(isolated_db)) as connection, connection:
        connection.execute(
            """
            CREATE TRIGGER fail_allocation_event
            BEFORE INSERT ON onboarding_events
            WHEN NEW.event_type = 'BED_ALLOCATED'
            BEGIN
                SELECT RAISE(ABORT, 'forced allocation failure');
            END
            """
        )

    result = json.loads(
        pg_tools.allocate_bed.invoke(
            {"tenant_id": "TEN900", "bed_id": "BED003"}
        )
    )

    assert "error" in result
    assert _fetch_scalar(
        isolated_db, "SELECT status FROM beds WHERE bed_id = 'BED003'"
    ) == "VACANT"
    assert _fetch_scalar(
        isolated_db,
        "SELECT onboarding_status FROM tenants WHERE tenant_id = 'TEN900'",
    ) == "KYC_APPROVED"
    assert _fetch_scalar(
        isolated_db, "SELECT COUNT(*) FROM bed_allocations"
    ) == 0
    assert _fetch_scalar(
        isolated_db,
        "SELECT COUNT(*) FROM onboarding_events "
        "WHERE tenant_id = 'TEN900' AND event_type = 'BED_ALLOCATED'",
    ) == 0


def test_allocate_bed_missing_database_fails_cleanly(tmp_path, monkeypatch):
    missing_db = tmp_path / "does_not_exist.db"
    monkeypatch.setattr(pg_tools, "DEFAULT_DB_PATH", missing_db)

    result = json.loads(
        pg_tools.allocate_bed.invoke(
            {"tenant_id": "TEN900", "bed_id": "BED003"}
        )
    )

    assert result["error"] == "Database allocation failed"
    assert not missing_db.exists()


def test_allocate_bed_rejects_llm_approval_flags():
    registry = {tool.name: tool for tool in TOOLS}

    for flag in ("approved", "kyc_approved", "warden_approved"):
        error = validate_tool_call(
            {
                "name": "allocate_bed",
                "args": {
                    "tenant_id": "TEN900",
                    "bed_id": "BED003",
                    flag: True,
                },
            },
            registry,
            "allocate bed TEN900 BED003",
        )
        assert error == "Unexpected tool arguments."


# ------------------------------------------------------------------
# Agent-level approval workflow tests
# ------------------------------------------------------------------

def test_agent_allocate_bed_approval_and_execution(api_client):
    client, db_path = api_client
    thread = "alloc-approve-thread"

    pending_resp = client.post(
        "/chat",
        json={"thread_id": thread, "message": "allocate bed TEN900 BED003"},
    )
    assert pending_resp.status_code == 200
    pending_body = pending_resp.json()
    pending = pending_body["pending_action"]

    assert pending["name"] == "allocate_bed"
    assert pending["args"] == {"tenant_id": "TEN900", "bed_id": "BED003"}
    assert pending_body["structured_response"]["status"] == "approval_required"
    assert pending_body["structured_response"]["intent"] == "bed_allocation"
    assert pending_body["structured_response"]["requires_approval"] is True

    # Nothing persisted before human approval.
    assert _fetch_scalar(
        db_path, "SELECT status FROM beds WHERE bed_id = 'BED003'"
    ) == "VACANT"
    assert _fetch_scalar(
        db_path, "SELECT COUNT(*) FROM bed_allocations"
    ) == 0

    # Wrong tool_call_id is rejected with 409.
    wrong = client.post(
        "/approve",
        json={
            "thread_id": thread,
            "approve": True,
            "tool_call_id": "call_wrong",
        },
    )
    assert wrong.status_code == 409

    # Explicit human approval executes atomically.
    approved = client.post(
        "/approve",
        json={
            "thread_id": thread,
            "approve": True,
            "tool_call_id": pending["id"],
        },
    )
    assert approved.status_code == 200
    body = approved.json()
    structured = body["structured_response"]

    assert body["pending_action"] is None
    assert structured["status"] == "completed"
    assert structured["intent"] == "bed_allocation"
    assert structured["tools_used"] == ["allocate_bed"]
    assert structured["tenant_id"] == "TEN900"
    assert "rental agreement" in structured["next_action"].lower()

    assert _fetch_scalar(
        db_path, "SELECT status FROM beds WHERE bed_id = 'BED003'"
    ) == "OCCUPIED"
    assert _fetch_scalar(
        db_path,
        "SELECT onboarding_status FROM tenants WHERE tenant_id = 'TEN900'",
    ) == "BED_ALLOCATED"


def test_agent_allocate_bed_rejection_leaves_db_unchanged(api_client):
    client, db_path = api_client
    thread = "alloc-reject-thread"

    pending = client.post(
        "/chat",
        json={"thread_id": thread, "message": "allocate bed TEN900 BED003"},
    ).json()["pending_action"]

    rejected = client.post(
        "/approve",
        json={
            "thread_id": thread,
            "approve": False,
            "tool_call_id": pending["id"],
        },
    )
    assert rejected.status_code == 200
    assert rejected.json()["structured_response"]["status"] == "cancelled"
    assert _fetch_scalar(
        db_path, "SELECT status FROM beds WHERE bed_id = 'BED003'"
    ) == "VACANT"
    assert _fetch_scalar(
        db_path,
        "SELECT onboarding_status FROM tenants WHERE tenant_id = 'TEN900'",
    ) == "KYC_APPROVED"
    assert _fetch_scalar(
        db_path, "SELECT COUNT(*) FROM bed_allocations"
    ) == 0


def test_agent_unsolicited_approval_cannot_allocate_bed(isolated_db):
    graph = build_graph(OfflineLLM())
    config = {"configurable": {"thread_id": "alloc-unsolicited"}}

    state = graph.invoke(
        {
            "messages": [HumanMessage(content="allocate bed TEN900 BED003")],
            "approved": True,
        },
        config,
    )

    assert state["pending_action"]["name"] == "allocate_bed"
    assert state["approved"] is False
    assert _fetch_scalar(
        isolated_db, "SELECT status FROM beds WHERE bed_id = 'BED003'"
    ) == "VACANT"


# ------------------------------------------------------------------
# Downstream agreement, payment, and scheduling continuity tests
# ------------------------------------------------------------------

def test_post_allocation_agreement_payment_and_move_in_intact(isolated_db):
    alloc = json.loads(
        pg_tools.allocate_bed.invoke(
            {"tenant_id": "TEN900", "bed_id": "BED003"}
        )
    )
    assert alloc["onboarding_status"] == "BED_ALLOCATED"

    # Without an approved agreement or paid token advance, move-in is blocked.
    pre_elig = json.loads(
        calendar_tools.check_move_in_eligibility.invoke({"tenant_id": "TEN900"})
    )
    assert pre_elig["eligible"] is False
    assert pre_elig["checks"]["kyc_approved"] is True
    assert pre_elig["checks"]["warden_approved"] is True
    assert "agreement_approved" in pre_elig["missing_requirements"]
    assert "token_advance_paid" in pre_elig["missing_requirements"]

    # Insert approved agreement and verify draft generation works.
    start = date.today().isoformat()
    end = (date.today() + timedelta(days=365)).isoformat()
    with closing(sqlite3.connect(isolated_db)) as connection, connection:
        connection.execute(
            """
            INSERT INTO agreements (
                agreement_id, tenant_id, bed_id, start_date, end_date,
                monthly_rent, agreement_file_path,
                police_verification_file_path, owner_approval_status,
                agreement_status, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "AGR900",
                "TEN900",
                "BED003",
                start,
                end,
                "6500",
                "synthetic/agreements/TEN900.pdf",
                "synthetic/police_verification/TEN900.pdf",
                "APPROVED",
                "ACTIVE",
                "2026-12-29T00:00:00",
            ),
        )

    agreement_draft = json.loads(
        document_tools.generate_agreement.invoke({"tenant_id": "TEN900"})
    )
    assert agreement_draft["document_type"] == "RENTAL_AGREEMENT"
    assert agreement_draft["bed_id"] == "BED003"
    assert agreement_draft["simulated"] is True

    # Before payment, move-in is still blocked.
    unpaid_elig = json.loads(
        calendar_tools.check_move_in_eligibility.invoke({"tenant_id": "TEN900"})
    )
    assert unpaid_elig["eligible"] is False
    assert unpaid_elig["missing_requirements"] == ["token_advance_paid"]

    # After confirmed token advance payment, move-in becomes eligible.
    with closing(sqlite3.connect(isolated_db)) as connection, connection:
        connection.execute(
            """
            INSERT INTO payments (
                payment_id, tenant_id, agreement_id, payment_type,
                amount, payment_status, payment_gateway,
                gateway_reference, created_at, paid_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "PAY900",
                "TEN900",
                "AGR900",
                "TOKEN_ADVANCE",
                "2000",
                "SUCCESS",
                "RAZORPAY",
                "SIM_PAY900",
                "2026-12-29T00:00:00",
                "2026-12-29T00:05:00",
            ),
        )

    elig = json.loads(
        calendar_tools.check_move_in_eligibility.invoke({"tenant_id": "TEN900"})
    )
    assert elig["eligible"] is True

    move_in_date = (date.today() + timedelta(days=5)).isoformat()
    sched = json.loads(
        calendar_tools.schedule_move_in.invoke(
            {"tenant_id": "TEN900", "move_in_date": move_in_date}
        )
    )
    assert sched["calendar_status"] == "SIMULATED"
    assert sched["bed_id"] == "BED003"
    assert sched["move_in_date"] == move_in_date


def test_generate_agreement_rejects_conflicting_allocated_bed(isolated_db):
    alloc = json.loads(
        pg_tools.allocate_bed.invoke(
            {"tenant_id": "TEN900", "bed_id": "BED003"}
        )
    )
    assert alloc["allocation_status"] == "ALLOCATED"

    start = date.today().isoformat()
    end = (date.today() + timedelta(days=365)).isoformat()
    with closing(sqlite3.connect(isolated_db)) as connection, connection:
        connection.execute(
            """
            INSERT INTO agreements (
                agreement_id, tenant_id, bed_id, start_date, end_date,
                monthly_rent, agreement_file_path,
                police_verification_file_path, owner_approval_status,
                agreement_status, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "AGR900_BAD",
                "TEN900",
                "BED004",
                start,
                end,
                "12500",
                "synthetic/agreements/TEN900.pdf",
                "synthetic/police_verification/TEN900.pdf",
                "APPROVED",
                "ACTIVE",
                "2026-12-29T00:00:00",
            ),
        )

    result = json.loads(
        document_tools.generate_agreement.invoke({"tenant_id": "TEN900"})
    )
    assert "conflicts with the persisted allocated bed" in result["error"]
    assert result["allocated_bed_id"] == "BED003"
    assert result["agreement_bed_id"] == "BED004"


def test_generate_agreement_rejects_bed_allocated_to_other_tenant(isolated_db):
    _insert_approved_tenant(isolated_db, "TEN901", property_id="PG001")
    alloc = json.loads(
        pg_tools.allocate_bed.invoke(
            {"tenant_id": "TEN900", "bed_id": "BED003"}
        )
    )
    assert alloc["allocation_status"] == "ALLOCATED"

    start = date.today().isoformat()
    end = (date.today() + timedelta(days=365)).isoformat()
    with closing(sqlite3.connect(isolated_db)) as connection, connection:
        connection.execute(
            """
            INSERT INTO agreements (
                agreement_id, tenant_id, bed_id, start_date, end_date,
                monthly_rent, agreement_file_path,
                police_verification_file_path, owner_approval_status,
                agreement_status, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "AGR901_BAD",
                "TEN901",
                "BED003",
                start,
                end,
                "6500",
                "synthetic/agreements/TEN901.pdf",
                "synthetic/police_verification/TEN901.pdf",
                "APPROVED",
                "ACTIVE",
                "2026-12-29T00:00:00",
            ),
        )

    result = json.loads(
        document_tools.generate_agreement.invoke({"tenant_id": "TEN901"})
    )
    assert result["error"] == "Agreement bed is allocated to another tenant"
    assert result["agreement_bed_id"] == "BED003"


def test_full_agent_onboarding_sequence_after_kyc(api_client):
    client, db_path = api_client
    thread = "full-e2e-sequence"

    def approve_pending(message, expected_tool):
        pending = client.post(
            "/chat",
            json={"thread_id": thread, "message": message},
        )
        assert pending.status_code == 200
        pending_action = pending.json()["pending_action"]
        assert pending_action["name"] == expected_tool
        done = client.post(
            "/approve",
            json={
                "thread_id": thread,
                "approve": True,
                "tool_call_id": pending_action["id"],
            },
        )
        assert done.status_code == 200
        return done.json()

    # 1. Automated KYC validation (does not grant approval).
    kyc = client.post(
        "/chat",
        json={"thread_id": thread, "message": "validate KYC TEN900"},
    )
    assert kyc.status_code == 200
    assert kyc.json()["structured_response"]["status"] == "completed"
    assert '"kyc_approved": false' in kyc.json()["reply"]

    # 2. Bed allocation after persisted warden KYC approval.
    alloc_resp = approve_pending("allocate bed TEN900 BED003", "allocate_bed")
    assert alloc_resp["structured_response"]["status"] == "completed"
    assert '"onboarding_status": "BED_ALLOCATED"' in alloc_resp["reply"]

    # 3. Agreement draft uses the persisted allocated bed.
    start = date.today().isoformat()
    end = (date.today() + timedelta(days=365)).isoformat()
    with closing(sqlite3.connect(db_path)) as connection, connection:
        connection.execute(
            """
            INSERT INTO agreements (
                agreement_id, tenant_id, bed_id, start_date, end_date,
                monthly_rent, agreement_file_path,
                police_verification_file_path, owner_approval_status,
                agreement_status, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "AGR900",
                "TEN900",
                "BED003",
                start,
                end,
                "6500",
                "synthetic/agreements/TEN900.pdf",
                "synthetic/police_verification/TEN900.pdf",
                "APPROVED",
                "ACTIVE",
                "2026-12-29T00:00:00",
            ),
        )

    agr_resp = approve_pending("generate agreement TEN900", "generate_agreement")
    assert agr_resp["structured_response"]["status"] == "completed"
    assert '"bed_id": "BED003"' in agr_resp["reply"]

    # 4. Demo token advance payment request and status check after BED_ALLOCATED.
    pay_resp = approve_pending(
        "collect token advance TEN900 2000", "collect_token_advance"
    )
    assert pay_resp["structured_response"]["status"] == "completed"
    assert '"payment_status": "PENDING"' in pay_resp["reply"]

    with closing(sqlite3.connect(db_path)) as connection, connection:
        connection.execute(
            """
            INSERT INTO payments (
                payment_id, tenant_id, agreement_id, payment_type,
                amount, payment_status, payment_gateway,
                gateway_reference, created_at, paid_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "PAY900",
                "TEN900",
                "AGR900",
                "TOKEN_ADVANCE",
                "2000",
                "SUCCESS",
                "RAZORPAY",
                "SIM_PAY900",
                "2026-12-29T00:00:00",
                "2026-12-29T00:05:00",
            ),
        )

    status_resp = client.post(
        "/chat",
        json={"thread_id": thread, "message": "check payment status PAY900"},
    )
    assert status_resp.status_code == 200
    assert '"payment_status": "SUCCESS"' in status_resp.json()["reply"]

    # 5. Move-in eligibility and scheduling.
    move_in_date = (date.today() + timedelta(days=5)).isoformat()
    elig_resp = client.post(
        "/chat",
        json={"thread_id": thread, "message": "check move-in eligibility TEN900"},
    )
    assert elig_resp.status_code == 200
    assert '"eligible": true' in elig_resp.json()["reply"]

    sched_resp = approve_pending(
        f"schedule move-in TEN900 {move_in_date}", "schedule_move_in"
    )
    assert sched_resp["structured_response"]["status"] == "completed"
    assert '"calendar_status": "SIMULATED"' in sched_resp["reply"]
    assert '"bed_id": "BED003"' in sched_resp["reply"]
