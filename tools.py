import json
from typing import Annotated, Literal

from langchain_core.messages import ToolMessage
from langchain_core.tools import InjectedToolCallId, tool
from langgraph.prebuilt import InjectedState
from langgraph.types import Command, interrupt
from pydantic import BaseModel, Field

import database


class ProductName(BaseModel):
    name: str | list[str] = Field(min_length=1, description="One or more product names")


class CartItem(BaseModel):
    product_id: str = Field(description="Unique product ID")
    action: Literal["add", "set", "subtract", "remove"]
    quantity: int = Field(default=1, ge=0, le=20)


class CartUpdate(BaseModel):
    items: list[CartItem] = Field(min_length=1)
    customer_id: Annotated[str, InjectedState("customer_id")]
    tool_call_id: Annotated[str, InjectedToolCallId]


class ViewCart(BaseModel):
    customer_id: str = Field(description="Unique customer ID")


@tool(args_schema=ProductName)
def find_product_id(name: str | list[str]) -> dict:
    """Match each requested name. Scores range from 0 to 1. Below 0.7, ID and product are null."""
    names = [name] if isinstance(name, str) else name
    return {"matches": database.find_products(names)}


@tool
def get_available_products() -> list[dict]:
    """List all active products in stock, with prices in paise."""
    return database.list_available_products()


@tool(args_schema=CartUpdate)
def update_cart(
    items: list[CartItem],
    customer_id: Annotated[str, InjectedState("customer_id")],
    tool_call_id: Annotated[str, InjectedToolCallId]
) -> Command:
    """Create or modify a shopping cart. Add, set, subtract or remove products."""
    result = database.update_cart(customer_id, [item.model_dump() for item in items])

    if "error" in result:
        return Command(update={
            "messages": [ToolMessage(
                content=result["error"],
                tool_call_id=tool_call_id
            )]
        })

    return Command(update={
        "cart_id": result["cart_id"],
        "cart_total": result["total_rupees"],
        "order_confirmed": False,
        "availability_verified": False,
        "nd_pending_steps": [
            "Take the Order and check availability and update cart",
            "Confirm the order"
        ],
        "nd_completed_steps": [],
        "messages": [
            ToolMessage(
                content=json.dumps(result),
                tool_call_id=tool_call_id
            )
        ]
    })


@tool(args_schema=ViewCart)
def view_cart(customer_id: str) -> dict:
    """View the customer's current shopping cart, products, quantities, prices and total."""
    return database.get_cart(customer_id)


@tool
def confirm_order(
    tool_call_id: Annotated[str, InjectedToolCallId]
) -> Command:
    """Ask the customer to confirm their order."""

    answer = interrupt("Confirm your order? (yes/no)")
    confirmed = str(answer).strip().lower() in ["yes", "y"]

    return Command(update={
        "order_confirmed": confirmed,
        "messages": [ToolMessage(
            content="Order confirmed." if confirmed else "Order not confirmed.",
            tool_call_id=tool_call_id
        )]
    })


TOOLS = [find_product_id, get_available_products, update_cart, view_cart, confirm_order]
