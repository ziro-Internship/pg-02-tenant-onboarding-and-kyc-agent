
"""LangGraph workflow for the PG onboarding agent."""

import json
import logging
from pathlib import Path

from langchain_core.messages import (
    AIMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.prebuilt import ToolNode

from app.guardrails import (
    validate_user_input,
    validate_tool_call,
    is_financial_calculation_request,
)
from app.llm import get_llm
from app.prompts.response_builder import build_structured_response
from app.state import AgentState
from app.tools import NEEDS_APPROVAL, TOOLS


logger = logging.getLogger(__name__)


def handle_tool_error(exc: Exception) -> str:
    """Return a safe message for tool execution failures."""

    logger.warning(
        "Tool execution failed: type=%s",
        type(exc).__name__,
    )

    return (
        "The tool could not complete the operation. "
        "Check the operation status before trying again."
    )


SYSTEM_PROMPT = (
    Path(__file__).parent / "prompts" / "system.md"
).read_text(encoding="utf-8")


def build_graph(llm=None, checkpointer=None):
    """Build the agent graph with structured response finalization."""

    model = (llm or get_llm()).bind_tools(TOOLS)
    registry = {tool.name: tool for tool in TOOLS}

    def agent(state: AgentState):
        last = state["messages"][-1]

        if isinstance(last, HumanMessage):
            error = validate_user_input(last.content)

            if error:
                return {
                    "messages": [AIMessage(content=error)],
                    "approved": False,
                }

            if is_financial_calculation_request(last.content):
                return {
                    "messages": [
                        AIMessage(
                            content=(
                                "Financial calculations are not "
                                "supported by this agent. "
                                "Provide an exact verified amount."
                            )
                        )
                    ],
                    "approved": False,
                }

        reply = model.invoke(
            [
                SystemMessage(content=SYSTEM_PROMPT),
                *state["messages"],
            ]
        )

        return {"messages": [reply]}

    def after_agent(state: AgentState):
        last = state["messages"][-1]

        if isinstance(last, AIMessage) and last.tool_calls:
            return "approval"

        return "finalize"

    def approval(state: AgentState):
        calls = state["messages"][-1].tool_calls

        risky = [
            call
            for call in calls
            if call["name"] in NEEDS_APPROVAL
        ]

        pending = state.get("pending_action")

        user_text = next(
            (
                message.content
                for message in reversed(state["messages"])
                if isinstance(message, HumanMessage)
            ),
            "",
        )

        errors = [
            validate_tool_call(
                call,
                registry,
                user_text,
            )
            for call in calls
        ]

        if any(errors):
            return {
                "messages": [
                    *[
                        ToolMessage(
                            content=(
                                "Tool execution blocked: "
                                + (error or "Invalid tool-call batch.")
                            ),
                            tool_call_id=call["id"],
                            name=call["name"],
                            status="error",
                            artifact={"executed": False},
                        )
                        for call, error in zip(calls, errors)
                    ],
                    AIMessage(
                        content=(
                            "Tool request rejected by guardrails: "
                            + "; ".join(
                                error for error in errors if error
                            )
                        )
                    ),
                ],
                "pending_action": None,
                "approved": False,
            }

        # Reject batches containing an approval-required
        # action alongside any other tool call.
        if risky and len(calls) != 1:
            return {
                "messages": [
                    *[
                        ToolMessage(
                            content=(
                                "Tool execution blocked: "
                                "unsafe approval batch."
                            ),
                            tool_call_id=call["id"],
                            name=call["name"],
                            status="error",
                            artifact={"executed": False},
                        )
                        for call in calls
                    ],
                    AIMessage(
                        content=(
                            "Unsafe tool-call batch rejected. "
                            "Please request one approval-required "
                            "action at a time."
                        )
                    ),
                ],
                "pending_action": None,
                "approved": False,
            }

        if risky:
            requested = risky[0]

            # Approval must match the exact pending call.
            valid_approval = (
                state.get("approved") is True
                and pending is not None
                and pending == requested
            )

            if not valid_approval:
                return {
                    "pending_action": requested,
                    "approved": False,
                }

        # Consume approval before executing tools.
        return {
            "pending_action": None,
            "approved": False,
        }

    def after_approval(state: AgentState):
        if state.get("pending_action"):
            return "finalize"

        last = state["messages"][-1]

        if isinstance(last, AIMessage) and last.tool_calls:
            return "tools"

        return "finalize"

    def finalize(state: AgentState):
        response = build_structured_response(state)

        return {
            "structured_response": response.model_dump(
                mode="json"
            )
        }

    # Initialize the graph.
    g = StateGraph(AgentState)

    # Register graph nodes.
    g.add_node("agent", agent)
    g.add_node("approval", approval)
    g.add_node(
        "tools",
        ToolNode(
            TOOLS,
            handle_tool_errors=handle_tool_error,
        ),
    )
    g.add_node("finalize", finalize)

    # Start with the agent node.
    g.add_edge(START, "agent")

    # Route agent responses.
    g.add_conditional_edges(
        "agent",
        after_agent,
        ["approval", "finalize"],
    )

    # Route approved, pending and rejected actions.
    g.add_conditional_edges(
        "approval",
        after_approval,
        ["tools", "finalize"],
    )

    # Return tool results to the agent.
    g.add_edge("tools", "agent")

    # Finish after structured response generation.
    g.add_edge("finalize", END)

    return g.compile(
        checkpointer=checkpointer or MemorySaver()
    )


if __name__ == "__main__":
    from dotenv import load_dotenv
    from langchain_core.messages import HumanMessage

    load_dotenv()

    graph = build_graph()

    config = {
        "configurable": {
            "thread_id": "cli"
        }
    }

    print("Type a message (Ctrl+C to stop).")

    while True:
        out = graph.invoke(
            {
                "messages": [
                    HumanMessage(content=input("> "))
                ]
            },
            config,
        )

        if out.get("pending_action"):
            print(
                f"Needs your approval: "
                f"{out['pending_action']}"
            )

            if input("Approve? (y/n) ").strip().lower() == "y":
                graph.update_state(
                    config,
                    {"approved": True},
                    as_node="agent",
                )

                out = graph.invoke(None, config)

            else:
                pending = out["pending_action"]

                graph.update_state(
                    config,
                    {
                        "messages": [
                            ToolMessage(
                                content="Tool execution cancelled.",
                                tool_call_id=pending["id"],
                                name=pending["name"],
                                status="error",
                                artifact={"executed": False},
                            ),
                            AIMessage(content="Okay, cancelled."),
                        ],
                        "pending_action": None,
                        "approved": False,
                    },
                    as_node="finalize",
                )

                print("Okay, cancelled.")
                continue

        print(
            json.dumps(
                out["structured_response"],
                indent=2,
                ensure_ascii=False,
            )
        )
