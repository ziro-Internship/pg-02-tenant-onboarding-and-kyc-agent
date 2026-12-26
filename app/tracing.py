"""Optional, metadata-only Langfuse tracing for PG-02."""

import atexit
import logging
import os

from contextlib import contextmanager, ExitStack
from threading import RLock
from urllib.parse import urlparse

from dotenv import load_dotenv


logger = logging.getLogger(__name__)

_client = None
_lock = RLock()

_ALLOWED_HOSTS = {
    "cloud.langfuse.com",
    "us.cloud.langfuse.com",
    "jp.cloud.langfuse.com",
    "hipaa.cloud.langfuse.com",
}

_ALLOWED_FIELDS = {
    "status",
    "operation",
    "node",
    "model_type",
    "message_count",
    "tool_count",
    "pending_approval",
    "approved",
    "executed_count",
    "error_count",
    "error_type",
    "http_status",
    "synthetic",
    "day",
    "case_id",
    "step",
    "passed",
    "duration_ms",
}

_ALLOWED_TEXT_VALUES = {
    "success",
    "error",
    "completed",
    "pending",
    "blocked",
    "cancelled",
    "rejected",
    "approved",
    "failed",
    "started",
    "chat",
    "approve",
    "agent",
    "approval",
    "tools",
    "finalize",
    "offline",
    "live",
    "unknown",
}

_ALLOWED_ENVIRONMENTS = {
    "development",
    "staging",
    "production",
    "test",
}


def tracing_enabled() -> bool:
    """Tracing is disabled unless explicitly enabled."""

    load_dotenv()

    return (
        os.getenv(
            "LANGFUSE_TRACING_ENABLED",
            "false",
        ).strip().lower()
        in {"1", "true", "yes", "on"}
    )


def safe_metadata(values=None) -> dict:
    """Allow only restricted operational metadata."""

    if not isinstance(values, dict):
        return {}

    result = {}

    for key, value in values.items():
        if key not in _ALLOWED_FIELDS:
            continue

        if value is None or isinstance(value, (bool, int, float)):
            result[key] = value
            continue

        if not isinstance(value, str):
            continue

        if value in _ALLOWED_TEXT_VALUES:
            result[key] = value
            continue

        if key == "case_id":
            if (
                len(value) <= 12
                and value.startswith("E")
                and value[1:].isdigit()
            ):
                result[key] = value

        elif key == "error_type":
            if (
                len(value) <= 80
                and value.isidentifier()
            ):
                result[key] = value

    return result


def evaluation_metadata() -> dict:
    """Read only evaluator-provided correlation markers.

    The evaluator sets these process-scoped values around an individual
    synthetic request. They are never derived from API input or graph state.
    """

    values = {}
    case_id = os.getenv("PG02_EVAL_CASE_ID")

    if case_id:
        values["case_id"] = case_id

    if os.getenv("PG02_EVAL_SYNTHETIC") == "true":
        values["synthetic"] = True

    for field, variable in (
        ("day", "PG02_EVAL_DAY"),
        ("step", "PG02_EVAL_STEP"),
    ):
        value = os.getenv(variable, "")
        if value.isdigit():
            values[field] = int(value)

    return safe_metadata(values)


def combined_metadata(values=None) -> dict:
    """Merge safe evaluation markers with a local safe metadata payload."""

    return {
        **evaluation_metadata(),
        **safe_metadata(values),
    }


@contextmanager
def evaluation_trace_context(case_id, step):
    """Add safe evaluator correlation markers for one request only."""

    variables = {
        "PG02_EVAL_SYNTHETIC": "true",
        "PG02_EVAL_DAY": "15",
        "PG02_EVAL_CASE_ID": str(case_id),
        "PG02_EVAL_STEP": str(step),
    }
    previous = {
        key: os.environ.get(key)
        for key in variables
    }

    try:
        os.environ.update(variables)
        yield
    finally:
        for key, value in previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


