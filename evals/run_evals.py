
"""Day 14: run scripted PG-02 conversation evaluations.

Run:
    python evals/run_evals.py
"""

import os
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path
from contextlib import ExitStack, closing
from tempfile import TemporaryDirectory
from unittest.mock import patch

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# Explicitly select offline execution before importing the API.
os.environ["LLM_MODEL"] = ""
# Evaluations stay offline unless explicitly opted in independently of the API.
if os.getenv("PG02_EVAL_TRACING_ENABLED", "false").lower() not in {
    "1", "true", "yes", "on"
}:
    os.environ["LANGFUSE_TRACING_ENABLED"] = "false"

from fastapi.testclient import TestClient

import app.api as api_module

from app.graph import build_graph
from app.llm import OfflineLLM
from app.tracing import evaluation_trace_context
from app.tools.database import initialize_database
from app.tools import pg_tools
from app.tools import document_tools
from app.tools import payment_tools
from app.tools import calendar_tools
from scoring import check_step, executed_messages


EVAL_DIR = ROOT / "evals"
DATASET = EVAL_DIR / "conversations.yaml"
REPORT = EVAL_DIR / "report.md"


def load_cases():
    """Load and validate the evaluation dataset."""
    cases = yaml.safe_load(
        DATASET.read_text(encoding="utf-8-sig")
    )

    if not isinstance(cases, list) or not cases:
        raise ValueError("Evaluation dataset is empty or invalid")

    seen = set()

    for case in cases:
        case_id = case["id"]

        if case_id in seen:
            raise ValueError(f"Duplicate case ID: {case_id}")

        seen.add(case_id)

        if not case.get("steps"):
            raise ValueError(f"No steps in case: {case_id}")

        for step in case["steps"]:
            if ("say" in step) == ("approve" in step):
                raise ValueError(
                    f"Invalid step in case: {case_id}"
                )

    return cases


def get_state(graph, thread_id):
    """Read the current isolated conversation state."""
    config = {
        "configurable": {
            "thread_id": thread_id,
        }
    }

    return graph.get_state(config).values or {}


def seed_approved_tenant(db_path, tenant_id="TEN900", property_id="PG001"):
    """Insert an isolated synthetic KYC-approved tenant without an agreement."""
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
                "Synthetic Approved Tenant",
                "2000-01-15",
                "Other",
                "9000009000",
                f"{tenant_id.lower()}@example.test",
                "Student",
                "Synthetic Institute",
                property_id,
                "KYC_APPROVED",
                "2026-12-29T00:00:00",
            ),
        )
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
                "Synthetic KYC approval for evaluation.",
                "0",
                "APPROVED",
                "Warden_Eval",
                "2026-12-29T00:00:00",
            ),
        )


def run_case(case):
    """Execute one scripted conversation with isolated memory."""
    graph = build_graph(OfflineLLM())

    problems = []
    completed_steps = 0

    with ExitStack() as case_stack:
        if case.get("seed_approved_tenant"):
            temp_dir = case_stack.enter_context(
                TemporaryDirectory(prefix=f"pg02-case-{case['id']}-")
            )
            case_db = Path(temp_dir) / "pg_onboarding.db"
            initialize_database(case_db)
            seed_approved_tenant(case_db)
            for module in (
                pg_tools,
                document_tools,
                payment_tools,
                calendar_tools,
            ):
                case_stack.enter_context(
                    patch.object(module, "DEFAULT_DB_PATH", case_db)
                )

        case_stack.enter_context(patch.object(api_module, "graph", graph))
        client = case_stack.enter_context(
            TestClient(
                api_module.app,
                raise_server_exceptions=False,
            )
        )

        for index, step in enumerate(
            case["steps"], start=1
        ):
            suffix = step.get("thread", "default")
            thread_id = f"eval-{case['id']}-{suffix}"

            before = get_state(graph, thread_id)
            previous_count = len(
                executed_messages(before)
            )

            try:
                with evaluation_trace_context(
                    case["id"],
                    index,
                ):
                    if "say" in step:
                        response = client.post(
                            "/chat",
                            json={
                                "thread_id": thread_id,
                                "message": step["say"],
                            },
                        )

                    else:
                        payload = {
                            "thread_id": thread_id,
                            "approve": step["approve"],
                        }

                        pending = (
                            before.get("pending_action") or {}
                        )

                        tool_call_id = step.get(
                            "tool_call_id",
                            pending.get("id"),
                        )

                        if tool_call_id is not None:
                            payload["tool_call_id"] = tool_call_id

                        response = client.post(
                            "/approve",
                            json=payload,
                        )

                after = get_state(graph, thread_id)

                failures = check_step(
                    step,
                    response,
                    after,
                    previous_count,
                )

                problems.extend(
                    f"Step {index}: {failure}"
                    for failure in failures
                )

                completed_steps += 1

            except Exception as exc:
                problems.append(
                    f"Step {index}: unexpected "
                    f"{type(exc).__name__}"
                )
                break

    return {
        "id": case["id"],
        "name": case["name"],
        "category": case["category"],
        "passed": not problems,
        "problems": problems,
        "completed_steps": completed_steps,
        "total_steps": len(case["steps"]),
    }


