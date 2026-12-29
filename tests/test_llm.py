
"""Tests for LLM configuration and offline tool calling."""

import pytest

from langchain_core.messages import HumanMessage, ToolMessage

from app.llm import OfflineLLM, get_llm
from app.tools import TOOLS


@pytest.fixture
def model():
    return OfflineLLM().bind_tools(TOOLS)


@pytest.mark.parametrize(
    "command, expected_tool, expected_args",
    [
        (
            "find Hyderabad",
            "lookup_record",
            {"query": "Hyderabad"},
        ),
        (
            "send Ravi: documents required",
            "send_message",
            {"to": "Ravi", "text": "documents required"},
        ),
        (
            "find tenant TEN001",
            "lookup_tenant",
            {"tenant_id": "TEN001"},
        ),
        (
            "find property PG001",
            "lookup_property",
            {"property_id": "PG001"},
        ),
        (
            "find bed BED001",
            "lookup_bed",
            {"bed_id": "BED001"},
        ),
        (
            "search records tenants Ravi",
            "search_records",
            {"table": "tenants", "query": "Ravi"},
        ),
        (
            "allocate bed TEN900 BED003",
            "allocate_bed",
            {"tenant_id": "TEN900", "bed_id": "BED003"},
        ),
        (
            "request documents TEN001",
            "request_documents",
            {"tenant_id": "TEN001"},
        ),
        (
            "send onboarding update TEN001 KYC_PENDING",
            "send_onboarding_update",
            {
                "tenant_id": "TEN001",
                "status": "KYC_PENDING",
            },
        ),
        (
            "collect token advance TEN002 2000",
            "collect_token_advance",
            {"tenant_id": "TEN002", "amount": 2000},
        ),
        (
            "check payment PAY001",
            "check_payment_status",
            {"payment_id": "PAY001"},
        ),
        (
            "check move-in eligibility TEN002",
            "check_move_in_eligibility",
            {"tenant_id": "TEN002"},
        ),
        (
            "schedule move-in TEN002 2027-01-15",
            "schedule_move_in",
            {
                "tenant_id": "TEN002",
                "move_in_date": "2027-01-15",
            },
        ),
        (
            "extract id details DOC001",
            "extract_id_details",
            {"document_id": "DOC001"},
        ),
        (
            "validate KYC TEN002",
            "validate_kyc_fields",
            {"tenant_id": "TEN002"},
        ),
        (
            "generate agreement TEN002",
            "generate_agreement",
            {"tenant_id": "TEN002"},
        ),
        (
            "generate police verification TEN002",
            "generate_police_verification",
            {"tenant_id": "TEN002"},
        ),
    ],
)
def test_offline_tool_selection(
    model, command, expected_tool, expected_args
):
    reply = model.invoke(
        [HumanMessage(content=command)]
    )

    assert len(reply.tool_calls) == 1

    call = reply.tool_calls[0]

    assert call["name"] == expected_tool
    assert call["args"] == expected_args
    assert call["id"].startswith("call_")


def test_normalizes_tenant_id(model):
    reply = model.invoke(
        [HumanMessage(content="find tenant ten001")]
    )

    assert reply.tool_calls[0]["args"] == {
        "tenant_id": "TEN001"
    }


def test_normalizes_onboarding_status(model):
    reply = model.invoke(
        [
            HumanMessage(
                content=(
                    "send onboarding update "
                    "ten001 kyc_pending"
                )
            )
        ]
    )

    assert reply.tool_calls[0]["args"] == {
        "tenant_id": "TEN001",
        "status": "KYC_PENDING",
    }


@pytest.mark.parametrize(
    "command",
    [
        "find tenant",
        "request documents",
        "collect token advance TEN002",
        "collect token advance TEN002 invalid",
        "schedule move-in TEN002",
        "send onboarding update TEN001",
        "generate agreement",
        "search records tenants",
        "allocate bed",
        "allocate bed TEN900",
    ],
)
def test_incomplete_commands_do_not_call_tools(
    model, command
):
    reply = model.invoke(
        [HumanMessage(content=command)]
    )

    assert not reply.tool_calls
    assert "required arguments" in reply.content


def test_plain_question(model):
    reply = model.invoke(
        [HumanMessage(content="hello")]
    )

    assert reply.content
    assert not reply.tool_calls


def test_tool_result_response(model):
    reply = model.invoke(
        [
            ToolMessage(
                content='{"status": "SUCCESS"}',
                tool_call_id="call_test",
            )
        ]
    )

    assert "Here is what I found" in reply.content
    assert "SUCCESS" in reply.content
    assert not reply.tool_calls


def test_unregistered_tool_is_not_called():
    model = OfflineLLM().bind_tools([])

    reply = model.invoke(
        [HumanMessage(content="find tenant TEN001")]
    )

    assert not reply.tool_calls
    assert "not available" in reply.content


def test_offline_model_factory(monkeypatch):
    monkeypatch.delenv("LLM_MODEL", raising=False)

    assert isinstance(get_llm(), OfflineLLM)


def test_openai_model_factory(monkeypatch):
    from langchain_openai import ChatOpenAI

    # Dummy credential for initialization only.
    # No external API request is made.
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setenv(
        "LLM_MODEL", "openai:gpt-4o-mini"
    )

    model = get_llm()

    assert isinstance(model, ChatOpenAI)

    bound_model = model.bind_tools(TOOLS)

    assert bound_model is not None
