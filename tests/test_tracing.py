"""Day 15 regression tests for metadata-only tracing."""

from contextlib import contextmanager

import pytest
from langchain_core.messages import AIMessage, ToolMessage

from app import graph as graph_module
from app import observability, tracing


class FakeObservation:
    def __init__(self):
        self.updates = []
        self.trace_id = "trace-id"

    def update(self, *args, **kwargs):
        self.updates.append(args[0] if args else kwargs)


class FakeClient:
    def __init__(self):
        self.observation = FakeObservation()
        self.start_kwargs = None

    @contextmanager
    def start_as_current_observation(self, **kwargs):
        self.start_kwargs = kwargs
        yield self.observation


@contextmanager
def fake_observe(observation):
    yield observation


def test_safe_metadata_rejects_private_payloads():
    assert tracing.safe_metadata({
        "operation": "chat",
        "message": "private KYC content",
        "thread_id": "private-thread",
        "tool_args": {"tenant_id": "TEN001"},
        "credentials": "secret",
    }) == {"operation": "chat"}


def test_observe_uses_only_metadata_fields(monkeypatch):
    client = FakeClient()
    monkeypatch.setattr(
        tracing,
        "get_tracing_client",
        lambda: client,
    )

    with tracing.observe(
        "api.chat",
        metadata={
            "operation": "chat",
            "message": "never export this",
        },
    ) as observation:
        observation.update({
            "status": "completed",
            "reply": "never export this either",
        })

    assert "input" not in client.start_kwargs
    assert client.start_kwargs["metadata"] == {"operation": "chat"}
    assert client.observation.updates == [
        {"metadata": {"status": "completed"}}
    ]


def test_tracing_is_disabled_without_explicit_opt_in(monkeypatch):
    monkeypatch.setenv("LANGFUSE_TRACING_ENABLED", "false")
    assert tracing.tracing_enabled() is False


def test_evaluation_context_is_safe_and_restored():
    assert tracing.evaluation_metadata() == {}

    with tracing.evaluation_trace_context("E01", 2):
        assert tracing.evaluation_metadata() == {
            "synthetic": True,
            "day": 15,
            "case_id": "E01",
            "step": 2,
        }

    assert tracing.evaluation_metadata() == {}


def test_unknown_api_route_creates_no_unknown_trace(monkeypatch):
    calls = []

    @contextmanager
    def observe_spy(*args, **kwargs):
        calls.append((args, kwargs))
        yield FakeObservation()

    monkeypatch.setattr(observability, "observe", observe_spy)

    with observability.trace_agent_run(
        name="ignored",
        thread_id="private-thread",
        route="/not-a-route",
        input_data={"message": "private"},
    ) as observation:
        assert observation is None

    assert calls == []


def test_cancelled_api_trace_is_not_recorded_as_completed():
    observation = FakeObservation()

    observability.record_output(
        observation,
        {"pending_action": None},
        status="cancelled",
    )

    assert observation.updates == [{
        "status": "cancelled",
        "pending_approval": False,
    }]


def test_read_only_approval_is_completed_not_approved(monkeypatch):
    observation = FakeObservation()
    monkeypatch.setattr(
        graph_module,
        "observe",
        lambda *args, **kwargs: fake_observe(observation),
    )

    @graph_module.trace_graph_node("approval")
    def read_only(_state):
        return {"pending_action": None}

    read_only({
        "messages": [AIMessage(content="", tool_calls=[{
            "name": "lookup_tenant",
            "args": {},
            "id": "call_1",
        }])],
        "approved": False,
    })

    assert observation.updates[-1]["status"] == "completed"


def test_human_approval_has_approved_trace_status(monkeypatch):
    observation = FakeObservation()
    monkeypatch.setattr(
        graph_module,
        "observe",
        lambda *args, **kwargs: fake_observe(observation),
    )

    @graph_module.trace_graph_node("approval")
    def approved_action(_state):
        return {"pending_action": None}

    approved_action({
        "messages": [AIMessage(content="", tool_calls=[{
            "name": "send_message",
            "args": {},
            "id": "call_1",
        }])],
        "approved": True,
    })

    assert observation.updates[-1]["status"] == "approved"


def test_tool_error_result_is_counted_as_an_error(monkeypatch):
    observation = FakeObservation()
    monkeypatch.setattr(
        graph_module,
        "observe",
        lambda *args, **kwargs: fake_observe(observation),
    )

    result = ToolMessage(
        content="tool failed",
        tool_call_id="call_1",
        name="lookup_tenant",
        status="error",
    )

    assert graph_module.trace_tool_call(
        None,
        lambda _request: result,
    ) is result
    assert observation.updates[-1]["status"] == "error"
    assert observation.updates[-1]["error_count"] == 1


def test_structured_tool_error_is_counted_without_exporting_content(monkeypatch):
    observation = FakeObservation()
    monkeypatch.setattr(
        graph_module, "observe",
        lambda *args, **kwargs: fake_observe(observation),
    )
    result = ToolMessage(
        content='{"error":"private detail"}',
        tool_call_id="call_1", name="lookup_tenant",
    )
    graph_module.trace_tool_call(None, lambda _request: result)
    assert observation.updates[-1]["status"] == "error"
    assert "private detail" not in str(observation.updates)


def test_tool_exception_is_recorded_and_reraised(monkeypatch):
    observation = FakeObservation()
    monkeypatch.setattr(
        graph_module,
        "observe",
        lambda *args, **kwargs: fake_observe(observation),
    )

    with pytest.raises(RuntimeError):
        graph_module.trace_tool_call(
            None,
            lambda _request: (_ for _ in ()).throw(
                RuntimeError("synthetic failure")
            ),
        )

    assert observation.updates[-1]["status"] == "error"
    assert observation.updates[-1]["error_type"] == "RuntimeError"


def test_sdk_export_is_metadata_only_and_nested(monkeypatch):
    from langfuse import Langfuse
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

    monkeypatch.setenv("LANGFUSE_TRACING_ENABLED", "true")
    exporter = InMemorySpanExporter()
    client = Langfuse(
        public_key="pk-lf-local-test", secret_key="sk-lf-local-test",
        base_url="https://cloud.langfuse.com", tracer_provider=TracerProvider(),
        span_exporter=exporter, flush_at=1, tracing_enabled=True,
    )
    monkeypatch.setattr(tracing, "get_tracing_client", lambda: client)
    with tracing.evaluation_trace_context("E01", 2):
        with tracing.observe("api.chat", as_type="agent", metadata={
            "operation": "chat", "message": "private-message",
            "thread_id": "private-thread", "secret": "private-secret",
        }) as root:
            with tracing.observe("graph.tool", as_type="tool", metadata={
                "node": "tools", "args": "private-arguments",
            }) as child:
                child.update({"status": "error", "error_count": 1})
            root.update({"status": "completed"})
    client.flush()
    spans = exporter.get_finished_spans()
    client.shutdown()
    assert len(spans) == 2
    root_span = next(s for s in spans if s.name == "pg02.api.chat")
    child_span = next(s for s in spans if s.name == "pg02.graph.tool")
    assert child_span.parent.span_id == root_span.context.span_id
    assert root_span.attributes["langfuse.trace.name"] == "pg02.api.chat"
    exported = str([(s.name, dict(s.attributes), s.events) for s in spans])
    assert all(secret not in exported for secret in (
        "private-message", "private-thread", "private-secret", "private-arguments",
    ))
    assert "langfuse.observation.input" not in exported
    assert "langfuse.observation.output" not in exported
    assert 'E01' in exported and 'synthetic' in exported and 'step' in exported
    assert 'error' in exported
