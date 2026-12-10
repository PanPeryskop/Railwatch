from pathlib import Path
from typing import Self

import httpx

from railwatch.core.config import get_settings


class Browser:
    def __init__(self, allowed_domains: list[str], artifacts_dir: Path) -> None:
        self.allowed_domains = allowed_domains
        self.artifacts_dir = artifacts_dir
        self.client = httpx.AsyncClient(base_url=get_settings().browser_service_url, timeout=120)
        self.path = ""

    async def __aenter__(self) -> Self:
        body = {"allowed_domains": self.allowed_domains, "artifacts_dir": str(self.artifacts_dir.resolve())}
        response = await self.client.post("/sessions", json=body)
        response.raise_for_status()
        self.path = f"/sessions/{response.json()['session_id']}"
        return self

    async def __aexit__(self, *error: object) -> None:
        await self.client.delete(self.path)
        await self.client.aclose()

    async def act(self, op: str, **args: str) -> dict:
        response = await self.client.post(f"{self.path}/act", json={"op": op, **args})
        response.raise_for_status()
        return response.json()

    async def html(self, ref: str | None = None, max_chars: int = 5000) -> str:
        params = {"max_chars": max_chars, **({"ref": ref} if ref else {})}
        response = await self.client.get(f"{self.path}/html", params=params)
        return response.json()["html"] if response.is_success else response.json()["detail"]
