
import csv
import os
import sqlite3
from contextlib import closing
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"
DEFAULT_DB_PATH = Path(
    os.environ.get("PG02_DB_PATH", str(DATA_DIR / "pg_onboarding.db"))
)

TABLES = {
    "properties",
    "beds",
    "tenants",
    "guardians",
    "documents",
    "kyc_reviews",
    "agreements",
    "payments",
    "onboarding_events",
}

ALLOCATION_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS "bed_allocations" (
    "allocation_id" TEXT PRIMARY KEY,
    "tenant_id" TEXT NOT NULL UNIQUE,
    "bed_id" TEXT NOT NULL UNIQUE,
    "property_id" TEXT NOT NULL,
    "monthly_rent" TEXT,
    "allocated_at" TEXT NOT NULL,
    "status" TEXT NOT NULL
)
"""


def ensure_bed_allocations_table(connection: sqlite3.Connection) -> None:
    """Create the non-destructive bed_allocations table if missing."""
    connection.execute(ALLOCATION_TABLE_SQL)


def initialize_database(db_path: Path = DEFAULT_DB_PATH) -> None:
    """Create SQLite tables and import records from the CSV datasets."""
    db_path.parent.mkdir(parents=True, exist_ok=True)

    with closing(sqlite3.connect(db_path)) as connection, connection:
        for table in sorted(TABLES):
            csv_path = DATA_DIR / f"{table}.csv"

            if not csv_path.exists():
                raise FileNotFoundError(f"Missing dataset: {csv_path}")

            with csv_path.open("r", encoding="utf-8-sig", newline="") as file:
                reader = csv.DictReader(file)

                if not reader.fieldnames:
                    raise ValueError(f"CSV has no headers: {csv_path}")

                columns = reader.fieldnames

                # CSV column names come from our known local datasets.
                column_sql = ", ".join(
                    f'"{column}" TEXT' for column in columns
                )

                connection.execute(
                    f'CREATE TABLE IF NOT EXISTS "{table}" ({column_sql})'
                )

                # Rebuild tables to prevent duplicate records on re-import.
                connection.execute(f'DELETE FROM "{table}"')

                placeholders = ", ".join("?" for _ in columns)
                column_names = ", ".join(f'"{c}"' for c in columns)

                insert_sql = (
                    f'INSERT INTO "{table}" ({column_names}) '
                    f'VALUES ({placeholders})'
                )

                rows = [
                    tuple(row[column] or "" for column in columns)
                    for row in reader
                ]

                if rows:
                    connection.executemany(insert_sql, rows)

        ensure_bed_allocations_table(connection)


def get_connection(db_path: Path = DEFAULT_DB_PATH):
    """Return a SQLite connection using the requested database path."""
    return sqlite3.connect(db_path)


def get_record_count(table: str, db_path: Path = DEFAULT_DB_PATH) -> int:
    """Return the number of records in an allowed table."""
    if table not in TABLES:
        raise ValueError(f"Unsupported table: {table}")

    with closing(sqlite3.connect(db_path)) as connection, connection:
        result = connection.execute(
            f'SELECT COUNT(*) FROM "{table}"'
        ).fetchone()

    return result[0]
