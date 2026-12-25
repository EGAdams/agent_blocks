"""What the startup watch needs from the machine. Every one of these only looks."""
from __future__ import annotations

from typing import Protocol


class IHostShell( Protocol ):
    def run( self, script: str, timeout: float ) -> str | None:
        """Run a read-only sh script on the dashboard's machine; its output, or None when it did not answer."""


class IPortProbe( Protocol ):
    def answers( self ) -> bool:
        """Whether the dashboard machine's operating system answers at all."""


class IUnitProbe( Protocol ):
    def active_since( self ) -> float | None:
        """When the dashboard's unit last became active (epoch seconds), or None if it is not active."""


class IHttpProbe( Protocol ):
    def status( self, url: str, timeout: float ) -> int:
        """The GET status of `url`; 0 when nothing answered."""


class IBootLog( Protocol ):
    def current_boot( self, since: float ) -> str | None:
        """The log text of the start that happened at `since`, or None if this log does not hold it."""


class IClock( Protocol ):
    def now( self ) -> float: ...

    def sleep( self, seconds: float ) -> None: ...
