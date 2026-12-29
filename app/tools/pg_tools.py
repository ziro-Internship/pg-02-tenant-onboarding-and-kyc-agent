
import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from langchain_core.tools import tool

from app.guardrails import validate_identifier
from app.tools.database import (
    DEFAULT_DB_PATH,
    TABLES,
    ensure_bed_allocations_table,
)


def _fetch_one(table: str, column: str, value: str) -> str:
    """Fetch one record using an approved table and column."""
    if table not in TABLES:
        return json.dumps({"error": "Unsupported table"})

    if not value.strip():
        return json.dumps({"error": "Search value cannot be empty"})

    try:
        with closing(sqlite3.connect(DEFAULT_DB_PATH)) as connection, connection:
            connection.row_factory = sqlite3.Row

            result = connection.execute(
                f'SELECT * FROM "{table}" WHERE "{column}" = ? LIMIT 1',
                (value.strip(),),
            ).fetchone()

        if result is None:
            return json.dumps({"message": "Record not found"})

        return json.dumps(dict(result), ensure_ascii=False)

    except sqlite3.Error:
        return json.dumps({"error": "Database lookup failed"})


@tool
def lookup_tenant(tenant_id: str) -> str:
    """Look up a tenant using their tenant ID."""
    return _fetch_one("tenants", "tenant_id", tenant_id)


@tool
def lookup_property(property_id: str) -> str:
    """Look up a PG property using its property ID."""
    return _fetch_one("properties", "property_id", property_id)


@tool
def lookup_bed(bed_id: str) -> str:
    """Look up a bed using its bed ID."""
    return _fetch_one("beds", "bed_id", bed_id)


SEARCH_CONFIG = {
    "tenants": ["tenant_id", "full_name", "occupation", "institution_or_company", "onboarding_status"],
    "properties": ["property_id", "property_name", "city"],
    "beds": ["bed_id", "property_id", "room_number", "status"],
    "kyc_reviews": ["review_id", "tenant_id", "completeness_status", "name_match_status", "age_validation_status", "warden_decision"],
    "agreements": ["agreement_id", "tenant_id", "agreement_status", "owner_approval_status"],
    "payments": ["payment_id", "tenant_id", "payment_type", "payment_status"],
}


@tool
def search_records(table: str, query: str) -> str:
    """Search approved PG database tables. Returns at most five matching records."""
    if table not in SEARCH_CONFIG:
        return json.dumps({
            "error": "Unsupported table",
            "allowed_tables": list(SEARCH_CONFIG),
        })

    if not query.strip():
        return json.dumps({"error": "Search query cannot be empty"})

    columns = SEARCH_CONFIG[table]
    conditions = " OR ".join(
        f'LOWER(COALESCE("{column}", "")) LIKE ?'
        for column in columns
    )
    parameters = [f"%{query.strip().lower()}%"] * len(columns)

    try:
        with closing(sqlite3.connect(DEFAULT_DB_PATH)) as connection, connection:
            connection.row_factory = sqlite3.Row

            results = connection.execute(
                f'SELECT * FROM "{table}" WHERE {conditions} LIMIT 5',
                parameters,
            ).fetchall()

        # Remove direct contact details from search results.
        sensitive_fields = {"phone_number", "email", "contact_number"}

        records = [
            {
                key: value
                for key, value in dict(row).items()
                if key not in sensitive_fields
            }
            for row in results
        ]

        return json.dumps(records, ensure_ascii=False)

    except sqlite3.Error:
        return json.dumps({"error": "Database search failed"})


