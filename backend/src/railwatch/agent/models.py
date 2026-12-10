import json
from datetime import date, datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from railwatch.core.config import get_settings


class Row(BaseModel):
    departure: str = Field(pattern=r"^\d{2}:\d{2}$")
    arrival: str = Field(pattern=r"^\d{2}:\d{2}$")
    trains: list[str]
    transfers: int
    price: str | None = None


class Step(BaseModel):
    n: int
    tool: str
    args: dict
    ok: bool
    error: str | None = None
    changed: bool = True
    element: str | None = None
    locator_candidates: list[dict] = []
    url_before: str | None = None
    url_after: str | None = None
    screenshot: str | None = None


class AgentSession(BaseModel):
    id: str
    site: str
    start_url: str
    origin: str
    destination: str
    travel_date: date
    model: str
    status: Literal["running", "ok", "failed", "gave_up"] = "running"
    reason: str | None = None
    steps: list[Step] = []
    rows: list[Row] = []
    tokens_in: int = 0
    tokens_out: int = 0
    started_at: datetime
    finished_at: datetime | None = None

    @property
    def directory(self) -> Path:
        return get_settings().data_dir / "agent_sessions" / self.id

    @property
    def seconds(self) -> int:
        return int(((self.finished_at or datetime.now()) - self.started_at).total_seconds())

    def finish(self, status: str, reason: str | None = None) -> None:
        self.status = status
        self.reason = reason
        self.finished_at = datetime.now()

    def save(self) -> None:
        self.directory.mkdir(parents=True, exist_ok=True)
        trace = self.model_dump_json(indent=2, exclude={"rows"})
        rows = json.dumps([row.model_dump() for row in self.rows], indent=2, ensure_ascii=False)
        (self.directory / "trace.json").write_text(trace, encoding="utf-8")
        (self.directory / "result.json").write_text(rows, encoding="utf-8")
