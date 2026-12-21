
import json

import pytest

from app.tools.database import initialize_database
from app.tools import pg_tools


@pytest.fixture
def test_database(tmp_path, monkeypatch):
    """Create an isolated database using the project CSV datasets."""
    db_path = tmp_path / "test_pg_onboarding.db"

    initialize_database(db_path)
    monkeypatch.setattr(pg_tools, "DEFAULT_DB_PATH", db_path)

    return db_path


def test_lookup_tenant(test_database):
    result = json.loads(
        pg_tools.lookup_tenant.invoke({"tenant_id": "TEN001"})
    )

    assert result["tenant_id"] == "TEN001"
    assert result["full_name"] == "Kamala Pant"


def test_lookup_property(test_database):
    result = json.loads(
        pg_tools.lookup_property.invoke({"property_id": "PG001"})
    )

    assert result["property_id"] == "PG001"
    assert result["property_name"] == "Sunrise Residency"


def test_lookup_bed(test_database):
    result = json.loads(
        pg_tools.lookup_bed.invoke({"bed_id": "BED001"})
    )

    assert result["bed_id"] == "BED001"
    assert result["status"] == "OCCUPIED"


def test_lookup_missing_tenant(test_database):
    result = json.loads(
        pg_tools.lookup_tenant.invoke({"tenant_id": "INVALID"})
    )

    assert result["message"] == "Record not found"


def test_search_tenants(test_database):
    result = json.loads(
        pg_tools.search_records.invoke({
            "table": "tenants",
            "query": "Kamala"
        })
    )

    assert len(result) >= 1
    assert result[0]["tenant_id"] == "TEN001"


def test_search_limits_results_to_five(test_database):
    result = json.loads(
        pg_tools.search_records.invoke({
            "table": "beds",
            "query": "BED"
        })
    )

    assert len(result) <= 5


def test_search_rejects_unsupported_table(test_database):
    result = json.loads(
        pg_tools.search_records.invoke({
            "table": "guardians",
            "query": "test"
        })
    )

    assert "error" in result
    assert "allowed_tables" in result


def test_search_rejects_empty_query(test_database):
    result = json.loads(
        pg_tools.search_records.invoke({
            "table": "tenants",
            "query": "   "
        })
    )

    assert result["error"] == "Search query cannot be empty"
