import app
import sessions

session = sessions.new_session()

while True:
    user_input = input("\nCustomer: ")

    if user_input.lower() in ["exit", "quit"]:
        break

    result = app.run_turn(session, user_input)
    result["messages"][-1].pretty_print()

    while result.get("__interrupt__"):
        answer = input(f"{result['__interrupt__'][0].value} ")
        result = app.run_turn(session, resume=answer)
        result["messages"][-1].pretty_print()

    if result["order_confirmed"] and not result["nd_pending_steps"]:
        print("\nNon-deterministic workflow completed.")
        break
