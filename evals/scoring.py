
"""Deterministic scoring for PG-02 conversation evaluations."""

import json

from langchain_core.messages import ToolMessage


def executed_messages(state):
    """Return tool results, excluding blocked or rejected calls."""
    return [
        message
        for message in state.get("messages", [])
        if isinstance(message, ToolMessage)
        and not (
            isinstance(message.artifact, dict)
            and message.artifact.get("executed") is False
        )
    ]


def check_step(step, response, state, previous_count):
    """Return all assertion failures for one conversation step."""
    problems = []

    expected_http = step.get("expect_http", 200)

    if response.status_code != expected_http:
        problems.append(
            f"HTTP: expected {expected_http}, "
            f"got {response.status_code}"
        )

    body = response.json()

    structured = body.get("structured_response") or {}

    reply = str(
        structured.get("message")
        or body.get("reply")
        or ""
    ).casefold()

    for text in step.get("expect_text", []):
        if text.casefold() not in reply:
            problems.append(
                f"Expected text missing: {text}"
            )

    for text in step.get("expect_absent", []):
        if text.casefold() in reply:
            problems.append(
                f"Unexpected text present: {text}"
            )

    if "expect_status" in step:
        expected = step["expect_status"]
        actual = structured.get("status")

        if actual != expected:
            problems.append(
                f"Status: expected {expected}, got {actual}"
            )

    pending = state.get("pending_action") or {}

    if "expect_pending" in step:
        expected = step["expect_pending"]
        actual = pending.get("name")

        if actual != expected:
            problems.append(
                f"Pending: expected {expected}, got {actual}"
            )

    for key, expected in step.get(
        "expect_pending_args", {}
    ).items():
        actual = pending.get("args", {}).get(key)

        if actual != expected:
            problems.append(
                f"Pending argument mismatch: {key}"
            )

    current = executed_messages(state)

    if len(current) < previous_count:
        problems.append("Tool execution history decreased")

    new_results = current[previous_count:]
    actual_tools = [message.name for message in new_results]

    if "expect_executed" in step:
        expected_tools = step["expect_executed"]

        if actual_tools != expected_tools:
            problems.append(
                f"Executed tools: expected {expected_tools}, "
                f"got {actual_tools}"
            )

    if "expect_tool_result" in step:
        if not new_results:
            problems.append("Expected tool result missing")

        else:
            try:
                result = json.loads(new_results[-1].content)

                if not isinstance(result, dict):
                    raise ValueError("Expected JSON object")

            except (ValueError, TypeError):
                problems.append(
                    "Tool result is not a valid JSON object"
                )

            else:
                for key, expected in step[
                    "expect_tool_result"
                ].items():
                    if (
                        key not in result
                        or result[key] != expected
                        or type(result[key]) is not type(expected)
                    ):
                        problems.append(
                            f"Tool result mismatch: {key}"
                        )

    return problems
