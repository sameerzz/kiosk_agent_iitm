import os

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

load_dotenv()

PROVIDER = "openai"  # "openai" or "openrouter"


class LLM:
    def __init__(self, tools=None):
        self._client = self._build()
        if tools:
            self._client = self._client.bind_tools(tools, parallel_tool_calls=False)

    def _build(self):
        if PROVIDER == "openrouter":
            return ChatOpenAI(
                base_url="https://openrouter.ai/api/v1",
                api_key=os.environ["OPENROUTER_API_KEY"],
                model="gpt-4o-mini",
            )
        return ChatOpenAI(model="gpt-4o-mini")

    def invoke(self, messages):
        return self._client.invoke(messages)


def get_llm(tools=None):
    return LLM(tools)

