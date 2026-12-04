"""The interfaces the live relay is written against, and the one event that crosses them."""
from __future__ import annotations

from collections.abc import Iterator
from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field


class TaskEvent( BaseModel ):
    """One task changed state. `seq` is its place in the gateway's ledger."""

    model_config = ConfigDict( frozen=True )

    seq:       int
    task_id:   str = Field( pattern=r"^t_[0-9a-f]{24}$" )
    state:     Literal[ "queued", "running", "succeeded", "failed", "cancelled" ]
    agent:     str
    operation: str
    workspace: str
    lane:      str                     # "general", or the workspace pinned to one machine's worker
    at:        int


class ITaskEventSource( Protocol ):
    def events( self, after: int | None ) -> Iterator[ TaskEvent | int ]: ...      # an int is only a place in the ledger


class ITaskEventSink( Protocol ):
    """Told at least once about each event; a repeat must do no harm."""

    def handle( self, event: TaskEvent ) -> None: ...


class ICursor( Protocol ):
    """The last event handled, kept across restarts."""

    def read( self ) -> int | None: ...

    def write( self, seq: int ) -> None: ...
