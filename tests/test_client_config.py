"""Day 17 client configuration and swap tests."""

import json
import sqlite3
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

import app.api as api_module
from app.config import (
    CLIENT_CONFIG_ENV,
    MANDATORY_APPROVAL_TOOLS,
    ClientConfigError,
    clear_config_cache,
    format_client_prompt_context,
    get_client_config,
    load_client_config,
    validate_client_database_isolation,
)
from app.graph import build_graph
from app.llm import OfflineLLM
from app.tools import (
    calendar_tools,
    document_tools,
    messaging_tools,
    payment_tools,
    pg_tools,
    retrieval_tools,
)
from app.tools.database import initialize_database

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_YAML = ROOT / "config" / "client.yaml"
SECOND_YAML = ROOT / "config" / "client_second.yaml"


@pytest.fixture(autouse=True)
def reset_config_env(monkeypatch):
    """Guarantee clean config env and cache before and after every test."""
    monkeypatch.delenv(CLIENT_CONFIG_ENV, raising=False)
    clear_config_cache()
    yield
    clear_config_cache()


def _create_isolated_tenant_db(
    db_path: Path,
    tenant_id: str,
    dob: str,
    doc_types: list[str],
    property_id: str = "PG001",
    onboarding_status: str = "KYC_APPROVED",
    warden_decision: str = "APPROVED",
):
    """Initialize an isolated synthetic SQLite DB with one custom tenant."""
    initialize_database(db_path)
    full_name = f"Synthetic Tenant {tenant_id}"
    with closing(sqlite3.connect(db_path)) as conn, conn:
        conn.execute(
            """
            INSERT INTO tenants (
                tenant_id, full_name, date_of_birth, gender,
                phone_number, email, occupation, institution_or_company,
                property_id, onboarding_status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                tenant_id,
                full_name,
                dob,
                "Other",
                "9000008000",
                f"{tenant_id.lower()}@example.test",
                "Professional",
                "Synthetic Org",
                property_id,
                onboarding_status,
                "2026-12-29T00:00:00",
            ),
        )
        conn.execute(
            """
            INSERT INTO guardians VALUES (?, ?, ?, ?, ?, ?)
            """,
            (f"GUA_{tenant_id}", tenant_id, "Synthetic Guardian", "Parent", "9000008001", "Addr"),
        )
        conn.execute(
            """
            INSERT INTO kyc_reviews VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                f"KYC_{tenant_id}",
                tenant_id,
                "COMPLETE",
                "MATCH",
                "PASS",
                "Synthetic review.",
                "0",
                warden_decision,
                "Warden_Test" if warden_decision != "PENDING" else "",
                "2026-12-29T00:00:00" if warden_decision != "PENDING" else "",
            ),
        )
        for idx, doc_type in enumerate(doc_types, start=1):
            masked = "XXXX-XXXX-8000" if doc_type == "AADHAAR" else ""
            conn.execute(
                """
                INSERT INTO documents VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    f"DOC_{tenant_id}_{idx}",
                    tenant_id,
                    doc_type,
                    f"synthetic/{tenant_id}/{doc_type.lower()}.png",
                    "SUBMITTED",
                    full_name,
                    dob,
                    masked,
                    "SUCCESS",
                    "2026-12-29T00:00:00",
                ),
            )


def _point_db(monkeypatch, db_path: Path):
    for module in (pg_tools, document_tools, payment_tools, calendar_tools):
        monkeypatch.setattr(module, "DEFAULT_DB_PATH", db_path)


def _make_client(monkeypatch):
    graph = build_graph(OfflineLLM())
    monkeypatch.setattr(api_module, "graph", graph)
    return TestClient(api_module.app)


# ------------------------------------------------------------------
# Loading & validation tests
# ------------------------------------------------------------------

def test_default_client_config_loads():
    cfg = get_client_config()
    assert cfg.client.client_id == "pg02-sunrise"
    assert cfg.client.display_name == "Sunrise PG Homes"
    assert cfg.kyc.minimum_age == 18
    assert cfg.kyc.required_documents == ["AADHAAR", "PHOTO", "COLLEGE_ID"]
    assert cfg.payments.min_token_advance == 1
    assert cfg.payments.max_token_advance == 1_000_000
    assert cfg.scheduling.max_advance_days == 730
    assert cfg.knowledge_base.directory == "knowledge_base"
    assert MANDATORY_APPROVAL_TOOLS.issubset(cfg.security.needs_approval)


def test_second_client_config_loads_via_env(monkeypatch):
    monkeypatch.setenv(CLIENT_CONFIG_ENV, str(SECOND_YAML))
    cfg = get_client_config()
    assert cfg.client.client_id == "harborview-coliving"
    assert cfg.client.display_name == "HarborView Co-Living"
    assert cfg.client.city == "Bengaluru"
    assert cfg.kyc.minimum_age == 21
    assert cfg.kyc.required_documents == ["AADHAAR", "PHOTO", "OFFICE_ID"]
    assert cfg.kyc.max_retries == 2
    assert cfg.payments.min_token_advance == 5000
    assert cfg.payments.max_token_advance == 50000
    assert cfg.scheduling.max_advance_days == 30
    assert cfg.knowledge_base.directory == "knowledge_base_second"
    assert cfg.knowledge_base.top_k == 2
    assert MANDATORY_APPROVAL_TOOLS.issubset(cfg.security.needs_approval)


def test_missing_explicit_config_fails_loudly(tmp_path, monkeypatch):
    missing = tmp_path / "does_not_exist.yaml"
    monkeypatch.setenv(CLIENT_CONFIG_ENV, str(missing))
    with pytest.raises(ClientConfigError, match="not found"):
        get_client_config()


def test_directory_as_config_fails(tmp_path):
    with pytest.raises(ClientConfigError, match="not a file"):
        load_client_config(tmp_path)


def test_malformed_yaml_fails(tmp_path):
    bad = tmp_path / "bad.yaml"
    bad.write_text("client:\n  display_name: [unterminated\n", encoding="utf-8")
    with pytest.raises(ClientConfigError, match="Malformed YAML"):
        load_client_config(bad)


def test_empty_yaml_fails(tmp_path):
    empty = tmp_path / "empty.yaml"
    empty.write_text("", encoding="utf-8")
    with pytest.raises(ClientConfigError, match="non-empty YAML mapping"):
        load_client_config(empty)


def _write_override(tmp_path: Path, mutate) -> Path:
    data = yaml.safe_load(DEFAULT_YAML.read_text(encoding="utf-8"))
    mutate(data)
    target = tmp_path / "override.yaml"
    target.write_text(yaml.safe_dump(data), encoding="utf-8")
    return target


@pytest.mark.parametrize(
    "mutator, match",
    [
        (lambda d: d.update({"unknown_field": True}), "Invalid client configuration"),
        (lambda d: d["client"].update({"api_key": "dummy"}), "Secret-like key"),
        (lambda d: d["kyc"].update({"minimum_age": 16}), "Invalid client configuration"),
        (lambda d: d["kyc"].update({"required_documents": ["PHOTO", "COLLEGE_ID"]}), "Mandatory identity documents"),
        (lambda d: d["kyc"].update({"required_documents": ["AADHAAR", "PHOTO", "PASSPORT"]}), "Unsupported document types"),
        (lambda d: d["payments"].update({"currency": "USD"}), "Only 'INR'"),
        (lambda d: d["payments"].update({"min_token_advance": 9000, "max_token_advance": 5000}), "min_token_advance"),
        (lambda d: d["scheduling"].update({"max_advance_days": 0}), "Invalid client configuration"),
        (lambda d: d["agreement"].update({"require_owner_review": False}), "cannot be disabled"),
        (lambda d: d["security"].update({"needs_approval": ["send_message"]}), "cannot be disabled"),
        (lambda d: d["support"].update({"contact_hours": "9am-5pm"}), "HH:MM-HH:MM"),
        (lambda d: d["support"].update({"email": "not-an-email"}), "email"),
        (lambda d: d["knowledge_base"].update({"directory": "../outside"}), "traverse upwards"),
        (lambda d: d["knowledge_base"].update({"directory": "nonexistent_kb_dir"}), "does not exist"),
    ],
)
def test_invalid_or_unsafe_configs_rejected(tmp_path, mutator, match):
    bad_path = _write_override(tmp_path, mutator)
    with pytest.raises(ClientConfigError, match=match):
        load_client_config(bad_path)


# ------------------------------------------------------------------
# Behavioral swap & isolation tests
# ------------------------------------------------------------------

def test_client_swap_behavioral_differences_and_rollback(tmp_path, monkeypatch):
    # Age 19 tenant with AADHAAR + PHOTO + COLLEGE_ID.
    dob_19 = (date.today() - timedelta(days=19 * 365 + 10)).isoformat()
    db_one = tmp_path / "client_one.db"
    db_two = tmp_path / "client_two.db"
    _create_isolated_tenant_db(db_one, "TEN801", dob_19, ["AADHAAR", "PHOTO", "COLLEGE_ID"])
    _create_isolated_tenant_db(db_two, "TEN802", dob_19, ["AADHAAR", "PHOTO", "OFFICE_ID"])

    # --- Client 1 (default: Sunrise PG Homes) ---
    _point_db(monkeypatch, db_one)
    with _make_client(monkeypatch) as client:
        profile_1 = client.get("/client").json()
        assert profile_1["client_id"] == "pg02-sunrise"
        assert profile_1["display_name"] == "Sunrise PG Homes"

        hello_1 = client.post("/chat", json={"thread_id": "swap-1", "message": "hello"}).json()
        assert "Sunrise PG Homes" in hello_1["reply"]
        assert "look up" in hello_1["reply"]

        kyc_1 = json.loads(document_tools.validate_kyc_fields.invoke({"tenant_id": "TEN801"}))
        assert kyc_1["validation_status"] == "PASSED"
        assert kyc_1["minimum_age"] == 18

        req_1 = json.loads(messaging_tools.request_documents.invoke({"tenant_id": "TEN801"}))
        assert "College ID" in req_1["required_documents"]
        assert req_1["client_id"] == "pg02-sunrise"

        pay_1 = json.loads(payment_tools.collect_token_advance.invoke({"tenant_id": "TEN801", "amount": 2000}))
        assert pay_1["payment_status"] == "PENDING"
        assert pay_1["amount"] == 2000

        rag_1 = json.loads(retrieval_tools.search_documents.invoke({"query": "KYC required documents"}))
        assert rag_1["documents"][0]["source"] == "kyc_policy.md"
        assert "College ID" in rag_1["documents"][0]["content"]

    # --- Swap to Client 2 (HarborView Co-Living) ---
    monkeypatch.setenv(CLIENT_CONFIG_ENV, str(SECOND_YAML))
    clear_config_cache()
    _point_db(monkeypatch, db_two)

    with _make_client(monkeypatch) as client:
        profile_2 = client.get("/client").json()
        assert profile_2["client_id"] == "harborview-coliving"
        assert profile_2["display_name"] == "HarborView Co-Living"
        assert profile_2["city"] == "Bengaluru"

        hello_2 = client.post("/chat", json={"thread_id": "swap-2", "message": "hello"}).json()
        assert "HarborView Co-Living" in hello_2["reply"]
        assert "Bengaluru" in hello_2["reply"]

        # Data isolation: TEN801 from Client 1 DB is absent in Client 2 DB.
        isolated = json.loads(pg_tools.lookup_tenant.invoke({"tenant_id": "TEN801"}))
        assert isolated == {"message": "Record not found"}

        # Age 19 fails Client 2 minimum age 21.
        kyc_2 = json.loads(document_tools.validate_kyc_fields.invoke({"tenant_id": "TEN802"}))
        assert kyc_2["validation_status"] == "REVIEW_REQUIRED"
        assert kyc_2["minimum_age"] == 21
        assert kyc_2["checks"]["age_valid"] is False
        assert kyc_2["max_retries"] == 2
        assert kyc_2["kyc_approved"] is False

        # Required docs reflect OFFICE_ID instead of COLLEGE_ID.
        req_2 = json.loads(messaging_tools.request_documents.invoke({"tenant_id": "TEN802"}))
        assert "Office ID" in req_2["required_documents"]
        assert "College ID" not in req_2["required_documents"]
        assert req_2["client_id"] == "harborview-coliving"

        # Payment bounds enforced: 2000 too low, 60000 too high, 10000 valid.
        pay_low = json.loads(payment_tools.collect_token_advance.invoke({"tenant_id": "TEN802", "amount": 2000}))
        assert "at least 5000" in pay_low["error"]
        pay_high = json.loads(payment_tools.collect_token_advance.invoke({"tenant_id": "TEN802", "amount": 60000}))
        assert "cannot exceed 50000" in pay_high["error"]
        pay_ok = json.loads(payment_tools.collect_token_advance.invoke({"tenant_id": "TEN802", "amount": 10000}))
        assert pay_ok["payment_status"] == "PENDING"
        assert pay_ok["amount"] == 10000

        # Scheduling advance window enforced: 45 days rejected (> 30).
        too_far = (date.today() + timedelta(days=45)).isoformat()
        sched_err = json.loads(calendar_tools.schedule_move_in.invoke({"tenant_id": "TEN802", "move_in_date": too_far}))
        assert "maximum advance booking window (30 days)" in sched_err["error"]

        # Client-specific knowledge base retrieval.
        rag_2 = json.loads(retrieval_tools.search_documents.invoke({"query": "KYC required documents"}))
        assert rag_2["documents"][0]["source"] == "harborview_kyc_policy.md"
        assert "Office ID" in rag_2["documents"][0]["content"]
        assert len(rag_2["documents"]) <= 2

        # Mandatory human approval and KYC gating remain enforced for Client 2.
        unapproved = json.loads(pg_tools.allocate_bed.invoke({"tenant_id": "TEN001", "bed_id": "BED003"}))
        assert unapproved["error"] == "Warden KYC approval is required"

        pending_alloc = client.post(
            "/chat",
            json={"thread_id": "swap-2-alloc", "message": "allocate bed TEN802 BED003"},
        ).json()
        assert pending_alloc["structured_response"]["status"] == "approval_required"
        assert pending_alloc["pending_action"]["name"] == "allocate_bed"

        # Prompt context reflects active client.
        prompt_ctx = format_client_prompt_context()
        assert "HarborView Co-Living" in prompt_ctx
        assert "OFFICE_ID" in prompt_ctx

    # --- Switch back to default client and confirm original behavior restored ---
    monkeypatch.delenv(CLIENT_CONFIG_ENV, raising=False)
    clear_config_cache()
    _point_db(monkeypatch, db_one)

    restored_cfg = get_client_config()
    assert restored_cfg.client.client_id == "pg02-sunrise"
    restored_pay = json.loads(payment_tools.collect_token_advance.invoke({"tenant_id": "TEN801", "amount": 2000}))
    assert restored_pay["payment_status"] == "PENDING"
    restored_rag = json.loads(retrieval_tools.search_documents.invoke({"query": "KYC required documents"}))
    assert restored_rag["documents"][0]["source"] == "kyc_policy.md"


def test_second_client_existing_onboarding_tools_work(tmp_path, monkeypatch):
    monkeypatch.setenv(CLIENT_CONFIG_ENV, str(SECOND_YAML))
    clear_config_cache()

    dob_25 = (date.today() - timedelta(days=25 * 365)).isoformat()
    db_path = tmp_path / "client_two_e2e.db"
    _create_isolated_tenant_db(db_path, "TEN810", dob_25, ["AADHAAR", "PHOTO", "OFFICE_ID"])
    _point_db(monkeypatch, db_path)

    kyc = json.loads(document_tools.validate_kyc_fields.invoke({"tenant_id": "TEN810"}))
    assert kyc["validation_status"] == "PASSED"
    assert kyc["checks"]["age_valid"] is True

    alloc = json.loads(pg_tools.allocate_bed.invoke({"tenant_id": "TEN810", "bed_id": "BED003"}))
    assert alloc["allocation_status"] == "ALLOCATED"
    assert alloc["onboarding_status"] == "BED_ALLOCATED"

    start = date.today().isoformat()
    end = (date.today() + timedelta(days=365)).isoformat()
    with closing(sqlite3.connect(db_path)) as conn, conn:
        conn.execute(
            """
            INSERT INTO agreements VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            ("AGR810", "TEN810", "BED003", start, end, "6500", "syn/a.pdf", "syn/p.pdf", "APPROVED", "ACTIVE", "2026-12-29T00:00:00"),
        )
        conn.execute(
            """
            INSERT INTO payments VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            ("PAY810", "TEN810", "AGR810", "TOKEN_ADVANCE", "10000", "SUCCESS", "RAZORPAY", "SIM_810", "2026-12-29T00:00:00", "2026-12-29T00:05:00"),
        )

    agr = json.loads(document_tools.generate_agreement.invoke({"tenant_id": "TEN810"}))
    assert agr["bed_id"] == "BED003"
    assert agr["currency"] == "INR"

    soon = (date.today() + timedelta(days=10)).isoformat()
    sched = json.loads(calendar_tools.schedule_move_in.invoke({"tenant_id": "TEN810", "move_in_date": soon}))
    assert sched["calendar_status"] == "SIMULATED"
    assert sched["bed_id"] == "BED003"


def test_non_default_client_requires_isolated_db_path(tmp_path, monkeypatch):
    monkeypatch.setenv(CLIENT_CONFIG_ENV, str(SECOND_YAML))

    # Missing PG02_DB_PATH rejected.
    monkeypatch.delenv("PG02_DB_PATH", raising=False)
    with pytest.raises(ClientConfigError, match="explicit PG02_DB_PATH"):
        validate_client_database_isolation()

    # Pointing to default DB path rejected.
    default_db = ROOT / "data" / "pg_onboarding.db"
    monkeypatch.setenv("PG02_DB_PATH", str(default_db))
    with pytest.raises(ClientConfigError, match="cannot share the default database"):
        validate_client_database_isolation()

    # Dedicated DB path accepted.
    isolated = tmp_path / "harborview.db"
    monkeypatch.setenv("PG02_DB_PATH", str(isolated))
    validate_client_database_isolation()


def test_default_client_allows_default_db_path(monkeypatch):
    monkeypatch.delenv(CLIENT_CONFIG_ENV, raising=False)
    monkeypatch.setenv("PG02_DB_PATH", "/app/storage/pg_onboarding.db")
    validate_client_database_isolation()


def test_second_client_kb_not_stale_after_swap(monkeypatch):
    default_rag = json.loads(retrieval_tools.search_documents.invoke({"query": "KYC required documents"}))
    assert default_rag["documents"][0]["source"] == "kyc_policy.md"

    monkeypatch.setenv(CLIENT_CONFIG_ENV, str(SECOND_YAML))
    second_rag = json.loads(retrieval_tools.search_documents.invoke({"query": "KYC required documents"}))
    assert second_rag["documents"][0]["source"] == "harborview_kyc_policy.md"
