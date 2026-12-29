
"""HTTP API for the PG onboarding agent."""

import os
from pathlib import Path
from threading import RLock

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi import Request
from langchain_core.messages import (
    AIMessage,
    HumanMessage,
    ToolMessage,
)
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    field_validator,
)

from app.config import get_client_config
from app.guardrails import (
    MAX_MESSAGE_LENGTH,
    MAX_THREAD_ID_LENGTH,
    validate_user_input,
    validate_thread_id,
)

from app.observability import (
    record_output,
    shutdown_langfuse,
    trace_agent_run,
    tracing_config,
)

from app.demo_security import enabled as demo_enabled, protect, thread_id as scoped_thread_id

if os.getenv("RENDER", "").lower() == "true":
    os.environ["LLM_MODEL"] = ""
    os.environ["LANGFUSE_TRACING_ENABLED"] = "false"
    os.environ["LANGSMITH_TRACING"] = "false"
    os.environ["LANGCHAIN_TRACING_V2"] = "false"

from app.error_handlers import register_error_handlers
from app.graph import build_graph
from app.prompts.output_schema import (
    AgentResponse,
    ResponseStatus,
)


load_dotenv()

app = FastAPI(title="Agent API")
app.middleware("http")(protect)
register_error_handlers(app)

STATIC_DIR = Path(__file__).resolve().parent / "static"

app.mount(
    "/static",
    StaticFiles(directory=STATIC_DIR),
    name="static",
)


@app.get("/", include_in_schema=False)
def web_chat():
    """Serve the local web chat channel."""

    return FileResponse(
        STATIC_DIR / "index.html",
        media_type="text/html",
        headers={"Cache-Control": "no-store"},
    )

graph = build_graph()

operation_lock = RLock()


class ChatIn(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        strict=True,
    )

    @field_validator("thread_id")
    @classmethod
    def check_thread_id(cls, value):
        error = validate_thread_id(value)

        if error:
            raise ValueError(error)

        return value

    @field_validator("message")
    @classmethod
    def check_message(cls, value):
        error = validate_user_input(value)

        if error:
            raise ValueError(error)

        return value

    thread_id: str = Field(
        min_length=1,
        max_length=MAX_THREAD_ID_LENGTH,
    )

    message: str = Field(
        min_length=1,
        max_length=MAX_MESSAGE_LENGTH,
    )


class ApproveIn(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        strict=True,
    )

    @field_validator("thread_id")
    @classmethod
    def check_thread_id(cls, value):
        error = validate_thread_id(value)

        if error:
            raise ValueError(error)

        return value

    thread_id: str = Field(
        min_length=1,
        max_length=MAX_THREAD_ID_LENGTH,
    )

    @field_validator("tool_call_id")
    @classmethod
    def check_tool_call_id(cls, value):
        if value is None:
            return value

        if not value.strip():
            raise ValueError("Tool call ID cannot be empty.")

        if any(ord(char) < 32 or ord(char) == 127 for char in value):
            raise ValueError("Tool call ID contains invalid characters.")

        return value

    approve: StrictBool

    tool_call_id: str | None = Field(
        default=None,
        min_length=1,
        max_length=200,
    )


def make_config(thread_id):
    """Build the graph configuration for a conversation."""

    return {
        "configurable": {
            "thread_id": thread_id
        }
    }


def format_response(state):
    """Preserve existing API fields and add structured output."""

    return {
        "reply": state["messages"][-1].content,
        "pending_action": state.get("pending_action"),
        "structured_response": state.get(
            "structured_response"
        ),
    }


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/client")
def client_profile():
    """Return non-secret active client configuration metadata."""
    return get_client_config().public_summary()


@app.on_event("shutdown")
def shutdown_tracing():
    """Export any queued Langfuse spans before the server exits."""

    shutdown_langfuse()


@app.post("/chat")
def chat(body: ChatIn, request: Request):
    with operation_lock:
        if demo_enabled():
            body = body.model_copy(update={"thread_id": scoped_thread_id(
                request.state.demo_session, body.thread_id
            )})
        return _chat_locked(body)


