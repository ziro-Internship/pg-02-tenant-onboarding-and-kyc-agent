
"""Tests for the PG agent's structured response schema."""

import json

import pytest
from pydantic import ValidationError

from app.prompts.output_schema import (
    AgentIntent,
    AgentResponse,
    ResponseStatus,
)


def test_completed_lookup_response():
    response = AgentResponse(
        intent=AgentIntent.RECORD_LOOKUP,
        status=ResponseStatus.COMPLETED,
        tenant_id="TEN002",
        tools_used=["lookup_tenant"],
        message="Tenant record retrieved successfully.",
        next_action="Check KYC status.",
    )

    assert response.tenant_id == "TEN002"
    assert response.status == ResponseStatus.COMPLETED
    assert response.tools_used == ["lookup_tenant"]
    assert response.requires_approval is False
    assert response.pending_tool is None


def test_pending_approval_response():
    response = AgentResponse(
        intent=AgentIntent.DOCUMENT_REQUEST,
        status=ResponseStatus.APPROVAL_REQUIRED,
        tenant_id="TEN001",
        requires_approval=True,
        pending_tool="request_documents",
        message="Document request is awaiting approval.",
    )

    assert response.requires_approval is True
    assert response.pending_tool == "request_documents"
    assert response.tools_used == []


def test_general_response():
    response = AgentResponse(
        intent=AgentIntent.GENERAL,
        status=ResponseStatus.ANSWERED,
        message="How can I help you?",
    )

    assert response.tenant_id is None
    assert response.tools_used == []
    assert response.requires_approval is False
    assert response.next_action is None


def test_json_serialization():
    response = AgentResponse(
        intent=AgentIntent.PAYMENT,
        status=ResponseStatus.COMPLETED,
        tenant_id="TEN002",
        tools_used=["check_payment_status"],
        message="Payment status retrieved.",
    )

    result = json.loads(response.model_dump_json())

    assert result["intent"] == "payment"
    assert result["status"] == "completed"
    assert result["tenant_id"] == "TEN002"
    assert result["tools_used"] == ["check_payment_status"]
    assert result["requires_approval"] is False
    assert len(result) == 8


def test_json_round_trip():
    original = AgentResponse(
        intent=AgentIntent.KYC_VALIDATION,
        status=ResponseStatus.COMPLETED,
        tenant_id="TEN002",
        tools_used=["validate_kyc_fields"],
        message="KYC fields validated.",
    )

    restored = AgentResponse.model_validate_json(
        original.model_dump_json()
    )

    assert restored == original


def test_invalid_intent_rejected():
    with pytest.raises(ValidationError):
        AgentResponse(
            intent="unknown_intent",
            status="answered",
            message="Invalid intent.",
        )


def test_invalid_status_rejected():
    with pytest.raises(ValidationError):
        AgentResponse(
            intent="general",
            status="unknown_status",
            message="Invalid status.",
        )


@pytest.mark.parametrize("message", ["", "   "])
def test_empty_message_rejected(message):
    with pytest.raises(ValidationError):
        AgentResponse(
            intent="general",
            status="answered",
            message=message,
        )


def test_unknown_field_rejected():
    with pytest.raises(ValidationError):
        AgentResponse(
            intent="general",
            status="answered",
            message="Hello.",
            unexpected_field="invalid",
        )


def test_approval_with_completed_status_rejected():
    with pytest.raises(ValidationError):
        AgentResponse(
            intent="payment",
            status="completed",
            requires_approval=True,
            pending_tool="collect_token_advance",
            message="Invalid approval state.",
        )


def test_approval_without_pending_tool_rejected():
    with pytest.raises(ValidationError):
        AgentResponse(
            intent="messaging",
            status="approval_required",
            requires_approval=True,
            message="Missing pending tool.",
        )


def test_approval_status_without_flag_rejected():
    with pytest.raises(ValidationError):
        AgentResponse(
            intent="messaging",
            status="approval_required",
            requires_approval=False,
            message="Invalid approval flag.",
        )


def test_pending_tool_without_approval_rejected():
    with pytest.raises(ValidationError):
        AgentResponse(
            intent="messaging",
            status="answered",
            requires_approval=False,
            pending_tool="send_message",
            message="Invalid pending tool.",
        )


def test_message_whitespace_normalized():
    response = AgentResponse(
        intent="general",
        status="answered",
        message="  Hello tenant.  ",
    )

    assert response.message == "Hello tenant."


def test_tools_used_default_is_independent():
    first = AgentResponse(
        intent="general",
        status="answered",
        message="First response.",
    )

    second = AgentResponse(
        intent="general",
        status="answered",
        message="Second response.",
    )

    first.tools_used.append("lookup_tenant")

    assert second.tools_used == []


def test_error_response():
    response = AgentResponse(
        intent="record_lookup",
        status="error",
        tools_used=["lookup_tenant"],
        message="Tenant record was not found.",
        next_action="Verify the tenant ID.",
    )

    assert response.status == ResponseStatus.ERROR
    assert response.requires_approval is False


def test_cancelled_response():
    response = AgentResponse(
        intent="document_request",
        status="cancelled",
        message="Document request was cancelled.",
    )

    assert response.status == ResponseStatus.CANCELLED
    assert response.pending_tool is None
    assert response.tools_used == []
