import json
import os
from typing import Annotated, Literal

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode
from langgraph.types import Command
from typing_extensions import TypedDict

from tools import TOOLS

load_dotenv()

PROVIDER = "openai"  # "openai" or "openrouter"

if PROVIDER == "openrouter":
    llm = ChatOpenAI(
        base_url="https://openrouter.ai/api/v1",
        api_key=os.environ["OPENROUTER_API_KEY"],
        model="gpt-4o-mini",
    )
else:
    llm = ChatOpenAI(model="gpt-4o-mini")

SYSTEM_PROMPT = """
You are a friendly food ordering assistant at a self-service kiosk.
Follow the pending steps in order and use completed steps to understand progress.

1. Take the order, identify products, check availability and update the cart.
2. Present the cart summary and ask for explicit customer confirmation.
3. Recheck availability after confirmation before proceeding to checkout.

Allow customers to modify their cart at any stage before checkout. Request confirmation again after modifications.
Use available tools to retrieve accurate information. Never invent product IDs, prices or availability.
Do not process payments, place orders or expose internal workflow details.
Keep responses concise and conversational.
"""


class KioskState(TypedDict):
    messages: Annotated[list, add_messages]
    customer_id: str
    cart_id: str | None
    order_confirmed: bool
    availability_verified: bool
    nd_pending_steps: list[str]
    nd_completed_steps: list[str]
    d_pending_steps: list[str]
    d_completed_steps: list[str]
    payment_status: Literal["pending", "success", "failed"]
    cart_total: float


def agent_view(state: KioskState) -> dict:
    """Extract relevant state for the non-deterministic shopping agent."""
    return {
        "customer_id": state["customer_id"],
        "cart_id": state["cart_id"],
        "cart_total": state["cart_total"],
        "order_confirmed": state["order_confirmed"],
        "availability_verified": state["availability_verified"],
        "nd_pending_steps": state["nd_pending_steps"],
        "nd_completed_steps": state["nd_completed_steps"],
        "next_step": state["nd_pending_steps"][0] if state["nd_pending_steps"] else None
    }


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

    response = llm_with_tools.invoke([
        SystemMessage(content=SYSTEM_PROMPT),
        SystemMessage(content=f"Current State: {json.dumps(view)}"),
        *state["messages"]
    ])

    return {
        "messages": [response],
        "nd_pending_steps": pending,
        "nd_completed_steps": completed
    }


llm_with_tools = llm.bind_tools(TOOLS, parallel_tool_calls=False)
tool_node = ToolNode(TOOLS)


def route_agent(state: KioskState):
    last_message = state["messages"][-1]

    if getattr(last_message, "tool_calls", None):
        return "tools"

    return END


builder = StateGraph(KioskState)

builder.add_node("agent", agent_node)
builder.add_node("tools", tool_node)

builder.add_edge(START, "agent")
builder.add_conditional_edges("agent", route_agent, {
    "tools": "tools",
    END: END
})
builder.add_edge("tools", "agent")

checkpointer = InMemorySaver()
graph = builder.compile(checkpointer=checkpointer)


def initial_state(customer_id: str) -> KioskState:
    return {
        "messages": [],
        "customer_id": customer_id,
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


GUESTS = ["guest_1", "guest_2", "guest_3"]
CUSTOMER_ID = GUESTS[0]


def new_session():
    customer_id = CUSTOMER_ID
    session_id = customer_id
    return {
        "customer_id": customer_id,
        "session_id": session_id,
        "config": {"configurable": {"thread_id": session_id}},
        "state": initial_state(customer_id),
        "started": False,
    }


def run_turn(session, user_input=None, resume=None):
    if resume is not None:
        payload = Command(resume=resume)
    else:
        human = HumanMessage(content=user_input)
        payload = ({**session["state"], "messages": [human]}
                   if not session["started"] else {"messages": [human]})
        session["started"] = True
    return graph.invoke(payload, config=session["config"])
