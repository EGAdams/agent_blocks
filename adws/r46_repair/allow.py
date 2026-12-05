"""ApproveAllow: press Chrome's "Allow remote debugging?" for the relay, once, because a person said yes.

The person's yes is the approval; this is only their hand, for people who can't use a mouse or keyboard. Nothing
calls it automatically. Boxes already on screen are cancelled first, so the only one allowed is the one the
relay's fresh request raised.
"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from typing import Protocol

from .desktop import DesktopFailed, IDesktop


class IRelay( Protocol ):
    def connected( self ) -> bool: ...
    def ask( self ) -> None: ...


class LoopbackRelay:
    def __init__( self, base: str = "http://127.0.0.1:9223" ) -> None:
        self._base = base

    def connected( self ) -> bool:
        with urllib.request.urlopen( self._base + "/json/version", timeout=5 ) as reply:
            return bool( json.load( reply ).get( "Relay-Connected" ))

    def ask( self ) -> None:
        """Start a connection. The relay answers 503 while Chrome's box waits; the connection stays pending."""
        try:
            urllib.request.urlopen( self._base + "/json/list", timeout=15 ).close()
        except urllib.error.HTTPError as exc:
            if exc.code != 503:
                raise


class ApproveAllow:
    def __init__( self, desktop: IDesktop, relay: IRelay, pause: Callable[[ float ], None ] = time.sleep,
                  tries: int = 15 ) -> None:
        self._desktop, self._relay, self._pause, self._tries = desktop, relay, pause, tries

    def approve( self, approved_by: str, words: str ) -> dict:
        if not approved_by.strip() or not words.strip():
            raise DesktopFailed( "no approval: say who said yes and what they said" )
        done = { "approved_by": approved_by, "words": words, "cancelled_old": 0, "pressed": False, "connected": True }
        if self._relay.connected():
            return done
        for old in self._boxes():
            self._desktop.run({ "op": "press", "handle": old, "button": "Cancel" })
            done[ "cancelled_old" ] += 1
        if done[ "cancelled_old" ]:
            self._pause( 3 )
        if self._boxes():
            raise DesktopFailed( "an old Allow box would not close; nothing was allowed" )
        self._relay.ask()
        boxes = self._until( self._boxes )
        if len( boxes or []) != 1:
            raise DesktopFailed( f"expected one fresh Allow box, saw { len( boxes or []) }; nothing was allowed" )
        self._desktop.run({ "op": "press", "handle": boxes[ 0 ], "button": "Allow" })
        done[ "pressed" ] = True
        if not self._until( self._relay.connected ):
            raise DesktopFailed( "Allow was pressed but the relay did not connect" )
        return done

    def _boxes( self ) -> list:
        found = self._desktop.run({ "op": "boxes" }).get( "boxes" ) or []
        return found if isinstance( found, list ) else [ found ]

    def _until( self, look: Callable[[], object ]) -> object:
        for _ in range( self._tries ):
            seen = look()
            if seen:
                return seen
            self._pause( 1 )
        return None
