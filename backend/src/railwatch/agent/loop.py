import logging
from collections import Counter
from datetime import date, datetime

import httpx
from pydantic import BaseModel, ValidationError

from railwatch.agent.browser import Browser
from railwatch.agent.dates import date_visible, describe_date
from railwatch.agent.llm import LLM, LLMError, ToolCall
from railwatch.agent.models import AgentSession, Row, Step
from railwatch.agent.prompts import build_messages, describe_step
from railwatch.agent.tools import BROWSER_ARGS, TOOLS, browser_args

log = logging.getLogger(__name__)

MAX_BAD_REPORTS = 3
REPEATS_TO_HINT = 3
REPEATS_TO_STOP = 5


class Report(BaseModel):
    rows: list[Row]


def report_errors(rows: list[Row], day: date, snapshot: str) -> str | None:
    if not date_visible(day, snapshot):
        return f"To nie są połączenia na {describe_date(day)}, ustaw datę i wyszukaj jeszcze raz"
    if not rows:
        return "Lista połączeń jest pusta"
    for row in rows:
        for value in (row.departure, row.arrival, row.price):
            if value and value not in snapshot:
                return f"Wartości {value} nie ma na stronie, przepisz dane dokładnie"
    return None


class Agent:
    def __init__(self, session: AgentSession, llm: LLM, browser: Browser) -> None:
        self.session = session
        self.llm = llm
        self.browser = browser
        self.snapshot = ""
        self.hint = ""
        self.repeats = Counter()
        self.bad_reports = 0

    async def run(self, max_steps: int) -> None:
        await self.browse(ToolCall(name="navigate", arguments={"url": self.session.start_url}))
        while self.session.status == "running":
            if len(self.session.steps) >= max_steps:
                self.session.finish("gave_up", f"Limit {max_steps} kroków")
                return
            await self.step()

    async def step(self) -> None:
        reply = await self.llm.chat(build_messages(self.session, self.snapshot, self.hint), TOOLS)
        self.session.tokens_in += reply.tokens_in
        self.session.tokens_out += reply.tokens_out
        self.hint = ""
        if not reply.tool_calls:
            self.add_step(ToolCall(name="brak narzędzia", arguments={}), error="Musisz wywołać jedno narzędzie")
            return
        call = reply.tool_calls[0]
        if call.name in BROWSER_ARGS:
            await self.browse(call)
        elif call.name == "get_html":
            self.add_step(call)
            self.hint = f"HTML elementu:\n{await self.browser.html(call.arguments.get('ref'))}"
        elif call.name == "report_results":
            await self.report(call)
        elif call.name == "give_up":
            self.add_step(call)
            self.session.finish("gave_up", call.arguments.get("reason"))
        else:
            self.add_step(call, error="Nie ma takiego narzędzia")

    async def browse(self, call: ToolCall) -> None:
        result = await self.browser.act(call.name, **browser_args(call.name, call.arguments))
        changed = result["snapshot"] != self.snapshot
        self.snapshot = result["snapshot"]
        self.add_step(
            call,
            error=result["error"],
            changed=changed,
            element=result["element"],
            locator_candidates=result["locator_candidates"],
            url_before=result["url_before"],
            url_after=result["url"],
            screenshot=result["screenshot"],
        )
        if result["error_kind"] == "captcha":
            self.session.finish("failed", result["error"])
            return
        values = [value for key, value in call.arguments.items() if key != "ref"]
        self.check_repeats(str((call.name, values, result["element"], self.snapshot)))

    def check_repeats(self, key: str) -> None:
        self.repeats[key] += 1
        if self.repeats[key] >= REPEATS_TO_STOP:
            self.session.finish("gave_up", "Agent powtarza tę samą akcję")
        elif self.repeats[key] >= REPEATS_TO_HINT:
            self.hint = "Powtarzasz tę samą akcję bez efektu. Zrób coś innego."

    async def report(self, call: ToolCall) -> None:
        try:
            rows = Report.model_validate(call.arguments).rows
            error = report_errors(rows, self.session.travel_date, self.snapshot)
        except ValidationError as e:
            error = "; ".join(f"{'.'.join(map(str, item['loc']))}: {item['msg']}" for item in e.errors()[:3])
        self.add_step(call, error=error)
        if error is None:
            self.session.rows = rows
            html = await self.browser.html(max_chars=2_000_000)
            (self.session.directory / "results.html").write_text(html, encoding="utf-8")
            self.session.finish("ok")
            return
        self.bad_reports += 1
        if self.bad_reports >= MAX_BAD_REPORTS:
            self.session.finish("failed", f"Błędny raport: {error}")

    def add_step(self, call: ToolCall, error: str | None = None, **details: object) -> None:
        step = Step(
            n=len(self.session.steps) + 1,
            tool=call.name,
            args=call.arguments,
            ok=error is None,
            error=error,
            **details,
        )
        self.session.steps.append(step)
        self.session.save()
        log.info(describe_step(step))


async def run_agent(
    site: str, start_url: str, origin: str, destination: str, travel_date: date, max_steps: int = 30
) -> AgentSession:
    llm = LLM()
    now = datetime.now()
    session = AgentSession(
        id=f"{now:%Y%m%d-%H%M%S}-{site}",
        site=site,
        start_url=start_url,
        origin=origin,
        destination=destination,
        travel_date=travel_date,
        model=llm.model,
        started_at=now,
    )
    session.save()
    try:
        async with Browser([site], session.directory) as browser:
            await Agent(session, llm, browser).run(max_steps)
    except httpx.ConnectError:
        session.finish("failed", "browser_service nie działa, uruchom: uv run browser-service")
    except (LLMError, httpx.HTTPError) as e:
        session.finish("failed", str(e) or repr(e))
    finally:
        await llm.close()
        session.save()
    return session
