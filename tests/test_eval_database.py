"""Regression tests for isolated evaluation database lifecycle."""

import hashlib
import shutil
import subprocess
import sys
from pathlib import Path

from app.tools.database import (
    TABLES,
    get_record_count,
    initialize_database,
)


ROOT = Path(__file__).resolve().parents[1]


def test_initialized_database_contains_all_tables(tmp_path):
    """Synthetic CSV fixtures populate every expected table."""
    db_path = tmp_path / "test.db"

    initialize_database(db_path)

    assert db_path.exists()

    for table in sorted(TABLES):
        assert get_record_count(table, db_path) > 0


def test_database_connections_release_file_handles(tmp_path):
    """Database files can be removed after initialization and reads."""
    db_path = tmp_path / "cleanup.db"

    initialize_database(db_path)

    assert get_record_count("tenants", db_path) > 0

    db_path.unlink()

    assert not db_path.exists()


def test_evaluation_runner_works_without_default_database(tmp_path):
    """A fresh repository copy needs no pre-existing SQLite database."""
    project = tmp_path / "project"
    project.mkdir()

    for directory in ("app", "config", "data", "evals"):
        shutil.copytree(
            ROOT / directory,
            project / directory,
            ignore=shutil.ignore_patterns(
                "*.db",
                "*.sqlite3",
                "*.db-*",
                "*.sqlite3-*",
                "__pycache__",
                "*.pyc",
                "report.md",
            ),
        )

    for directory in ("kb", "knowledge_base"):
        source = ROOT / directory

        if source.is_dir():
            shutil.copytree(source, project / directory)

    default_db = project / "data" / "pg_onboarding.db"
    original_db = ROOT / "data" / "pg_onboarding.db"

    original_hash = (
        hashlib.sha256(original_db.read_bytes()).hexdigest()
        if original_db.exists()
        else None
    )

    assert not default_db.exists()

    result = subprocess.run(
        [sys.executable, "evals/run_evals.py"],
        cwd=project,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
    )

    assert result.returncode == 0, (
        result.stdout + "\n" + result.stderr
    )

    assert "Passed: 43/43" in result.stdout
    assert "Pass rate: 100.00%" in result.stdout
    assert not default_db.exists()

    report = project / "evals" / "report.md"

    assert report.exists()
    assert "100.00%" in report.read_text(encoding="utf-8")

    if original_hash is not None:
        assert (
            hashlib.sha256(original_db.read_bytes()).hexdigest()
            == original_hash
        )