def _chat_locked(body: ChatIn):
    config = make_config(body.thread_id)

    current_state = graph.get_state(config).values

    # Prevent new requests from replacing pending actions.
    if current_state.get("pending_action"):
        raise HTTPException(
            status_code=409,
            detail=(
                "An action is awaiting approval. "
                "Approve or reject it before continuing."
            ),
        )

    with trace_agent_run(
        name="handle-chat-turn",
        thread_id=body.thread_id,
        route="/chat",
        input_data={"message": body.message},
    ) as observation:
        out = graph.invoke(
            {
                "messages": [
                    HumanMessage(content=body.message)
                ],
                "approved": False,
            },
            tracing_config(config),
        )
        response = format_response(out)
        record_output(
            observation,
            {
                "reply": response["reply"],
                "pending_action": (
                    response["pending_action"]["name"]
                    if response["pending_action"]
                    else None
                ),
            },
        )

    return response


@app.post("/approve")
def approve(body: ApproveIn, request: Request):
    with operation_lock:
        if demo_enabled():
            body = body.model_copy(update={"thread_id": scoped_thread_id(
                request.state.demo_session, body.thread_id
            )})
        return _approve_locked(body)


def _approve_locked(body: ApproveIn):
    config = make_config(body.thread_id)

    current_state = graph.get_state(config).values

    pending = current_state.get("pending_action")

    # Approval is only valid when an action is pending.
    if not pending:
        raise HTTPException(
            status_code=409,
            detail="No action is awaiting approval.",
        )

    # Bind browser approval to the displayed tool call.
    if (
        body.tool_call_id is not None
        and body.tool_call_id != pending.get("id")
    ):
        raise HTTPException(
            status_code=409,
            detail="The approval does not match the pending action.",
        )

    messages = current_state.get("messages", [])

    last = messages[-1] if messages else None

    # Verify that the pending action matches the latest call.
    if (
        not isinstance(last, AIMessage)
        or len(last.tool_calls) != 1
        or last.tool_calls[0] != pending
    ):
        raise HTTPException(
            status_code=409,
            detail="The pending approval is no longer valid.",
        )

    if not body.approve:
        previous_response = AgentResponse.model_validate(
            current_state["structured_response"]
        )

        cancellation_message = "Okay, I won't do that."

        cancelled_response = AgentResponse(
            intent=previous_response.intent,
            status=ResponseStatus.CANCELLED,
            tenant_id=previous_response.tenant_id,
            tools_used=previous_response.tools_used,
            requires_approval=False,
            pending_tool=None,
            message=cancellation_message,
            next_action=(
                "Submit another request when ready."
            ),
        )

        with trace_agent_run(
            name="resolve-pending-action",
            thread_id=body.thread_id,
            route="/approve",
            input_data={
                "action": pending["name"],
                "approved": False,
            },
        ) as observation:
            graph.update_state(
                config,
                {
                    "messages": [
                        ToolMessage(
                            content=(
                                "Tool execution cancelled "
                                "by human decision."
                            ),
                            tool_call_id=pending["id"],
                            name=pending["name"],
                            status="error",
                            artifact={"executed": False},
                        ),
                        AIMessage(
                            content=cancellation_message
                        ),
                    ],
                    "pending_action": None,
                    "approved": False,
                    "structured_response": (
                        cancelled_response.model_dump(
                            mode="json"
                        )
                    ),
                },
                as_node="finalize",
            )
            response = format_response(
                graph.get_state(config).values
            )
            record_output(
                observation,
                {"reply": response["reply"], "pending_action": None},
                status="cancelled",
            )

        return response

    # Resume the graph with human approval.
    graph.update_state(
        config,
        {"approved": True},
        as_node="agent",
    )

    with trace_agent_run(
        name="resolve-pending-action",
        thread_id=body.thread_id,
        route="/approve",
        input_data={
            "action": pending["name"],
            "approved": body.approve,
        },
    ) as observation:
        out = graph.invoke(None, tracing_config(config))
        response = format_response(out)
        record_output(
            observation,
            {"reply": response["reply"], "pending_action": None},
        )

    return response
