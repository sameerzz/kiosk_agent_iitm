from langchain_core.messages import HumanMessage
from langgraph.types import Command


def run_turn(session, user_input=None, resume=None):
    if resume is not None:
        payload = Command(resume=resume)
    else:
        human = HumanMessage(content=user_input)
        payload = ({**session["state"], "messages": [human]}
                   if not session["started"] else {"messages": [human]})
        session["started"] = True
    return session["graph"].invoke(payload, config=session["config"])