@tool
def allocate_bed(tenant_id: str, bed_id: str) -> str:
    """Atomically allocate a vacant bed to a KYC-approved tenant.

    Requires persisted warden KYC approval and enforces property matching,
    vacancy checks, duplicate-allocation prevention, and atomic rollback.
    """
    tenant_id = tenant_id.strip()
    bed_id = bed_id.strip()

    if not tenant_id:
        return json.dumps({"error": "Tenant ID cannot be empty"})

    if not bed_id:
        return json.dumps({"error": "Bed ID cannot be empty"})

    error = validate_identifier("tenant_id", tenant_id)
    if error:
        return json.dumps({"error": error})

    error = validate_identifier("bed_id", bed_id)
    if error:
        return json.dumps({"error": error})

    tenant_id = tenant_id.upper()
    bed_id = bed_id.upper()

    db_path = Path(DEFAULT_DB_PATH)
    if not db_path.exists():
        return json.dumps({"error": "Database allocation failed"})

    try:
        with closing(
            sqlite3.connect(
                db_path,
                timeout=30.0,
                isolation_level=None,
            )
        ) as connection:
            connection.row_factory = sqlite3.Row
            connection.execute("PRAGMA busy_timeout = 30000")
            ensure_bed_allocations_table(connection)
            connection.execute("BEGIN IMMEDIATE")

            try:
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
                    connection.execute("ROLLBACK")
                    return json.dumps({"error": "Tenant not found"})

                existing_alloc = connection.execute(
                    """
                    SELECT allocation_id, bed_id
                    FROM bed_allocations
                    WHERE tenant_id = ?
                    LIMIT 1
                    """,
                    (tenant_id,),
                ).fetchone()

                if existing_alloc is not None:
                    connection.execute("ROLLBACK")
                    return json.dumps({
                        "error": "Tenant already has an allocated bed",
                        "tenant_id": tenant_id,
                        "existing_bed_id": existing_alloc["bed_id"],
                        "allocation_id": existing_alloc["allocation_id"],
                    })

                existing_agreement = connection.execute(
                    """
                    SELECT agreement_id, bed_id
                    FROM agreements
                    WHERE tenant_id = ?
                    LIMIT 1
                    """,
                    (tenant_id,),
                ).fetchone()

                if existing_agreement is not None:
                    connection.execute("ROLLBACK")
                    return json.dumps({
                        "error": "Tenant already has an allocated bed",
                        "tenant_id": tenant_id,
                        "existing_bed_id": existing_agreement["bed_id"],
                        "agreement_id": existing_agreement["agreement_id"],
                    })

                if tenant["onboarding_status"] == "BED_ALLOCATED":
                    connection.execute("ROLLBACK")
                    return json.dumps({
                        "error": "Tenant already has an allocated bed",
                        "tenant_id": tenant_id,
                    })

                reviews = connection.execute(
                    """
                    SELECT warden_decision
                    FROM kyc_reviews
                    WHERE tenant_id = ?
                    """,
                    (tenant_id,),
                ).fetchall()

                if (
                    tenant["onboarding_status"] != "KYC_APPROVED"
                    or len(reviews) != 1
                    or reviews[0]["warden_decision"] != "APPROVED"
                ):
                    connection.execute("ROLLBACK")
                    return json.dumps({
                        "error": "Warden KYC approval is required",
                        "tenant_id": tenant_id,
                    })

                bed = connection.execute(
                    """
                    SELECT bed_id, property_id, room_number,
                           bed_number, monthly_rent, status
                    FROM beds
                    WHERE bed_id = ?
                    """,
                    (bed_id,),
                ).fetchone()

                if bed is None:
                    connection.execute("ROLLBACK")
                    return json.dumps({"error": "Bed not found"})

                if bed["property_id"] != tenant["property_id"]:
                    connection.execute("ROLLBACK")
                    return json.dumps({
                        "error": "Bed does not belong to the tenant's property",
                        "tenant_id": tenant_id,
                        "bed_id": bed_id,
                        "tenant_property_id": tenant["property_id"],
                        "bed_property_id": bed["property_id"],
                    })

                bed_taken = connection.execute(
                    """
                    SELECT allocation_id
                    FROM bed_allocations
                    WHERE bed_id = ?
                    LIMIT 1
                    """,
                    (bed_id,),
                ).fetchone()

                if bed_taken is not None:
                    connection.execute("ROLLBACK")
                    return json.dumps({
                        "error": "Bed is already allocated",
                        "bed_id": bed_id,
                    })

                agreement_bed = connection.execute(
                    """
                    SELECT agreement_id
                    FROM agreements
                    WHERE bed_id = ?
                    LIMIT 1
                    """,
                    (bed_id,),
                ).fetchone()

                if agreement_bed is not None:
                    connection.execute("ROLLBACK")
                    return json.dumps({
                        "error": "Bed is already allocated",
                        "bed_id": bed_id,
                    })

                if bed["status"] != "VACANT":
                    connection.execute("ROLLBACK")
                    return json.dumps({
                        "error": "Bed is not vacant",
                        "bed_id": bed_id,
                        "bed_status": bed["status"],
                    })

                bed_update = connection.execute(
                    """
                    UPDATE beds
                    SET status = 'OCCUPIED'
                    WHERE bed_id = ?
                    AND property_id = ?
                    AND status = 'VACANT'
                    """,
                    (bed_id, tenant["property_id"]),
                )

                if bed_update.rowcount != 1:
                    connection.execute("ROLLBACK")
                    return json.dumps({
                        "error": "Bed is not vacant",
                        "bed_id": bed_id,
                    })

                tenant_update = connection.execute(
                    """
                    UPDATE tenants
                    SET onboarding_status = 'BED_ALLOCATED'
                    WHERE tenant_id = ?
                    AND onboarding_status = 'KYC_APPROVED'
                    """,
                    (tenant_id,),
                )

                if tenant_update.rowcount != 1:
                    connection.execute("ROLLBACK")
                    return json.dumps({
                        "error": "Tenant onboarding status changed",
                        "tenant_id": tenant_id,
                    })

                allocation_id = f"ALLOC_{uuid4().hex[:12].upper()}"
                event_id = f"EVT_{uuid4().hex[:12].upper()}"
                allocated_at = (
                    datetime.now(timezone.utc)
                    .replace(microsecond=0)
                    .isoformat()
                )

                connection.execute(
                    """
                    INSERT INTO bed_allocations (
                        allocation_id, tenant_id, bed_id,
                        property_id, monthly_rent, allocated_at, status
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        allocation_id,
                        tenant_id,
                        bed_id,
                        tenant["property_id"],
                        bed["monthly_rent"],
                        allocated_at,
                        "ALLOCATED",
                    ),
                )

                connection.execute(
                    """
                    INSERT INTO onboarding_events (
                        event_id, tenant_id, event_type,
                        event_description, performed_by, created_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        event_id,
                        tenant_id,
                        "BED_ALLOCATED",
                        f"Bed {bed_id} allocated to tenant {tenant_id}.",
                        "AGENT",
                        allocated_at,
                    ),
                )

                connection.execute("COMMIT")

            except sqlite3.IntegrityError:
                if connection.in_transaction:
                    connection.execute("ROLLBACK")
                return json.dumps({
                    "error": "Duplicate allocation or bed conflict detected",
                    "tenant_id": tenant_id,
                    "bed_id": bed_id,
                })

            except Exception:
                if connection.in_transaction:
                    connection.execute("ROLLBACK")
                raise

        return json.dumps(
            {
                "allocation_id": allocation_id,
                "tenant_id": tenant_id,
                "bed_id": bed_id,
                "property_id": tenant["property_id"],
                "room_number": bed["room_number"],
                "bed_number": bed["bed_number"],
                "monthly_rent": bed["monthly_rent"],
                "allocation_status": "ALLOCATED",
                "bed_status": "OCCUPIED",
                "onboarding_status": "BED_ALLOCATED",
                "allocated_at": allocated_at,
                "event_id": event_id,
                "persisted": True,
                "message": (
                    f"Bed {bed_id} allocated to tenant {tenant_id} "
                    "and final tenant record saved."
                ),
            },
            ensure_ascii=False,
        )

    except sqlite3.Error:
        return json.dumps({"error": "Database allocation failed"})
