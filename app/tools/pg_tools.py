
import json
import sqlite3
from contextlib import closing

from langchain_core.tools import tool

from app.tools.database import DEFAULT_DB_PATH, TABLES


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
