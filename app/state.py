
"""Shared state for the PG onboarding agent."""

from typing import Annotated, Any, TypedDict

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages


class AgentState(TypedDict, total=False):
    messages: Annotated[list[BaseMessage], add_messages]

    pending_action: dict[str, Any] | None

    approved: bool

    structured_response: dict[str, Any]
