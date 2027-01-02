from langchain_core.messages import HumanMessage
from langgraph.types import Command

import app

GUESTS = ["guest_1", "guest_2", "guest_3"]


def pick_guest() -> str:
    print("Select a guest:")
    for i, guest in enumerate(GUESTS, start=1):
        print(f"  {i}. {guest}")
    choice = input(f"Guest [1-{len(GUESTS)}] (default 1): ").strip()
    try:
        index = int(choice) - 1
        if 0 <= index < len(GUESTS):
            return GUESTS[index]
    except ValueError:
        pass
    return GUESTS[0]


customer_id = pick_guest()
config = {"configurable": {"thread_id": customer_id}}

initial_state = app.initial_state(customer_id)
first_turn = True

while True:
    user_input = input("\nCustomer: ")

    if user_input.lower() in ["exit", "quit"]:
        break

    message = HumanMessage(content=user_input)

    payload = (
        {**initial_state, "messages": [message]}
        if first_turn else {"messages": [message]}
    )

    first_turn = False

    try:
        result = app.run_turn(payload, config)

        result["messages"][-1].pretty_print()

        # Handle human-in-the-loop interrupts
        while result.get("__interrupt__"):
            question = result["__interrupt__"][0].value

            answer = input(f"{question} ")

            result = app.run_turn(Command(resume=answer), config)

            result["messages"][-1].pretty_print()

        if result["order_confirmed"] and not result["nd_pending_steps"]:
            print("\nNon-deterministic workflow completed.")
            break

    except Exception as e:
        print("Error:", e)
        break
