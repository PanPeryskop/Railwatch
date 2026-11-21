import asyncio
from datetime import date, time

import typer

from railwatch.core.logging import setup_logging
from railwatch.models import Filters, Station, WatchJob
from railwatch.providers import get_provider
from railwatch.services.runner import run_job

app = typer.Typer(no_args_is_help=True, callback=setup_logging)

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
