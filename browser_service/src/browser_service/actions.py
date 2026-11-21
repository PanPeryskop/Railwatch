from typing import Literal

from playwright.async_api import Error as PlaywrightError
from playwright.async_api import Locator
from pydantic import BaseModel

from browser_service.guards import domain_allowed, has_captcha, is_blocked_click
from browser_service.locators import candidates
from browser_service.sessions import Session
from browser_service.snapshot import describe, snapshot


class Action(BaseModel):
    op: Literal["navigate", "click", "type", "press", "select", "scroll"]
    ref: str | None = None
    value: str | None = None
    url: str | None = None


class ActionResult(BaseModel):
    ok: bool
    error_kind: str | None = None
    error: str | None = None
    url_before: str
    url: str
    element: str | None = None
    locator_candidates: list[dict] = []
    screenshot: str | None = None
    snapshot: str


class ActionError(Exception):
    def __init__(self, kind: str, message: str) -> None:
        super().__init__(message)
        self.kind = kind
        self.message = message


def require(element: Locator | None) -> Locator:
    if element is None:
        raise ActionError("ref_required", "Ta akcja wymaga ref elementu")
    return element


async def perform(session: Session, action: Action, info: dict | None) -> None:
    page = session.page
    element = page.locator(f'[data-rw-ref="{action.ref}"]') if action.ref else None
    match action.op:
        case "navigate":
            if not action.url or not domain_allowed(action.url, session.allowed_domains):
                raise ActionError("domain_not_allowed", f"Dozwolone domeny: {', '.join(session.allowed_domains)}")
            await page.goto(action.url, wait_until="domcontentloaded")
        case "click":
            if is_blocked_click(info["name"] if info else ""):
                raise ActionError("blocked", "Tego elementu nie wolno klikać (zakup, płatność lub logowanie)")
            await require(element).click(timeout=5000)
        case "type":
            await require(element).fill("", timeout=5000)
            await require(element).press_sequentially(action.value or "", delay=50)
        case "press":
            if element:
                await element.press(action.value or "Enter", timeout=5000)
            else:
                await page.keyboard.press(action.value or "Enter")
        case "select":
            await require(element).select_option(label=action.value, timeout=5000)
        case "scroll":
            if element:
                await element.scroll_into_view_if_needed(timeout=5000)
            else:
                await page.mouse.wheel(0, -700 if action.value == "up" else 700)


async def settle(session: Session) -> None:
    page = session.page
    quiet_checks = 0
    for _ in range(40):
        await page.wait_for_timeout(250)
        quiet_checks = quiet_checks + 1 if not session.pending else 0
        if quiet_checks >= 3:
            break
    await page.wait_for_timeout(300)


async def screenshot(session: Session, op: str) -> str | None:
    session.step += 1
    path = session.artifacts_dir / f"{session.step:03d}-{op}.jpg"
    try:
        await session.page.screenshot(path=path, type="jpeg", quality=70)
    except PlaywrightError:
        return None
    return str(path)


async def act(session: Session, action: Action) -> ActionResult:
    page = session.page
    url_before = page.url
    info = None
    found = []
    error = None
    try:
        if action.ref:
            info = await describe(page, action.ref)
            if info is None:
                raise ActionError("ref_not_found", f"Nie ma elementu {action.ref}, użyj refów z ostatniego snapshotu")
            found = await candidates(page, action.ref, info)
        await perform(session, action, info)
    except ActionError as e:
        error = e
    except PlaywrightError as e:
        error = ActionError("action_failed", str(e).splitlines()[0])
    await settle(session)
    if error is None and await has_captcha(page):
        error = ActionError("captcha", "Wykryto CAPTCHA, przerwij")
    return ActionResult(
        ok=error is None,
        error_kind=error.kind if error else None,
        error=error.message if error else None,
        url_before=url_before,
        url=page.url,
        element=f'{info["role"]} "{info["name"]}"' if info else None,
        locator_candidates=found,
        screenshot=await screenshot(session, action.op),
        snapshot=await snapshot(page),
    )
