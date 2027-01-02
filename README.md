# Kiosk agent

A Google Colab notebook using LangGraph and SQLite for product lookup, cart updates and checkout.

Open [the notebook](https://colab.research.google.com/github/sameerzz/kiosk_agent_iitm/blob/main/demo/kiosk_agent.ipynb) in Colab. Upload `demo/kiosk.sqlite3` to the runtime under `/content`. The sample database contains four products.

Install the dependencies in a new cell with `%pip install langchain langchain-openai langgraph`. Configure Colab secrets named `OPENAI_API_KEY`, `GOOGLE_API_KEY` and `OPEN_ROUTER_API_KEY` for the key-loading cell. The notebook includes both OpenRouter and OpenAI examples. Model calls may incur charges.

## Run

```bash
pip install -r requirements.txt
```

Create a `.env` file at the repo root with the keys:

```
OPENAI_API_KEY=...
OPENROUTER_API_KEY=...
```

Start the API:

```bash
uvicorn api:api --reload
```

## Endpoints

- `POST /login` body `{"user_id": "..."}` (optional) -> sets `session_id` cookie, returns `{"session_id": ...}`.
- `POST /chat` body `{"message": "..."}` (session_id via cookie or body) -> `{"type": "message"|"interrupt", "content": ..., "session_id": ...}`.
- `POST /resume` body `{"answer": "..."}` -> resumes the confirmation interrupt, same response shape.

`session_id` is resolved from the request body, then the cookie, then a new guest session.