def get_tracing_client():
    """Initialize the client lazily and only when enabled."""

    global _client

    if not tracing_enabled():
        return None

    with _lock:
        if _client is not None:
            return _client

        public_key = os.getenv(
            "LANGFUSE_PUBLIC_KEY", ""
        ).strip()

        secret_key = os.getenv(
            "LANGFUSE_SECRET_KEY", ""
        ).strip()

        base_url = (
            os.getenv("LANGFUSE_BASE_URL", "").strip()
            or os.getenv("LANGFUSE_HOST", "").strip()
        ).rstrip("/")

        if not all((public_key, secret_key, base_url)):
            logger.warning(
                "Tracing disabled: missing configuration."
            )
            return None

        parsed = urlparse(base_url)

        if (
            parsed.scheme != "https"
            or parsed.hostname not in _ALLOWED_HOSTS
            or parsed.netloc != parsed.hostname
            or parsed.path
            or parsed.query
            or parsed.fragment
        ):
            logger.warning(
                "Tracing disabled: invalid base URL."
            )
            return None

        try:
            from langfuse import Langfuse
            from opentelemetry.sdk.trace import TracerProvider

            provider = TracerProvider()

            environment = os.getenv(
                "LANGFUSE_TRACING_ENVIRONMENT",
                "development",
            ).strip().lower()

            if environment not in _ALLOWED_ENVIRONMENTS:
                environment = "development"

            _client = Langfuse(
                public_key=public_key,
                secret_key=secret_key,
                base_url=base_url,
                tracing_enabled=True,
                environment=environment,
                timeout=15,
                tracer_provider=provider,
                should_export_span=lambda span: (
                    span.name.startswith("pg02.")
                ),
            )

            return _client

        except Exception as exc:
            logger.warning(
                "Tracing initialization failed: type=%s",
                type(exc).__name__,
            )

            return None


class SafeObservation:
    """Restrict observation updates to safe metadata."""

    def __init__(self, observation=None):
        self._observation = observation

    @property
    def trace_id(self):
        if self._observation is None:
            return None

        return self._observation.trace_id

    def update(self, metadata=None):
        if self._observation is None:
            return

        try:
            self._observation.update(
                metadata=combined_metadata(metadata)
            )

        except Exception as exc:
            logger.warning(
                "Tracing update failed: type=%s",
                type(exc).__name__,
            )

    def record_error(self, exc):
        if self._observation is None:
            return

        try:
            self._observation.update(
                level="ERROR",
                status_message="Operation failed",
                metadata=combined_metadata({
                    "status": "error",
                    "error_type": type(exc).__name__,
                }),
            )

        except Exception:
            logger.warning(
                "Tracing error recording failed."
            )


@contextmanager
def observe(name, as_type="span", metadata=None):
    """Create an optional observation without changing agent results."""

    try:
        client = get_tracing_client()
    except Exception as exc:
        logger.warning("Tracing unavailable: type=%s", type(exc).__name__)
        client = None

    if client is None:
        yield SafeObservation()
        return

    stack = ExitStack()

    try:
        from langfuse import propagate_attributes
        from opentelemetry import trace

        if not trace.get_current_span().get_span_context().is_valid:
            stack.enter_context(propagate_attributes(trace_name=f"pg02.{name}"))
        observation = stack.enter_context(
            client.start_as_current_observation(
                name=f"pg02.{name}",
                as_type=as_type,
                metadata=combined_metadata(metadata),
            )
        )

    except Exception as exc:
        logger.warning(
            "Observation creation failed: type=%s",
            type(exc).__name__,
        )

        try:
            stack.close()
        except Exception:
            pass

        yield SafeObservation()
        return

    safe = SafeObservation(observation)

    try:
        yield safe

    except Exception as exc:
        safe.record_error(exc)
        raise

    finally:
        try:
            stack.close()

        except Exception as exc:
            logger.warning(
                "Observation close failed: type=%s",
                type(exc).__name__,
            )


def flush_traces():
    """Flush queued observations without creating a client."""

    with _lock:
        if _client is None:
            return

        try:
            _client.flush()

        except Exception as exc:
            logger.warning(
                "Trace flush failed: type=%s",
                type(exc).__name__,
            )


def shutdown_tracing():
    """Release tracing resources."""

    global _client

    with _lock:
        if _client is None:
            return

        client = _client
        _client = None

        try:
            client.flush()

        except Exception as exc:
            logger.warning(
                "Trace flush failed: type=%s",
                type(exc).__name__,
            )

        try:
            client.shutdown()

        except Exception as exc:
            logger.warning(
                "Trace shutdown failed: type=%s",
                type(exc).__name__,
            )


atexit.register(shutdown_tracing)
