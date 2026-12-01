"""PinnedTabConnection: IBrowserConnection -- attach to the session's tab.

It remembers the last tab it was asked for, and `preference` hands that
to the PreferredTargetChooser the playback kit uses, so a learned playback
runs in the same tab the conversation is in.
"""
from __future__ import annotations

from typing import Protocol

from browser_session.models import DebugEndpoint
from browser_workflows.errors import BrowserWorkflowError
from browser_workflows.interfaces.browser import IBrowserSessionProvider

from .interfaces.browser import ICashyBrowser


BLANK_PAGE = "about:blank"


class IBlankTabOpener( Protocol ):
    def open_page( self, endpoint: DebugEndpoint, url: str ) -> object: ...


class PinnedTabConnection:
    """When Chrome has no web page at all (only a New Tab page or extension pages, as after a restart), a
    blank tab is opened once so she has somewhere to go: nobody should have to open one for her."""

    def __init__( self, endpoint: DebugEndpoint, opener: IBlankTabOpener | None = None ) -> None:
        self._endpoint = endpoint
        self._opener = opener
        self._provider: IBrowserSessionProvider | None = None
        self._wanted: tuple[ str, list[ str ]] = ( "", [])

    def use( self, provider: IBrowserSessionProvider ) -> None:
        self._provider = provider

    def preference( self ) -> tuple[ str, list[ str ]]:
        return self._wanted

    def attach( self, target_id: str, hosts: list[ str ]) -> ICashyBrowser:
        self._wanted = ( target_id, list( hosts ))
        try:
            browser = self._provider.attach( self._endpoint )
        except BrowserWorkflowError as exc:
            if self._opener is None or "no open web page" not in str( exc ):
                raise
            self._opener.open_page( self._endpoint, BLANK_PAGE )
            browser = self._provider.attach( self._endpoint )
        self._wanted = ( browser.target_id, list( hosts ))
        return browser