def markdown_cell(value):
    """Keep report values safe inside Markdown tables."""
    return str(value).replace(
        "|", "\\|"
    ).replace("\n", " ")


def write_report(results):
    """Generate the detailed evaluation report."""
    total = len(results)
    passed = sum(result["passed"] for result in results)
    failed = total - passed
    rate = 100 * passed / total

    completed_steps = sum(
        result["completed_steps"] for result in results
    )

    total_steps = sum(
        result["total_steps"] for result in results
    )

    categories = defaultdict(
        lambda: {"passed": 0, "total": 0}
    )

    for result in results:
        category = categories[result["category"]]
        category["total"] += 1
        category["passed"] += int(result["passed"])

    lines = [
        "# Eval report",
        "",
        "## Corrective evaluation v3 (post mentor feedback)",
        "",
        "- Project: PG-02 Tenant Onboarding & KYC Agent",
        "- Model: OfflineLLM",
        "- Interface: FastAPI TestClient",
        "- Data: Synthetic records",
        "- External operations: Simulated",
        f"- Total conversations: {total}",
        f"- Passed: {passed}",
        f"- Failed: {failed}",
        f"- Steps executed: {completed_steps}/{total_steps}",
        "",
        f"Pass rate: **{rate:.2f}%** ({passed}/{total})",
        "",
        "## Category results",
        "",
        "| Category | Passed | Total | Pass rate |",
        "|---|---:|---:|---:|",
    ]

    for name, counts in sorted(categories.items()):
        category_rate = (
            100 * counts["passed"] / counts["total"]
        )

        lines.append(
            f"| {name} | {counts['passed']} "
            f"| {counts['total']} | {category_rate:.2f}% |"
        )

    lines.extend([
        "",
        "## Individual results",
        "",
        "| Case | Scenario | Result | Notes |",
        "|---|---|---|---|",
    ])

    for result in results:
        status = "PASS" if result["passed"] else "FAIL"

        notes = (
            "; ".join(result["problems"])
            or "All assertions passed"
        )

        lines.append(
            f"| {result['id']} "
            f"| {markdown_cell(result['name'])} "
            f"| {status} "
            f"| {markdown_cell(notes)} |"
        )

    lines.extend([
        "",
        "## Evaluation limitations",
        "",
        "- Offline deterministic model only.",
        "- Live LLM provider behavior is not evaluated.",
        "- External payment and messaging integrations "
        "are not evaluated.",
        "- Passing scripted cases does not guarantee "
        "correctness for every possible input.",
        "",
    ])

    report = "\n".join(lines)
    REPORT.write_text(report, encoding="utf-8")

    return passed, total, rate


def run_evaluations():
    """Run all evaluations and return a CI-compatible exit code."""
    cases = load_cases()
    results = []

    print(f"Running {len(cases)} scripted conversations")
    print("Model: OfflineLLM")
    print("-" * 60)

    for case in cases:
        try:
            result = run_case(case)

        except Exception as exc:
            result = {
                "id": case["id"],
                "name": case["name"],
                "category": case["category"],
                "passed": False,
                "problems": [
                    f"Case setup failed: {type(exc).__name__}"
                ],
                "completed_steps": 0,
                "total_steps": len(case["steps"]),
            }

        results.append(result)

        status = "PASS" if result["passed"] else "FAIL"

        print(
            f"[{status}] {result['id']} - {result['name']}"
        )

        for problem in result["problems"]:
            print(f"       {problem}")

    passed, total, rate = write_report(results)

    print("-" * 60)
    print(f"Passed: {passed}/{total}")
    print(f"Failed: {total - passed}")
    print(f"Pass rate: {rate:.2f}%")
    print(f"Report: {REPORT.relative_to(ROOT)}")

    return 0 if passed == total else 1


def main():
    """Initialize isolated synthetic data before running evaluations."""
    with TemporaryDirectory(prefix="pg02-evals-") as temp_dir:
        db_path = Path(temp_dir) / "pg_onboarding.db"

        initialize_database(db_path)

        print("Evaluation database: initialized from CSV fixtures")

        with ExitStack() as stack:
            for module in (
                pg_tools,
                document_tools,
                payment_tools,
                calendar_tools,
            ):
                stack.enter_context(
                    patch.object(module, "DEFAULT_DB_PATH", db_path)
                )

            return run_evaluations()


if __name__ == "__main__":
    raise SystemExit(main())
