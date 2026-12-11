"""The bridge's interfaces. Every concrete class is named only in kit.py."""
from __future__ import annotations

from pathlib import Path
from typing import Callable, Protocol

from .models import AdwSpec, PhaseState, RunRecord, RunSummary


class IRunStore( Protocol ):
    """Durable run records, one per correlation id."""

    def get( self, correlation_id: str ) -> RunRecord | None: ...
    def put( self, record: RunRecord ) -> None: ...
    def active( self ) -> list[ RunRecord ]: ...
    def active_for_content( self, adw: str, content_sha256: str ) -> RunRecord | None: ...
    def recent( self, since: float, limit: int ) -> list[ RunRecord ]: ...


class IAdwLauncher( Protocol ):
    """Starts one ADW process; calls `on_exit( correlation_id, code )` when it ends."""

    def launch( self, spec: AdwSpec, record: RunRecord, argv: list[ str ],
                on_exit: Callable[[ str, int ], None ]) -> int: ...

    def alive( self, pid: int, adw_id: str ) -> bool: ...


class IPhaseReader( Protocol ):
    """What the ADW debugger has recorded for one run's phases."""

    def read( self, adw_id: str ) -> list[ PhaseState ]: ...


class IResumeNotifier( Protocol ):
    """Hands one event to one waiting n8n execution. True only when n8n accepted it."""

    def deliver( self, resume_url: str, suffix: str, body: dict ) -> bool: ...

    def allowed( self, resume_url: str ) -> bool: ...


class IChangeSignal( Protocol ):
    """Wakes the bridge when something changed: the kernel saw sssf.db written, or a run started or ended."""

    def wait( self, seconds: float ) -> None: ...
    def poke( self ) -> None: ...


class IRunLedger( Protocol ):
    """The supervisor's view of bridge runs."""

    def write( self, records: list[ RunRecord ], now: float ) -> None: ...


class IClock( Protocol ):
    def now( self ) -> float: ...


class IResultReader( Protocol ):
    """The value-free summary of a finished run's result file, or None when there is none."""

    def read( self, path: Path ) -> RunSummary | None: ...
