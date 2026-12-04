"""The two interfaces the live stream is written against. Protocols only."""
from __future__ import annotations

from typing import Protocol


class IChangeSignal( Protocol ):
    """Says that the store may hold something new. A false alarm is fine; the reader looks for itself."""

    def mark( self ) -> int: ...                                          # where the signal stands now

    def wait( self, seen: int, seconds: float ) -> int: ...               # returns when it moves past `seen`, or on time-out


class ILiveConnection( Protocol ):
    """One client. `send` raises ConnectionError when it has gone."""

    def send( self, message: dict ) -> None: ...

    def ping( self ) -> None: ...

    def acknowledged( self, beyond: int, seconds: float ) -> bool: ...    # waits for the client to have handled more

    @property
    def open( self ) -> bool: ...
