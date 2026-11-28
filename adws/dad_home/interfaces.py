"""The jobs this app depends on. Concrete classes are named only in kit.py."""
from __future__ import annotations

from pathlib import Path
from typing import Protocol

from pydantic import BaseModel

from .models import Note, PlanItem, PlanState


class ICommandRunner(Protocol):
    def run(self, args: list[str], timeout: float = 15.0) -> tuple[int, str]: ...


class IPageSource(Protocol):
    """One read-only page of the app (Strategy)."""
    name: str

    def read(self) -> BaseModel: ...


class INoteStore(Protocol):
    def list(self) -> list[Note]: ...

    def save(self, note: Note) -> Note: ...

    def create(self, title: str) -> Note: ...


class IPlanStore(Protocol):
    def list(self) -> list[PlanItem]: ...

    def add(self, title: str, state: PlanState) -> PlanItem: ...

    def move(self, item_id: str, state: PlanState) -> PlanItem: ...


class ITranscriber(Protocol):
    def transcribe(self, audio: Path) -> str: ...


class ITaskActivity(Protocol):
    def read(self, name: str, after: int | None) -> dict: ...     # ValueError when `name` is not a task
