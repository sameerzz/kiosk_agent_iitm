import json
from typing import Annotated, Literal

from langchain_core.messages import SystemMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode
from typing_extensions import TypedDict

from model import get_llm
from prompts import SYSTEM_PROMPT
from tools import get_tools


class KioskState(TypedDict):
    messages: Annotated[list, add_messages]
    session_id: str
    cart_id: str | None
    order_confirmed: bool
    availability_verified: bool
    nd_pending_steps: list[str]
    nd_completed_steps: list[str]
    d_pending_steps: list[str]
    d_completed_steps: list[str]
    payment_status: Literal["pending", "success", "failed"]
    cart_total: float


def initial_state(session_id: str) -> KioskState:
    return {
        "messages": [],
        "session_id": session_id,
        "cart_id": None,
        "cart_total": 0.0,
        "order_confirmed": False,
        "availability_verified": False,
        "nd_pending_steps": [
            "Take the Order and check availability and update cart",
            "Confirm the order"
        ],
        "nd_completed_steps": [],
        "d_pending_steps": [
            "Recheck product availability",
            "Request and verify payment",
            "Commit order to main tables",
            "Send email confirmation"
        ],
        "d_completed_steps": [],
        "payment_status": "pending"
    }


def agent_view(state: KioskState) -> dict:
    """Extract relevant state for the non-deterministic shopping agent."""
    return {
        "session_id": state["session_id"],
        "cart_id": state["cart_id"],
        "cart_total": state["cart_total"],
        "order_confirmed": state["order_confirmed"],
        "availability_verified": state["availability_verified"],
        "nd_pending_steps": state["nd_pending_steps"],
        "nd_completed_steps": state["nd_completed_steps"],
        "next_step": state["nd_pending_steps"][0] if state["nd_pending_steps"] else None
    }


def route_agent(state: KioskState):
    last_message = state["messages"][-1]

    if getattr(last_message, "tool_calls", None):
        return "tools"

    return END


checkpointer = InMemorySaver()


def build_graph(session_id):
    tools = get_tools(session_id)
    llm = get_llm(tools)
    tool_node = ToolNode(tools)

    def agent_node(state: KioskState):
        view = agent_view(state)

        step_1 = "Take the Order and check availability and update cart"
        step_2 = "Confirm the order"

        pending = state["nd_pending_steps"].copy()
        completed = state["nd_completed_steps"].copy()

        if pending:
            current_step = pending[0]

            if current_step == step_1 and view["cart_id"] and view["cart_total"] > 0:
                completed.append(pending.pop(0))

            elif current_step == step_2 and state["order_confirmed"]:
                completed.append(pending.pop(0))

        view = agent_view({
            **state,
            "nd_pending_steps": pending,
            "nd_completed_steps": completed
        })

        response = llm.invoke([
            SystemMessage(content=SYSTEM_PROMPT),
            SystemMessage(content=f"Current State: {json.dumps(view)}"),
            *state["messages"]
        ])

        return {
            "messages": [response],
            "nd_pending_steps": pending,
            "nd_completed_steps": completed
        }

    builder = StateGraph(KioskState)

    builder.add_node("agent", agent_node)
    builder.add_node("tools", tool_node)

    builder.add_edge(START, "agent")
    builder.add_conditional_edges("agent", route_agent, {
        "tools": "tools",
        END: END
    })
    builder.add_edge("tools", "agent")

    return builder.compile(checkpointer=checkpointer)
