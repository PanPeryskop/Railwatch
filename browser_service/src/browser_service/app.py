import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from browser_service.actions import Action, ActionResult, act
from browser_service.sessions import HEADLESS, Session, SessionManager
from browser_service.snapshot import clean_html, snapshot

manager = SessionManager()


async def close_idle_sessions() -> None:
    while True:
        await asyncio.sleep(60)
        await manager.close_idle()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    await manager.start()
    task = asyncio.create_task(close_idle_sessions())
    yield
    task.cancel()
    await manager.stop()


app = FastAPI(title="Railwatch browser service", lifespan=lifespan)


class NewSession(BaseModel):
    allowed_domains: list[str]
    artifacts_dir: str | None = None


def get_session(session_id: str) -> Session:
    session = manager.get(session_id)
    if session is None:
        raise HTTPException(404, "Nie ma takiej sesji")
    session.touch()
    return session


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "sessions": len(manager.sessions), "headless": HEADLESS}


@app.post("/sessions")
async def create_session(body: NewSession) -> dict:
    if manager.is_full():
        raise HTTPException(429, "Za dużo otwartych sesji")
    session = await manager.create(body.allowed_domains, body.artifacts_dir)
    return {"session_id": session.id, "artifacts_dir": str(session.artifacts_dir)}


@app.delete("/sessions/{session_id}")
async def delete_session(session_id: str) -> dict:
    await manager.close(session_id)
    return {"ok": True}


@app.get("/sessions/{session_id}/snapshot")
async def get_snapshot(session_id: str, max_chars: int = 10000) -> dict:
    session = get_session(session_id)
    async with session.lock:
        return {"url": session.page.url, "text": await snapshot(session.page, max_chars)}


@app.post("/sessions/{session_id}/act")
async def post_action(session_id: str, action: Action) -> ActionResult:
    session = get_session(session_id)
    async with session.lock:
        return await act(session, action)


@app.get("/sessions/{session_id}/html")
async def get_html(session_id: str, ref: str | None = None, max_chars: int = 20000) -> dict:
    session = get_session(session_id)
    async with session.lock:
        html = await clean_html(session.page, ref)
    if html is None:
        raise HTTPException(404, f"Nie ma elementu {ref}")
    return {"html": html[:max_chars], "truncated": len(html) > max_chars}
