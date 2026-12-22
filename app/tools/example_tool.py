"""Read-only lookup and simulated messaging tools."""

import json
from pathlib import Path

from langchain_core.tools import tool

from app.guardrails import (
    validate_outbound_message,
)


DATA_FILE = (
    Path(__file__).resolve().parents[2]
    / "data"
    / "sample.json"
)


def _records() -> list[dict]:
    if not DATA_FILE.exists():
        return []

    return json.loads(
        DATA_FILE.read_text(encoding="utf-8")
    )


@tool
def lookup_record(query: str) -> str:
    """Find records whose name or city contains the query."""

    q = query.strip().lower()

    if not q:
        return "[]"

    hits = [
        record
        for record in _records()
        if q in record.get("name", "").lower()
        or q in record.get("city", "").lower()
    ]

    return json.dumps(
        hits[:5],
        ensure_ascii=False,
    )


@tool
def send_message(to: str, text: str) -> str:
    """Prepare a simulated message requiring graph approval."""

    error = validate_outbound_message(to, text)

    if error:
        return json.dumps({"error": error})

    return (
        f"(demo) message to {to.strip()}: "
        f"{text.strip()}"
    )