from graph import initial_state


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
