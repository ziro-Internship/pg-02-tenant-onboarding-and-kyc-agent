
"""LLM configuration and deterministic offline tool calling."""

import os
import re
import uuid

from app.config import get_client_config
from app.memory_rag import (
    recall_tenant_id,
    is_memory_question,
    is_policy_question,
    format_retrieval_response,
)

from langchain_core.messages import (
    AIMessage,
    BaseMessage,
    HumanMessage,
    ToolMessage,
)


LLM_TIMEOUT_SECONDS = 30.0
LLM_MAX_RETRIES = 2


# Explicit offline command patterns.
# Specific PG commands are checked before generic demo commands.
COMMAND_PATTERNS = [
    (
        r"(?:lookup|look up|find)\s+tenant\s+(\S+)",
        "lookup_tenant",
        ("tenant_id",),
    ),
    (
        r"(?:lookup|look up|find)\s+property\s+(\S+)",
        "lookup_property",
        ("property_id",),
    ),
    (
        r"(?:lookup|look up|find)\s+bed\s+(\S+)",
        "lookup_bed",
        ("bed_id",),
    ),
    (
        r"search\s+records\s+(\w+)\s+(.+)",
        "search_records",
        ("table", "query"),
    ),
    (
        r"allocate\s+bed\s+(\S+)\s+(\S+)",
        "allocate_bed",
        ("tenant_id", "bed_id"),
    ),
    (
        r"request\s+documents(?:\s+for)?\s+(\S+)",
        "request_documents",
        ("tenant_id",),
    ),
    (
        r"send\s+onboarding\s+update\s+(\S+)\s+(\w+)",
        "send_onboarding_update",
        ("tenant_id", "status"),
    ),
    (
        r"collect\s+token\s+advance\s+(\S+)\s+(\d+)",
        "collect_token_advance",
        ("tenant_id", "amount"),
    ),
    (
        r"check\s+payment(?:\s+status)?\s+(\S+)",
        "check_payment_status",
        ("payment_id",),
    ),
    (
        r"check\s+move-in\s+eligibility(?:\s+for)?\s+(\S+)",
        "check_move_in_eligibility",
        ("tenant_id",),
    ),
    (
        r"schedule\s+move-in\s+(\S+)\s+(\d{4}-\d{2}-\d{2})",
        "schedule_move_in",
        ("tenant_id", "move_in_date"),
    ),
    (
        r"extract\s+id\s+details(?:\s+for)?\s+(\S+)",
        "extract_id_details",
        ("document_id",),
    ),
    (
        r"validate\s+kyc(?:\s+for)?\s+(\S+)",
        "validate_kyc_fields",
        ("tenant_id",),
    ),
    (
        r"generate\s+agreement(?:\s+for)?\s+(\S+)",
        "generate_agreement",
        ("tenant_id",),
    ),
    (
        r"generate\s+police\s+verification(?:\s+for)?\s+(\S+)",
        "generate_police_verification",
        ("tenant_id",),
    ),
]


