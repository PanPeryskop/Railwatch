import httpx
from pydantic import BaseModel

from railwatch.core.config import get_settings


class LLMError(Exception):
    pass


class ToolCall(BaseModel):
    name: str
    arguments: dict


class Reply(BaseModel):
    content: str
    tool_calls: list[ToolCall]
    tokens_in: int
    tokens_out: int


class LLM:
    def __init__(self) -> None:
        settings = get_settings()
        self.model = settings.llm_model
        self.client = httpx.AsyncClient(base_url=settings.ollama_url, timeout=settings.llm_timeout_s)

    async def close(self) -> None:
        await self.client.aclose()

    async def models(self) -> list[str]:
        response = await self.client.get("/api/tags")
        response.raise_for_status()
        return [model["name"] for model in response.json()["models"]]

    async def chat(self, messages: list[dict], tools: list[dict] | None = None, format: dict | None = None) -> Reply:
        body = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "think": False,
            "keep_alive": "30m",
            "options": {"temperature": 0.1, "num_ctx": 16384},
        }
        if tools:
            body["tools"] = tools
        if format:
            body["format"] = format
        data = await self.post("/api/chat", body)
        message = data["message"]
        return Reply(
            content=message.get("content", ""),
            tool_calls=[ToolCall(**call["function"]) for call in message.get("tool_calls") or []],
            tokens_in=data.get("prompt_eval_count", 0),
            tokens_out=data.get("eval_count", 0),
        )

    async def post(self, path: str, body: dict) -> dict:
        error = None
        for _ in range(2):
            try:
                response = await self.client.post(path, json=body)
                response.raise_for_status()
                return response.json()
            except httpx.HTTPStatusError as e:
                error = e.response.text
            except httpx.HTTPError as e:
                error = repr(e)
        raise LLMError(f"Ollama: {error}")
