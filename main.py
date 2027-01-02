import app
import sessions

user_id = input("User id (leave blank for guest): ").strip() or None
session_id = sessions.authenticate(user_id)
session = sessions.new_session(session_id)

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
