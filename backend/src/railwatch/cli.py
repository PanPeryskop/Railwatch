import asyncio
from datetime import date, time
from pathlib import Path

import httpx
import typer

from railwatch.agent.compare import HEADER, compare_with_koleo
from railwatch.agent.llm import LLM
from railwatch.agent.loop import run_agent
from railwatch.core.logging import setup_logging
from railwatch.models import Filters, Station, WatchJob
from railwatch.providers import get_provider
from railwatch.services.runner import run_job

app = typer.Typer(no_args_is_help=True, callback=setup_logging)
llm_app = typer.Typer(no_args_is_help=True)
agent_app = typer.Typer(no_args_is_help=True)
app.add_typer(llm_app, name="llm")
app.add_typer(agent_app, name="agent")

DEFAULT_BRANDS = ["EIP", "EIC", "IC", "TLK"]


async def find_station(name: str) -> Station:
    provider = get_provider("koleo")
    try:
        found = await provider.find_stations(name)
    finally:
        await provider.close()
    if not found:
        raise typer.BadParameter(f"Nie znaleziono stacji: {name}")
    return found[0]


@app.command()
def stations(query: str, limit: int = 10) -> None:
    async def run() -> None:
        provider = get_provider("koleo")
        try:
            for station in (await provider.find_stations(query))[:limit]:
                print(f"{station.external_id:>8}  {station.name}")
        finally:
            await provider.close()

    asyncio.run(run())


@app.command()
def search(
    origin: str,
    destination: str,
    offset: int = 7,
    range_days: int = typer.Option(1, "--range"),
    brand: list[str] = typer.Option(DEFAULT_BRANDS),
    after: str = "00:00",
    before: str = "23:59",
) -> None:
    async def run() -> None:
        job = WatchJob(
            provider="koleo",
            origin=await find_station(origin),
            destination=await find_station(destination),
            offset_days=offset,
            date_range_days=range_days,
            filters=Filters(
                brands=brand,
                depart_after=time.fromisoformat(after),
                depart_before=time.fromisoformat(before),
            ),
        )
        print(f"{job.origin.name} → {job.destination.name}")
        for c in await run_job(job, date.today()):
            trains = ", ".join(f"{t.category} {t.number}" for t in c.trains)
            price = f"{c.price} zł" if c.price is not None else "-"
            print(f"{c.travel_date}  {c.departure:%H:%M} → {c.arrival:%H:%M}  {c.duration_min} min  {trains}  {price}")

    asyncio.run(run())


@app.command()
def serve(host: str = "127.0.0.1", port: int = 8000, reload: bool = False) -> None:
    import uvicorn

    uvicorn.run("railwatch.api.app:app", host=host, port=port, reload=reload)


@llm_app.command()
def check() -> None:
    async def run() -> None:
        llm = LLM()
        try:
            models = await llm.models()
        except httpx.HTTPError:
            print("Ollama nie działa, uruchom: ollama serve")
            raise typer.Exit(1)
        finally:
            await llm.close()
        if llm.model not in models:
            print(f"Brak modelu, uruchom: ollama pull {llm.model}")
            raise typer.Exit(1)
        print(f"OK: {llm.model}")

    asyncio.run(run())


@agent_app.command()
def explore(
    site: str = typer.Option(...),
    url: str = typer.Option(...),
    origin: str = typer.Option(..., "--from"),
    destination: str = typer.Option(..., "--to"),
    day: str = typer.Option(..., "--date"),
    max_steps: int = 30,
) -> None:
    session = asyncio.run(run_agent(site, url, origin, destination, date.fromisoformat(day), max_steps))
    for row in session.rows:
        print(f"{row.departure} → {row.arrival}  {row.transfers} przes.  {', '.join(row.trains)}  {row.price or '-'}")
    print(f"{session.status} {session.reason or ''}")
    print(f"{len(session.steps)} kroków, {session.seconds} s, tokeny {session.tokens_in}/{session.tokens_out}")
    print(session.directory)


@agent_app.command()
def compare(
    origin: str = typer.Option(..., "--from"),
    destination: str = typer.Option(..., "--to"),
    day: str = typer.Option(..., "--date"),
    out: Path | None = None,
) -> None:
    async def run() -> None:
        stations = [await find_station(origin), await find_station(destination)]
        result = await compare_with_koleo(*stations, date.fromisoformat(day))
        print(f"{HEADER}\n{result.markdown()}")
        print(result.session.reason or "")
        if out:
            if not out.exists():
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_text(f"{HEADER}\n", encoding="utf-8")
            with out.open("a", encoding="utf-8") as file:
                file.write(f"{result.markdown()}\n")

    asyncio.run(run())
