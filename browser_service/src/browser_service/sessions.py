import asyncio
import os
import time
import uuid
from pathlib import Path

from playwright.async_api import Browser, BrowserContext, Page, Playwright, Request, Route, async_playwright

from browser_service.guards import domain_allowed

HEADLESS = os.environ.get("BROWSER_HEADLESS", "1") != "0"
ARTIFACTS_DIR = Path(os.environ.get("BROWSER_ARTIFACTS_DIR", "data/artifacts"))
MAX_SESSIONS = 2
IDLE_SECONDS = 600


class Session:
    def __init__(self, context: BrowserContext, page: Page, allowed_domains: list[str], artifacts_dir: Path) -> None:
        self.id = uuid.uuid4().hex[:12]
        self.context = context
        self.page = page
        self.allowed_domains = allowed_domains
        self.artifacts_dir = artifacts_dir
        self.lock = asyncio.Lock()
        self.step = 0
        self.last_used = time.monotonic()
        self.pending: set[Request] = set()
        page.on("request", self.on_request)
        page.on("requestfinished", self.on_request_done)
        page.on("requestfailed", self.on_request_done)

    def on_request(self, request: Request) -> None:
        if request.resource_type in ("document", "xhr", "fetch"):
            self.pending.add(request)

    def on_request_done(self, request: Request) -> None:
        self.pending.discard(request)

    def touch(self) -> None:
        self.last_used = time.monotonic()


class SessionManager:
    def __init__(self) -> None:
        self.playwright: Playwright | None = None
        self.browser: Browser | None = None
        self.sessions: dict[str, Session] = {}

    async def start(self) -> None:
        self.playwright = await async_playwright().start()
        self.browser = await self.playwright.chromium.launch(headless=HEADLESS)

    async def stop(self) -> None:
        for session_id in list(self.sessions):
            await self.close(session_id)
        await self.browser.close()
        await self.playwright.stop()

    def is_full(self) -> bool:
        return len(self.sessions) >= MAX_SESSIONS

    async def create(self, allowed_domains: list[str], artifacts_dir: str | None) -> Session:
        context = await self.browser.new_context(
            locale="pl-PL",
            timezone_id="Europe/Warsaw",
            viewport={"width": 1366, "height": 900},
        )

        async def guard(route: Route) -> None:
            request = route.request
            is_main_navigation = request.is_navigation_request() and request.frame.parent_frame is None
            if is_main_navigation and not domain_allowed(request.url, allowed_domains):
                await route.abort("blockedbyclient")
            else:
                await route.continue_()

        await context.route("**/*", guard)
        page = await context.new_page()
        session = Session(context, page, allowed_domains, Path())
        session.artifacts_dir = Path(artifacts_dir) if artifacts_dir else ARTIFACTS_DIR / session.id
        session.artifacts_dir.mkdir(parents=True, exist_ok=True)
        self.sessions[session.id] = session
        return session

    def get(self, session_id: str) -> Session | None:
        return self.sessions.get(session_id)

    async def close(self, session_id: str) -> None:
        session = self.sessions.pop(session_id, None)
        if session:
            await session.context.close()

    async def close_idle(self) -> None:
        now = time.monotonic()
        for session_id, session in list(self.sessions.items()):
            if now - session.last_used > IDLE_SECONDS and not session.lock.locked():
                await self.close(session_id)
