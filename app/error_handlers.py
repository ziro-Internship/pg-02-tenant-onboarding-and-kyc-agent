
"""Centralized HTTP error handling for the agent API."""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from langgraph.errors import GraphRecursionError


logger = logging.getLogger(__name__)


async def validation_error_handler(
    request: Request,
    exc: RequestValidationError,
):
    """Return validation errors without exposing raw input."""

    errors = []

    known_fields = {
        "body",
        "thread_id",
        "message",
        "approve",
        "tool_call_id",
    }

    for error in exc.errors():
        location = [
            part
            if isinstance(part, int) or part in known_fields
            else "unknown_field"
            for part in error.get("loc", [])
        ]

        errors.append(
            {
                "loc": location,
                "msg": error.get(
                    "msg",
                    "Invalid input.",
                ),
                "type": error.get(
                    "type",
                    "validation_error",
                ),
            }
        )

    return JSONResponse(
        status_code=422,
        content={"detail": errors},
    )


async def graph_recursion_error_handler(
    request: Request,
    exc: GraphRecursionError,
):
    """Handle workflows that exceed the graph execution limit."""

    logger.warning("Graph execution limit reached.")

    return JSONResponse(
        status_code=503,
        content={
            "detail": (
                "The agent could not complete the request "
                "within its execution limit. "
                "Check the operation status before continuing."
            )
        },
    )


async def unexpected_error_handler(
    request: Request,
    exc: Exception,
):
    """Return a safe response for unexpected failures."""

    logger.error(
        "Unexpected API failure: method=%s path=%s type=%s",
        request.method,
        request.url.path,
        type(exc).__name__,
    )

    return JSONResponse(
        status_code=500,
        content={
            "detail": (
                "An unexpected error occurred. "
                "Please contact support if the problem persists."
            )
        },
    )


def register_error_handlers(app: FastAPI):
    """Register centralized application error handlers."""

    app.add_exception_handler(
        RequestValidationError,
        validation_error_handler,
    )

    app.add_exception_handler(
        GraphRecursionError,
        graph_recursion_error_handler,
    )

    app.add_exception_handler(
        Exception,
        unexpected_error_handler,
    )
