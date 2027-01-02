from itertools import count

from graph import build_graph, initial_state

SESSIONS = {
    "session_1": "user_alice",
    "session_2": "user_bob",
    "session_3": "user_carol",
}  # session_id -> user_id

_counter = count(4)


def authenticate(user_id=None):
    if user_id:
        for session_id, uid in SESSIONS.items():
            if uid == user_id:
                return session_id
        session_id = f"session_{next(_counter)}"
        SESSIONS[session_id] = user_id
        return session_id

    session_id = f"guest_{next(_counter)}"
    SESSIONS[session_id] = session_id
    return session_id


def get_customer_id(session_id):
    return SESSIONS.get(session_id)


def new_session(session_id):
    return {
        "session_id": session_id,
        "config": {"configurable": {"thread_id": session_id}},
        "state": initial_state(session_id),
        "graph": build_graph(session_id),
        "started": False,
    }


SESSION_OBJECTS = {}  # session_id -> session dict


def get_session(session_id):
    if session_id not in SESSION_OBJECTS:
        SESSION_OBJECTS[session_id] = new_session(session_id)
    return SESSION_OBJECTS[session_id]
