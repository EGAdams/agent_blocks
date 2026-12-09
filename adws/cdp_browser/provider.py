"""CdpBrowserSessionProvider: IBrowserSessionProvider over the DevTools protocol.

Attaching never launches anything: it lists the debug Chrome's tabs, lets
the injected ITargetChooser pick one, and opens a channel on it.

A tab that does not answer is passed over for the chooser's next pick. On 2026-12-08 BATI's Cashy stopped
for 30s on a background tab that never answered (frozen or hung) and failed, though other tabs were fine.
"""
from __future__ import annotations

import logging

from browser_session.models import DebugEndpoint
from browser_workflows.errors import BrowserWorkflowError

from .browser import CdpWorkflowBrowser
from .channel import CdpNoAnswer, WebSocketCdpConnector
from .choosers import FirstPageChooser
from .interfaces import ICdpConnector, ITargetChooser, ITargetDirectory
from .targets import HttpTargetDirectory, LoopbackOnly

log = logging.getLogger( __name__ )

#: How long a starting tab has to answer. A live tab answers Page.enable in milliseconds.
ANSWER_SECONDS = 5.0
#: Silent tabs tried before giving up, so a Chrome full of frozen tabs fails in seconds, not minutes.
TRIES = 3
#: In the error when no tab answered; a caller may open a fresh tab on it (cashy/connection.py).
NO_TAB_ANSWERS = "has no tab that answers"


class CdpBrowserSessionProvider:
    def __init__( self, directory: ITargetDirectory, connector: ICdpConnector, chooser: ITargetChooser,
                  answer_seconds: float = ANSWER_SECONDS, tries: int = TRIES ) -> None:
        self._directory = directory
        self._connector = connector
        self._chooser   = chooser
        self._answer    = answer_seconds
        self._tries     = tries

    def attach( self, endpoint: DebugEndpoint ) -> CdpWorkflowBrowser:
        pages  = self._directory.pages( endpoint )
        silent: list[ str ] = []
        while len( silent ) < self._tries:
            target = self._chooser.choose([ page for page in pages if page.id not in silent ])
            if target is None:
                break
            try:
                return CdpWorkflowBrowser( endpoint, target, self._directory, self._connector,
                                           answer_seconds=self._answer )
            except CdpNoAnswer:
                log.warning( "tab %s (%s) did not answer in %ss; trying another", target.id, target.url[ :60 ], self._answer )
                silent.append( target.id )
        if not silent:
            raise BrowserWorkflowError( f"the debug Chrome at { endpoint.address } has no open web page" )
        raise BrowserWorkflowError( f"the debug Chrome at { endpoint.address } { NO_TAB_ANSWERS } "
                                    f"({ len( silent ) } tried, each silent for { self._answer }s)" )


def default_cdp_provider( chooser: ITargetChooser | None = None ) -> CdpBrowserSessionProvider:
    """The loopback-guarded stock wiring. A composition root's helper, nothing more."""
    return CdpBrowserSessionProvider( HttpTargetDirectory( LoopbackOnly()), WebSocketCdpConnector(),
                                      chooser or FirstPageChooser())
