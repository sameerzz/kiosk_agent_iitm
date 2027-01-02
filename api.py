from fastapi import Cookie, FastAPI, Response
from pydantic import BaseModel

import app
import sessions

api = FastAPI()


class LoginRequest(BaseModel):
    user_id: str | None = None


class ChatRequest(BaseModel):
    message: str
    session_id: str | None = None


class ResumeRequest(BaseModel):
    answer: str
    session_id: str | None = None


def resolve_session_id(body_session_id, cookie_session_id):
    session_id = body_session_id or cookie_session_id
    if not session_id or session_id not in sessions.SESSIONS:
        session_id = sessions.authenticate()
    return session_id


def build_response(session_id, result):
    if result.get("__interrupt__"):
        return {
            "type": "interrupt",
            "content": result["__interrupt__"][0].value,
            "session_id": session_id,
        }
    return {
        "type": "message",
        "content": result["messages"][-1].content,
        "session_id": session_id,
    }


@api.post("/login")
def login(req: LoginRequest, response: Response):
    session_id = sessions.authenticate(req.user_id)
    response.set_cookie("session_id", session_id)
    return {"session_id": session_id}


@api.post("/chat")
def chat(req: ChatRequest, response: Response, session_id: str | None = Cookie(default=None)):
    session_id = resolve_session_id(req.session_id, session_id)
    session = sessions.get_session(session_id)
    result = app.run_turn(session, req.message)
    response.set_cookie("session_id", session_id)
    return build_response(session_id, result)


@api.post("/resume")
def resume(req: ResumeRequest, response: Response, session_id: str | None = Cookie(default=None)):
    session_id = resolve_session_id(req.session_id, session_id)
    session = sessions.get_session(session_id)
    result = app.run_turn(session, resume=req.answer)
    response.set_cookie("session_id", session_id)
    return build_response(session_id, result)
