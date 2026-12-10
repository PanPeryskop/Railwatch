from datetime import date
from decimal import Decimal

from pydantic import BaseModel

from railwatch.agent.loop import run_agent
from railwatch.agent.models import AgentSession, Row
from railwatch.models import Connection, Query, Station
from railwatch.providers.api.koleo import KoleoProvider


class Comparison(BaseModel):
    session: AgentSession
    api: int
    api_whole_day: int
    common: int
    prices_checked: int
    prices_equal: int

    @property
    def coverage(self) -> int:
        return round(100 * self.common / self.api) if self.api else 0

    def markdown(self) -> str:
        s = self.session
        return (
            f"| {s.started_at:%Y-%m-%d %H:%M} | {s.origin} -> {s.destination} | {s.travel_date} | {s.model} "
            f"| {s.status} | {len(s.rows)} | {self.api} ({self.api_whole_day}) | {self.common} ({self.coverage}%) "
            f"| {self.prices_equal}/{self.prices_checked} | {len(s.steps)} | {s.seconds} s "
            f"| {s.tokens_in}/{s.tokens_out} |"
        )


HEADER = (
    "| Kiedy | Trasa | Data | Model | Status | Agent | API w oknie (cały dzień) | Wspólne | Zgodne ceny "
    "| Kroki | Czas | Tokeny in/out |\n|---|---|---|---|---|---|---|---|---|---|---|---|"
)


def parse_price(text: str | None) -> Decimal | None:
    digits = "".join(c for c in (text or "").replace(",", ".") if c.isdigit() or c == ".")
    return Decimal(digits) if digits else None


def compare(session: AgentSession, connections: list[Connection]) -> Comparison:
    rows: dict[tuple[str, str], Row] = {(row.departure, row.arrival): row for row in session.rows}
    times = [row.departure for row in session.rows] or ["", ""]
    in_window = [c for c in connections if min(times) <= f"{c.departure:%H:%M}" <= max(times)]
    pairs = [
        (c.price, parse_price(rows[key].price))
        for c in in_window
        if (key := (f"{c.departure:%H:%M}", f"{c.arrival:%H:%M}")) in rows
    ]
    return Comparison(
        session=session,
        api=len(in_window),
        api_whole_day=len(connections),
        common=len(pairs),
        prices_checked=len(pairs),
        prices_equal=sum(api == agent for api, agent in pairs),
    )


async def compare_with_koleo(origin: Station, destination: Station, travel_date: date) -> Comparison:
    session = await run_agent("koleo.pl", "https://koleo.pl", origin.name, destination.name, travel_date)
    provider = KoleoProvider()
    try:
        query = Query(origin=origin, destination=destination, travel_date=travel_date)
        return compare(session, await provider.search(query))
    finally:
        await provider.close()
