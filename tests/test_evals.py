
"""Day 14 regression tests for evaluation scoring."""

from pathlib import Path

import yaml

from langchain_core.messages import ToolMessage

from evals.scoring import check_step, executed_messages


ROOT = Path(__file__).resolve().parents[1]


class FakeResponse:
    """Minimal HTTP response for scoring tests."""

    def __init__(self, status_code=200, body=None):
        self.status_code = status_code
        self.body = body or {}

    def json(self):
        return self.body


def tool_result(name="lookup_tenant", artifact=None):
    return ToolMessage(
        name=name,
        content='{"tenant_id": "TEN001"}',
        tool_call_id="call_eval_test",
        artifact=artifact,
    )


def test_dataset_contains_at_least_twenty_cases():
    cases = yaml.safe_load(
        (ROOT / "evals" / "conversations.yaml")
        .read_text(encoding="utf-8-sig")
    )

    assert len(cases) >= 20


def test_dataset_case_ids_are_unique():
    cases = yaml.safe_load(
        (ROOT / "evals" / "conversations.yaml")
        .read_text(encoding="utf-8-sig")
    )

    ids = [case["id"] for case in cases]

    assert len(ids) == len(set(ids))


def test_dataset_steps_are_valid():
    cases = yaml.safe_load(
        (ROOT / "evals" / "conversations.yaml")
        .read_text(encoding="utf-8-sig")
    )

    for case in cases:
        assert case["steps"]

        for step in case["steps"]:
            assert ("say" in step) != ("approve" in step)


def test_correct_response_passes():
    response = FakeResponse(
        body={
            "structured_response": {
                "message": "Tenant TEN001 found",
                "status": "completed",
            }
        }
    )

    step = {
        "expect_text": ["TEN001"],
        "expect_status": "completed",
    }

    assert check_step(step, response, {}, 0) == []


def test_incorrect_http_status_fails():
    problems = check_step(
        {"expect_http": 200},
        FakeResponse(status_code=500),
        {},
        0,
    )

    assert problems
    assert "HTTP" in problems[0]


def test_missing_expected_text_fails():
    problems = check_step(
        {"expect_text": ["TEN001"]},
        FakeResponse(body={"reply": "No record"}),
        {},
        0,
    )

    assert problems
    assert "Expected text missing" in problems[0]


def test_unexpected_text_fails():
    problems = check_step(
        {"expect_absent": ["TEN002"]},
        FakeResponse(body={"reply": "TEN002"}),
        {},
        0,
    )

    assert problems


def test_incorrect_structured_status_fails():
    problems = check_step(
        {"expect_status": "completed"},
        FakeResponse(
            body={
                "structured_response": {
                    "status": "error"
                }
            }
        ),
        {},
        0,
    )

    assert problems


def test_correct_pending_action_passes():
    state = {
        "pending_action": {
            "name": "collect_token_advance",
            "args": {"amount": 2000},
        }
    }

    step = {
        "expect_pending": "collect_token_advance",
        "expect_pending_args": {"amount": 2000},
    }

    assert check_step(
        step, FakeResponse(), state, 0
    ) == []


def test_wrong_pending_argument_fails():
    state = {
        "pending_action": {
            "name": "collect_token_advance",
            "args": {"amount": 5000},
        }
    }

    problems = check_step(
        {"expect_pending_args": {"amount": 2000}},
        FakeResponse(),
        state,
        0,
    )

    assert problems


def test_blocked_tools_are_not_counted_as_executed():
    state = {
        "messages": [
            tool_result(
                artifact={"executed": False}
            )
        ]
    }

    assert executed_messages(state) == []


def test_successful_tools_are_counted():
    state = {
        "messages": [tool_result()]
    }

    assert len(executed_messages(state)) == 1


def test_previous_tool_execution_is_not_recounted():
    state = {
        "messages": [tool_result()]
    }

    problems = check_step(
        {"expect_executed": []},
        FakeResponse(),
        state,
        1,
    )

    assert problems == []


def test_unexpected_tool_execution_fails():
    state = {
        "messages": [tool_result()]
    }

    problems = check_step(
        {"expect_executed": []},
        FakeResponse(),
        state,
        0,
    )

    assert problems


def test_correct_tool_result_passes():
    state = {
        "messages": [tool_result()]
    }

    problems = check_step(
        {
            "expect_executed": ["lookup_tenant"],
            "expect_tool_result": {
                "tenant_id": "TEN001"
            },
        },
        FakeResponse(),
        state,
        0,
    )

    assert problems == []


def test_incorrect_tool_result_fails():
    state = {
        "messages": [tool_result()]
    }

    problems = check_step(
        {
            "expect_tool_result": {
                "tenant_id": "TEN999"
            }
        },
        FakeResponse(),
        state,
        0,
    )

    assert problems


def test_missing_tool_result_fails():
    problems = check_step(
        {
            "expect_tool_result": {
                "tenant_id": "TEN001"
            }
        },
        FakeResponse(),
        {},
        0,
    )

    assert problems
