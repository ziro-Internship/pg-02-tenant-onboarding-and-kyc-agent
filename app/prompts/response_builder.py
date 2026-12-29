
"""Build structured responses from actual graph execution state."""

import json
from typing import Any

from langchain_core.messages import (
    AIMessage,
    HumanMessage,
    ToolMessage,
)

from app.prompts.output_schema import (
    AgentIntent,
    AgentResponse,
    ResponseStatus,
)


TOOL_INTENTS = {
    "lookup_record": AgentIntent.RECORD_LOOKUP,
    "lookup_tenant": AgentIntent.RECORD_LOOKUP,
    "lookup_property": AgentIntent.RECORD_LOOKUP,
    "lookup_bed": AgentIntent.RECORD_LOOKUP,
    "search_records": AgentIntent.RECORD_LOOKUP,
    "allocate_bed": AgentIntent.BED_ALLOCATION,
    "send_message": AgentIntent.MESSAGING,
    "request_documents": AgentIntent.DOCUMENT_REQUEST,
    "send_onboarding_update": AgentIntent.MESSAGING,
    "collect_token_advance": AgentIntent.PAYMENT,
    "check_payment_status": AgentIntent.PAYMENT,
    "check_move_in_eligibility": AgentIntent.MOVE_IN,
    "schedule_move_in": AgentIntent.MOVE_IN,
    "extract_id_details": AgentIntent.DOCUMENT_EXTRACTION,
    "validate_kyc_fields": AgentIntent.KYC_VALIDATION,
    "generate_agreement": AgentIntent.AGREEMENT,
    "generate_police_verification": (
        AgentIntent.POLICE_VERIFICATION
    ),
}


def _current_turn_messages(messages):
    """Exclude messages belonging to earlier user requests."""

    for index in range(len(messages) - 1, -1, -1):
        if isinstance(messages[index], HumanMessage):
            return messages[index:]

    return messages


def _parse_tool_result(content):
    """Parse JSON tool output when available."""

    if isinstance(content, dict):
        return content

    if isinstance(content, str):
        try:
            return json.loads(content)
        except json.JSONDecodeError:
            return None

    return None


def _tool_failed(message, result):
    """Identify execution errors, not business status values."""

    if getattr(message, "status", None) == "error":
        return True

    if isinstance(result, dict):
        if result.get("error"):
            return True

        result_message = str(
            result.get("message", "")
        ).strip().lower()

        if result_message == "record not found":
            return True

    return False


def build_structured_response(
    state: dict[str, Any],
) -> AgentResponse:
    """Convert graph state into a validated response."""

    messages = _current_turn_messages(
        state.get("messages", [])
    )

    pending = state.get("pending_action")

    calls = {}
    tools_used = []
    tenant_ids = set()

    intent = AgentIntent.GENERAL
    execution_error = False
    next_action = None

    # Collect proposed tool calls from the current turn.
    for message in messages:
        if isinstance(message, AIMessage):
            for call in message.tool_calls:
                calls[call["id"]] = call

    # Inspect actual tool execution results.
    for message in messages:
        if not isinstance(message, ToolMessage):
            continue

        call = calls.get(message.tool_call_id, {})

        name = message.name or call.get("name")

        # Blocked calls are not executed tools.
        artifact = getattr(message, "artifact", None)

        if (
            isinstance(artifact, dict)
            and artifact.get("executed") is False
        ):
            execution_error = True

            if name:
                intent = TOOL_INTENTS.get(
                    name, AgentIntent.GENERAL
                )

            continue

        if name:
            if name not in tools_used:
                tools_used.append(name)

            intent = TOOL_INTENTS.get(
                name, AgentIntent.GENERAL
            )

        args = call.get("args", {})
        result = _parse_tool_result(message.content)

        if args.get("tenant_id"):
            tenant_ids.add(str(args["tenant_id"]))

        if isinstance(result, dict):
            if result.get("tenant_id"):
                tenant_ids.add(str(result["tenant_id"]))

        if _tool_failed(message, result):
            execution_error = True

        # Business-specific next actions.
        if isinstance(result, dict):
            if name == "validate_kyc_fields":
                if result.get("validation_status") == "PASSED":
                    next_action = (
                        "Obtain human warden approval "
                        "before proceeding."
                    )

                elif (
                    result.get("validation_status")
                    == "REVIEW_REQUIRED"
                ):
                    next_action = (
                        "Review and resolve KYC "
                        "validation issues."
                    )

            elif name == "allocate_bed":
                if result.get("allocation_status") == "ALLOCATED":
                    next_action = (
                        "Prepare the rental agreement draft "
                        "and obtain PG-owner approval."
                    )

            elif name == "check_move_in_eligibility":
                if result.get("eligible") is True:
                    next_action = (
                        "Confirm a move-in date and "
                        "request scheduling approval."
                    )

                elif result.get("eligible") is False:
                    next_action = (
                        "Resolve the missing move-in "
                        "requirements."
                    )

            elif name == "check_payment_status":
                payment_status = result.get(
                    "payment_status"
                )

                if payment_status == "FAILED":
                    next_action = (
                        "Review the failed payment "
                        "before proceeding."
                    )

                elif payment_status == "PENDING":
                    next_action = (
                        "Wait for payment confirmation."
                    )

    # Pending actions have not been executed.
    if pending:
        pending_name = pending["name"]

        intent = TOOL_INTENTS.get(
            pending_name, AgentIntent.GENERAL
        )

        pending_args = pending.get("args", {})

        if pending_args.get("tenant_id"):
            tenant_ids.add(
                str(pending_args["tenant_id"])
            )

        tenant_id = (
            next(iter(tenant_ids))
            if len(tenant_ids) == 1
            else None
        )

        return AgentResponse(
            intent=intent,
            status=ResponseStatus.APPROVAL_REQUIRED,
            tenant_id=tenant_id,
            tools_used=tools_used,
            requires_approval=True,
            pending_tool=pending_name,
            message=(
                f"The action '{pending_name}' "
                "is awaiting human approval."
            ),
            next_action=(
                "Approve or reject the proposed action."
            ),
        )

    # Extract the final assistant response.
    message_text = ""

    if messages and isinstance(messages[-1], AIMessage):
        content = messages[-1].content

        if isinstance(content, str):
            message_text = content.strip()

        elif isinstance(content, list):
            parts = []

            for block in content:
                if isinstance(block, str):
                    parts.append(block)

                elif (
                    isinstance(block, dict)
                    and block.get("type") == "text"
                ):
                    parts.append(block.get("text", ""))

            message_text = " ".join(parts).strip()

    # Determine the operation status.
    if execution_error:
        status = ResponseStatus.ERROR

        next_action = (
            "Review the tool error and verify "
            "the supplied information."
        )

    elif tools_used:
        status = ResponseStatus.COMPLETED

    elif "required arguments" in message_text.lower():
        status = ResponseStatus.NEEDS_INFORMATION

        next_action = (
            "Provide the missing required information."
        )

    else:
        status = ResponseStatus.ANSWERED

    tenant_id = (
        next(iter(tenant_ids))
        if len(tenant_ids) == 1
        else None
    )

    return AgentResponse(
        intent=intent,
        status=status,
        tenant_id=tenant_id,
        tools_used=tools_used,
        requires_approval=False,
        pending_tool=None,
        message=(
            message_text
            or "No final text response was generated."
        ),
        next_action=next_action,
    )
