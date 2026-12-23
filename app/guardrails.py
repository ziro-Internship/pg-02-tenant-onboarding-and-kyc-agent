"""Deterministic input and tool execution guardrails."""

import re
from datetime import date

from pydantic import ValidationError


MAX_MESSAGE_LENGTH = 4000
MAX_OUTBOUND_MESSAGE_LENGTH = 2000
MAX_RECIPIENT_LENGTH = 100
MAX_QUERY_LENGTH = 1000
MAX_PAYMENT_AMOUNT = 1_000_000
MAX_THREAD_ID_LENGTH = 100

IDENTIFIER_PATTERNS = {
    "tenant_id": r"TEN[0-9]+",
    "property_id": r"PG[0-9]+",
    "bed_id": r"BED[0-9]+",
    "payment_id": r"PAY[0-9]+",
    "document_id": r"DOC[0-9]+",
}

ONBOARDING_STATUSES = {
    "KYC_PENDING",
    "KYC_APPROVED",
    "KYC_REJECTED",
    "BED_ALLOCATED",
    "PAYMENT_PENDING",
    "COMPLETED",
}


def validate_user_input(value):
    """Return an error for invalid user messages."""

    if not isinstance(value, str):
        return "Message must be text."

    if not value.strip():
        return "Message cannot be empty."

    if len(value) > MAX_MESSAGE_LENGTH:
        return "Message exceeds the maximum allowed length."

    if "\x00" in value:
        return "Message contains invalid characters."

    return None


def validate_thread_id(value):
    """Validate conversation identifiers."""

    if not isinstance(value, str):
        return "Thread ID must be text."

    if not value.strip():
        return "Thread ID cannot be empty."

    if len(value) > MAX_THREAD_ID_LENGTH:
        return "Thread ID is too long."

    if not re.fullmatch(r"[A-Za-z0-9_.-]+", value):
        return "Thread ID contains invalid characters."

    return None


def validate_identifier(field, value):
    """Validate project record identifiers."""

    pattern = IDENTIFIER_PATTERNS.get(field)

    if pattern is None:
        return None

    if not isinstance(value, str):
        return f"{field} must be text."

    if not re.fullmatch(
        pattern,
        value.strip(),
        re.I,
    ):
        return f"Invalid {field} format."

    return None


def validate_payment_amount(amount):
    """Accept only explicitly typed positive integer INR."""

    # bool is a subclass of int, so use an exact type check.
    if type(amount) is not int:
        return "Amount must be an integer."

    if amount <= 0:
        return "Amount must be greater than zero"

    if amount > MAX_PAYMENT_AMOUNT:
        return "Amount exceeds the configured safety limit."

    return None


def validate_outbound_message(recipient, text):
    """Validate simulated outbound messaging arguments."""

    if not isinstance(recipient, str):
        return "Recipient must be text."

    if not recipient.strip():
        return "Recipient cannot be empty."

    if len(recipient) > MAX_RECIPIENT_LENGTH:
        return "Recipient is too long."

    if any(ord(char) < 32 for char in recipient):
        return "Recipient contains invalid characters."

    if not isinstance(text, str):
        return "Message must be text."

    if not text.strip():
        return "Message cannot be empty."

    if len(text) > MAX_OUTBOUND_MESSAGE_LENGTH:
        return "Outbound message is too long."

    if "\x00" in text:
        return "Message contains invalid characters."

    return None


def explicit_payment_matches(text, args):
    """Require a user-supplied amount, not LLM arithmetic."""

    if not isinstance(text, str):
        return False

    match = re.fullmatch(
        r"collect\s+token\s+advance\s+"
        r"(TEN[0-9]+)\s+([0-9]{1,7})",
        text.strip().rstrip("?!").strip(),
        re.I,
    )

    if not match:
        return False

    tenant_id, amount = match.groups()

    return (
        tenant_id.upper() == args.get("tenant_id")
        and type(args.get("amount")) is int
        and int(amount) == args["amount"]
    )


def is_financial_calculation_request(text):
    """Identify supported patterns of arithmetic requests."""

    if not isinstance(text, str):
        return False

    financial_topic = re.search(
        r"\b(?:payment|payments|rent|deposit|"
        r"advance|amount|rupees|inr|fee|fees)\b|\u20b9",
        text,
        re.I,
    )

    calculation = re.search(
        r"\b(?:calculate|compute|multiply|divide|"
        r"subtract|percentage|discount|"
        r"plus|minus|total|sum|half)\b"
        r"|\d\s*[+*/%-]\s*\d",
        text,
        re.I,
    )

    return bool(financial_topic and calculation)


def validate_tool_call(call, registry, user_text=""):
    """Validate model-generated calls before approval."""

    name = call.get("name")
    args = call.get("args")

    if name not in registry:
        return "Unknown or unregistered tool."

    if not isinstance(args, dict):
        return "Tool arguments must be an object."

    schema = registry[name].get_input_schema()

    fields = set(schema.model_fields)

    if set(args) - fields:
        return "Unexpected tool arguments."

    try:
        schema.model_validate(args, strict=True)
    except ValidationError:
        return "Invalid or missing tool arguments."

    for field, value in args.items():
        if isinstance(value, str):
            if not value.strip():
                return f"{field} cannot be empty."

            if len(value) > MAX_MESSAGE_LENGTH:
                return f"{field} is too long."

            if "\x00" in value:
                return f"{field} contains invalid characters."

        error = validate_identifier(field, value)

        if error:
            return error

    if "query" in args:
        if len(args["query"]) > MAX_QUERY_LENGTH:
            return "Search query is too long."

    if name == "send_message":
        return validate_outbound_message(
            args["to"],
            args["text"],
        )

    if name == "collect_token_advance":
        error = validate_payment_amount(
            args["amount"]
        )

        if error:
            return error

        if not explicit_payment_matches(
            user_text,
            args,
        ):
            return (
                "Payment amount and tenant ID must "
                "be explicitly supplied by the user."
            )

    if name == "send_onboarding_update":
        if args["status"].strip().upper() not in (
            ONBOARDING_STATUSES
        ):
            return "Unsupported onboarding status."

    if name == "schedule_move_in":
        value = args["move_in_date"]

        if not re.fullmatch(
            r"[0-9]{4}-[0-9]{2}-[0-9]{2}",
            value,
        ):
            return "Invalid move-in date format."

        try:
            date.fromisoformat(value)
        except ValueError:
            return "Invalid move-in date."

    return None