class OfflineLLM:
    """Deterministic offline model for demonstrations and tests."""

    def __init__(self):
        self._tools = None

    def bind_tools(self, tools):
        self._tools = {tool.name: tool for tool in tools}
        return self

    def _tool_call(self, name: str, args: dict) -> AIMessage:
        """Validate arguments before proposing a tool call."""

        if self._tools is not None:
            tool = self._tools.get(name)

            if tool is None:
                return AIMessage(
                    content=f"Tool '{name}' is not available."
                )

            try:
                validated = tool.get_input_schema().model_validate(args)
                args = validated.model_dump()
            except ValueError:
                return AIMessage(
                    content=f"Invalid arguments for {name}. "
                    "Please check the required information."
                )

        return _call(name, args)

    def invoke(self, messages: list[BaseMessage]) -> AIMessage:
        if not messages:
            return AIMessage(
                content="Please provide a message."
            )

        last = messages[-1]

        # Preserve the existing tool-result response behavior.
        if isinstance(last, ToolMessage):
            if last.name == "search_documents":
                return AIMessage(
                    content=format_retrieval_response(
                        last.content
                    )
                )

            return AIMessage(
                content=f"Here is what I found: {last.content}"
            )

        text = last.content if isinstance(last, HumanMessage) else ""
        text = text if isinstance(text, str) else str(text)
        text = text.strip().rstrip("?!").strip()

        # Day 10: Conversation memory.
        if re.fullmatch(
            r"my tenant id is\s+(TEN\d+)[.!]?",
            text,
            re.I,
        ):
            tenant_id = recall_tenant_id(messages)

            return AIMessage(
                content=f"Tenant ID noted: {tenant_id}."
            )

        if is_memory_question(text):
            tenant_id = recall_tenant_id(messages)

            return AIMessage(
                content=(
                    f"Your tenant ID is {tenant_id}."
                    if tenant_id
                    else "No tenant ID has been provided "
                         "in this conversation."
                )
            )

        # PG onboarding commands.
        for pattern, tool_name, fields in COMMAND_PATTERNS:
            match = re.fullmatch(pattern, text, re.I)

            if not match:
                continue

            args = dict(zip(fields, match.groups()))

            for field in args:
                if field.endswith("_id") or field == "status":
                    args[field] = args[field].rstrip(".").upper()

            if "table" in args:
                args["table"] = args["table"].lower()

            if "amount" in args:
                args["amount"] = int(args["amount"])

            return self._tool_call(tool_name, args)

        # Prevent incomplete PG commands from falling through
        # to the generic demonstration tools.
        pg_prefix = re.match(
            r"^(?:(?:find|lookup|look up)\s+(?:tenant|property|bed)\b"
            r"|search\s+records\b"
            r"|allocate\s+bed\b"
            r"|request\s+documents\b"
            r"|send\s+onboarding\s+update\b"
            r"|collect\s+token\s+advance\b"
            r"|check\s+payment\b"
            r"|check\s+move-in\s+eligibility\b"
            r"|schedule\s+move-in\b"
            r"|extract\s+id\s+details\b"
            r"|validate\s+kyc\b"
            r"|generate\s+(?:agreement|police\s+verification)\b)",
            text,
            re.I,
        )

        if pg_prefix:
            return AIMessage(
                content="Please provide the required arguments "
                "for this PG onboarding command."
            )

        # Day 10: Read-only policy retrieval.
        if is_policy_question(text):
            query = text

            if text.lower().startswith("search documents "):
                query = text[len("search documents "):].strip()

            return self._tool_call(
                "search_documents",
                {"query": query},
            )

        # Preserve the original demonstration lookup.
        found = re.search(
            r"(?:find|look ?up|search)\s+(.+)",
            text,
            re.I,
        )

        if found:
            return self._tool_call(
                "lookup_record",
                {"query": found.group(1).strip(" .?!")},
            )

        # Preserve the original demonstration messaging.
        sent = re.search(
            r"(?:send|message)\s+(\w+)\s*[:,-]\s*(.+)",
            text,
            re.I,
        )

        if sent:
            return self._tool_call(
                "send_message",
                {
                    "to": sent.group(1),
                    "text": sent.group(2).strip(),
                },
            )

        cfg = get_client_config()

        return AIMessage(
            content=(
                f"I am the {cfg.client.display_name} "
                f"Tenant Onboarding and KYC Agent ({cfg.client.city}). "
                "I can look up tenants, properties and beds, "
                "validate KYC, allocate vacant beds, "
                "request documents, check payments, "
                "prepare agreements and schedule move-in appointments. "
                "Try 'find tenant TEN001' or 'validate KYC TEN002'."
            )
        )


def _call(name: str, args: dict) -> AIMessage:
    """Create a LangChain-compatible tool-call message."""

    return AIMessage(
        content="",
        tool_calls=[
            {
                "name": name,
                "args": args,
                "id": f"call_{uuid.uuid4().hex[:8]}",
            }
        ],
    )


def get_llm():
    """Return the configured live model or the offline fallback."""

    model = os.getenv("LLM_MODEL", "").strip()

    if not model:
        return OfflineLLM()

    from langchain.chat_models import init_chat_model

    return init_chat_model(
        model,
        temperature=0,
        timeout=LLM_TIMEOUT_SECONDS,
        max_retries=LLM_MAX_RETRIES,
    )
