"""The browser as Cashy needs it: playback's IBrowserAdapter plus the moves a
person steering by conversation asks for."""
from __future__ import annotations

from typing import Protocol

from browser_workflows.interfaces.browser import IBrowserAdapter


class ICashyBrowser( IBrowserAdapter, Protocol ):
    @property
    def target_id( self ) -> str: ...

    def go_back( self ) -> None: ...

    def open_tab( self, url: str ) -> None: ...

    def bring_to_front( self ) -> bool:
        """Raise the tab's window above every other window on the desktop. Best effort; never raises."""
        ...

    def sign_in_autofilled( self ) -> bool:
        """Has Chrome's password manager filled the one visible password field? Never reads a value; never raises."""
        ...

    def capture_image( self, path: str, image_format: str = "jpeg", full_page: bool = True ) -> bool:
        """A picture of the page into `path`, kept as evidence. Best effort: False, never raises."""
        ...


class ISignInScreenshots( Protocol ):
    """Keeps a picture of the bank's page right after the person signs in, so there is a record of what the
    accounts showed. Returns the image's path, or "" when no picture could be taken; never raises."""

    def capture( self, browser: ICashyBrowser, bank: str, session_id: str ) -> str: ...


class IBrowserConnection( Protocol ):
    """Attaches to the debug Chrome for one turn, preferring the session's tab
    (or one on the bank's hosts). Never closes a browser; only
    `LaunchingConnection` ever starts one, and only the separate debug one."""

    def attach( self, target_id: str, hosts: list[ str ]) -> ICashyBrowser: ...


class IChromeLauncher( Protocol ):
    """Starts the debug Chrome (its own profile, loopback DevTools port).
    Returns a line saying what happened; never raises."""

    def launch( self ) -> str: ...
