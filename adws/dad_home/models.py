"""Every shape that crosses a boundary: page data, notes, plan items and an operation's answer."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, computed_field

PlanState = Literal["in_progress", "current", "completed"]
NOTE_ID = r"^[0-9]{8}-[0-9]{6}-[0-9a-f]{4}$"


class Answer(BaseModel):
    ok: bool
    line: str
    data: dict[str, Any] = Field(default_factory=dict)
    adw_id: str = ""


class Table(BaseModel):
    title: str
    columns: list[str]
    rows: list[list[str]] = Field(default_factory=list)
    empty: str = "Nothing to show."
    expandable: bool = False        # a row opens to show what its task is doing


class PageData(BaseModel):
    taken_at: str
    notice: str = ""
    tables: list[Table] = Field(default_factory=list)


class Gauge(BaseModel):
    name: str
    percent: float = Field(ge=0, le=100)
    detail: str


class MonitorData(BaseModel):
    taken_at: str
    gauges: list[Gauge]
    network: Table


class Note(BaseModel):
    note_id: str = Field(pattern=NOTE_ID)
    title: str = Field(default="Untitled", max_length=200)
    text: str = Field(default="", max_length=500_000)
    updated_at: str = ""


    @computed_field
    @property
    def revision(self) -> str:
        import hashlib
        import json
        return hashlib.sha256(json.dumps([self.note_id, self.title, self.text, self.updated_at],
                                         ensure_ascii=False).encode()).hexdigest()


class PlanItem(BaseModel):
    item_id: str = Field(pattern=r"^[0-9a-f]{8}$")
    title: str = Field(min_length=1, max_length=300)
    state: PlanState = "current"
    updated_at: str = ""


class HttpProbeResult(BaseModel):
    label: str
    status: int
    transport_error: str = ""
