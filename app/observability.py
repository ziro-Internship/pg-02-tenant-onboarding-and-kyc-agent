"""Compatibility layer for metadata-only agent observability."""

import re

from contextlib import contextmanager

from app.tracing import (
    observe,
    flush_traces,
)


_EMAIL_PATTERN = re.compile(
    r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b",
    re.IGNORECASE,
)

_PHONE_PATTERN = re.compile(
    r"(?<!\d)(?:\+?91[ -]?)?[6-9]\d{9}(?!\d)",
)

_AADHAAR_PATTERN = re.compile(
    r"(?<!\d)\d{4}[ -]?\d{4}[ -]?\d{4}(?!\d)",
)

_CARD_PATTERN = re.compile(
    r"(?<!\d)(?:\d[ -]?){13,19}(?!\d)",
)

_SENSITIVE_KEY_PARTS = (
    "password",
    "secret",
    "api_key",
    "authorization",
    "access_token",
    "refresh_token",
)


def redact_sensitive_data(value):
    """Retain the legacy redaction utility for compatibility.

    This utility is not used to authorize trace payloads.
    Trace payloads are restricted by the metadata allowlist.
    """

    if isinstance(value, str):
        value = _EMAIL_PATTERN.sub(
            "[REDACTED EMAIL]", value
        )

        value = _PHONE_PATTERN.sub(
            "[REDACTED PHONE]", value
        )

        value = _CARD_PATTERN.sub(
            "[REDACTED CARD]", value
        )

        return _AADHAAR_PATTERN.sub(
            "[REDACTED AADHAAR]", value
        )

    if isinstance(value, list):
        return [
            redact_sensitive_data(item)
            for item in value
        ]

    if isinstance(value, tuple):
        return tuple(
            redact_sensitive_data(item)
            for item in value
        )

    if isinstance(value, dict):
        return {
            key: (
                "[REDACTED]"
                if any(
                    part in str(key).lower()
                    for part in _SENSITIVE_KEY_PARTS
                )
                else redact_sensitive_data(item)
            )
            for key, item in value.items()
        }

    return value


def tracing_config(config):
    """Preserve graph configuration without raw-data callbacks."""

    return config


@contextmanager
def trace_agent_run(
    *,
    name,
    thread_id,
    route,
    input_data,
):
    """Create a metadata-only API observation."""

    operation = {
        "/chat": "chat",
        "/approve": "approve",
    }.get(route)

    # Unknown routes must not create unstable "unknown" trace names.
    if operation is None:
        yield None
        return

    metadata = {
        "operation": operation,
    }

    if operation == "approve":
        approved = input_data.get("approved")

        if isinstance(approved, bool):
            metadata["approved"] = approved

    observation_name = {
        "chat": "api.chat",
        "approve": "api.approve",
    }[operation]

    with observe(
        observation_name,
        as_type="agent",
        metadata=metadata,
    ) as observation:
        yield observation


def record_output(observation, output, *, status=None):
    """Export operational status without conversation content."""

    if observation is None:
        return

    pending = bool(output.get("pending_action"))

    if status not in {"completed", "cancelled"}:
        status = "pending" if pending else "completed"

    observation.update({
        "status": status,
        "pending_approval": pending,
    })


def shutdown_langfuse():
    """Flush observations at API shutdown.

    Process-wide resource shutdown is managed by app.tracing.
    """

    flush_traces()
