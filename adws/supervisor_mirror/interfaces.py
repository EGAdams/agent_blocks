"""What the mirror is written against. Each adapter lives in adapters/; kit.py is the only file that names one."""
from __future__ import annotations

from contextlib import AbstractContextManager
from typing import Protocol

from .models import Beat, IncidentView, MirrorState, TracedRun


class IRunSource(Protocol):
    def newest_seq(self) -> int: ...
    def ended_after(self, seq: int, since: float, limit: int) -> list[TracedRun]: ...
    def running(self, since: float, before: float) -> list[TracedRun]: ...


class IIncidentReader(Protocol):
    def view(self, incident_id: str) -> IncidentView | None: ...


class IProcessTable(Protocol):
    def running(self, pid: int) -> bool:
        """Is this pid still a supervisor ADW?"""
        ...


class IN8n(Protocol):
    """Neither call raises anything but `N8nUnavailable`."""
    def alive(self) -> None: ...
    def post(self, beat: Beat) -> None: ...


class IStateStore(Protocol):
    def load(self) -> MirrorState: ...
    def save(self, state: MirrorState) -> None: ...
    def only_one(self) -> AbstractContextManager[bool]: ...


class IClock(Protocol):
    def now(self) -> float: ...


class N8nUnavailable(Exception):
    """n8n did not take it. The run stays unposted and goes on the next pass."""
