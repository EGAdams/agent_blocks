"""The jobs this app depends on. Concrete classes are named only in kit.py."""
from __future__ import annotations

from pathlib import Path
from typing import Protocol

from pydantic import BaseModel

from .models import HttpProbeResult, Note, PlanItem, PlanState


class ICommandRunner(Protocol):
    def run(self, args: list[str], timeout: float = 15.0) -> tuple[int, str]: ...


class IPageSource(Protocol):
    """One read-only page of the app (Strategy)."""
    name: str

    def read(self) -> BaseModel: ...


class INoteStore(Protocol):
    def list(self) -> list[Note]: ...

    def save(self, note: Note, expected_revision: str | None = None) -> Note: ...

    def create(self, title: str, text: str = "") -> Note: ...

    def read(self, note_id: str, trashed: bool = False) -> Note: ...

    def trash(self, note_id: str, expected_revision: str) -> Note: ...

    def restore(self, note_id: str) -> Note: ...


class IPlanStore(Protocol):
    def list(self) -> list[PlanItem]: ...

    def add(self, title: str, state: PlanState) -> PlanItem: ...

    def move(self, item_id: str, state: PlanState) -> PlanItem: ...


class ITranscriber(Protocol):
    def transcribe(self, audio: Path) -> str: ...


class ITaskActivity(Protocol):
    def read(self, name: str, after: int | None) -> dict: ...     # ValueError when `name` is not a task


class IHttpStatusProbe(Protocol):
    def status(self, label: str, url: str) -> HttpProbeResult: ...
