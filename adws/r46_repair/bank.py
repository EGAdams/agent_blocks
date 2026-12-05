"""BankOnScreen: a known bank's own login page, visible and in front in the person's everyday Chrome.

No DevTools, no typing, no clicking: Chrome is started with the profile's `login_url` only, and a Chrome window
already titled with the bank's name is brought forward instead of opening a second tab. Signing in is the person's.
"""
from __future__ import annotations

import time
from collections.abc import Callable

from .desktop import DesktopFailed, IDesktop


class BankOnScreen:
    def __init__( self, desktop: IDesktop, sleep: Callable[[ float ], None ] = time.sleep, attempts: int = 10 ) -> None:
        self._desktop, self._sleep, self._attempts = desktop, sleep, attempts

    def window( self, title: str ) -> dict | None:
        for found in self._desktop.run({ "op": "windows" }).get( "windows", []):
            if found.get( "process" ) == "chrome" and title.lower() in str( found.get( "title", "" )).lower():
                return found
        return None

    def show( self, title: str, login_url: str ) -> dict:
        found, opened = self.window( title ), False
        if found is None:
            self._desktop.run({ "op": "launch", "program": "chrome.exe", "arguments": [ login_url ]})
            opened = True
            for _ in range( self._attempts ):          # the page's title arrives after the launch returns
                found = self.window( title )
                if found is not None:
                    break
                self._sleep( 1.0 )
        if found is None:
            raise DesktopFailed( f"Chrome was started on the { title } login page, but no window with that title appeared" )
        front = self._desktop.run({ "op": "focus", "target": str( found[ "handle" ])}).get( "window", {})
        if not front.get( "foreground" ):
            raise DesktopFailed( f"the { title } window is open but Windows did not bring it to the front" )
        return { "opened": opened, "title": front.get( "title", "" ), "foreground": True }
