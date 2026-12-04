"""View controls for the visible R46 terminal: scroll, page, top/bottom, scrollback mode, search, clear, capture.

Each control is one Strategy over an injected `ITmux`. They act on the pane the attached Windows Terminal is
showing (the session's current window), or on a named job's window, which they first make current, so what
moves is what EG sees. Every control answers with a `ViewState` read back from tmux afterwards (mode, scroll
position, history size and the text now on screen), which is the evidence that the screen really moved.
"""
from __future__ import annotations

import re
from typing import Protocol

from pydantic import BaseModel, Field

from .commands import Refused


class ITmux( Protocol ):
    def __call__( self, *args: str ) -> str: ...


class ViewState( BaseModel ):
    window: str
    pane: str
    in_scrollback: bool
    scroll_position: int = Field( description="lines scrolled up from the bottom; 0 is the live bottom" )
    history_lines: int
    height: int
    at_top: bool
    at_bottom: bool
    visible: str = Field( description="the text on screen now, top line first" )


class ViewRequest( BaseModel ):
    control: str
    count: int = 1
    text: str = ""


class IViewControl( Protocol ):
    name: str

    def apply( self, tmux: ITmux, pane: str, request: ViewRequest ) -> None: ...


def in_mode( tmux: ITmux, pane: str ) -> bool:
    return tmux( "display-message", "-p", "-t", pane, "#{pane_in_mode}" ).strip() == "1"


def enter( tmux: ITmux, pane: str ) -> None:
    if not in_mode( tmux, pane ):
        tmux( "copy-mode", "-t", pane )


class Move:
    """A copy-mode motion repeated `count` times: scroll_up/down move lines, page_up/down move screens."""

    def __init__( self, name: str, motion: str, limit: int ) -> None:
        self.name, self._motion, self._limit = name, motion, limit

    def apply( self, tmux: ITmux, pane: str, request: ViewRequest ) -> None:
        if not 1 <= request.count <= self._limit:
            raise Refused( f"{self.name} count must be 1 to {self._limit}" )
        enter( tmux, pane )
        tmux( "send-keys", "-t", pane, "-X", "-N", str( request.count ), self._motion )


class Jump:
    def __init__( self, name: str, motion: str ) -> None:
        self.name, self._motion = name, motion

    def apply( self, tmux: ITmux, pane: str, request: ViewRequest ) -> None:
        enter( tmux, pane )
        tmux( "send-keys", "-t", pane, "-X", self._motion )


class EnterScrollback:
    name = "enter_scrollback"

    def apply( self, tmux: ITmux, pane: str, request: ViewRequest ) -> None:
        enter( tmux, pane )


class ExitScrollback:
    name = "exit_scrollback"

    def apply( self, tmux: ITmux, pane: str, request: ViewRequest ) -> None:
        if in_mode( tmux, pane ):
            tmux( "send-keys", "-t", pane, "-X", "cancel" )


class Search:
    """Plain-text search upward from the current position; the screen moves to the match."""
    name = "search"

    def apply( self, tmux: ITmux, pane: str, request: ViewRequest ) -> None:
        if not request.text or len( request.text ) > 200 or "\x00" in request.text:
            raise Refused( "search needs text of 1 to 200 characters" )
        enter( tmux, pane )
        tmux( "send-keys", "-t", pane, "-X", "search-backward-text", request.text )


class Capture:
    name = "capture"

    def apply( self, tmux: ITmux, pane: str, request: ViewRequest ) -> None:
        return None


class ViewControls:
    """Name to control. A new control is one entry."""

    def __init__( self, controls: list[ IViewControl ] ) -> None:
        self._by_name = { control.name: control for control in controls }

    @property
    def names( self ) -> list[ str ]:
        return sorted( self._by_name )

    def get( self, name: str ) -> IViewControl:
        if name not in self._by_name:
            raise Refused( f"view control {name!r} is not one of: {', '.join( self.names )}" )
        return self._by_name[ name ]


def default_controls() -> ViewControls:
    return ViewControls( [ Move( "scroll_up", "scroll-up", 5000 ), Move( "scroll_down", "scroll-down", 5000 ),
                           Move( "page_up", "page-up", 500 ), Move( "page_down", "page-down", 500 ),
                           Jump( "top", "history-top" ), Jump( "bottom", "history-bottom" ),
                           EnterScrollback(), ExitScrollback(), Search(), Capture() ] )


FORMAT = "#{window_name}\t#{pane_id}\t#{pane_in_mode}\t#{scroll_position}\t#{history_size}\t#{pane_height}"


def read_state( tmux: ITmux, pane: str ) -> ViewState:
    window, pane_id, mode, position, history, height = tmux( "display-message", "-p", "-t", pane, FORMAT ).rstrip( "\n" ).split( "\t" )
    scrolled = int( position ) if mode == "1" and position.isdecimal() else 0
    rows = int( height )
    if mode == "1":
        visible = tmux( "capture-pane", "-p", "-t", pane_id, "-S", str( -scrolled ), "-E", str( rows - 1 - scrolled ) )
    else:
        visible = tmux( "capture-pane", "-p", "-t", pane_id )
    visible = re.sub( r"\n+Pane is dead \(.*\)\s*$", "", visible.rstrip() )
    return ViewState( window=window, pane=pane_id, in_scrollback=mode == "1", scroll_position=scrolled,
                      history_lines=int( history ), height=rows, at_top=mode == "1" and scrolled >= int( history ),
                      at_bottom=scrolled == 0, visible=visible )


def search_hits( tmux: ITmux, pane: str, needle: str, limit: int = 40 ) -> list[ str ]:
    """Lines in the pane's whole history containing the text (case-insensitive), numbered from the top."""
    lines = tmux( "capture-pane", "-p", "-J", "-t", pane, "-S", "-", "-E", "-" ).splitlines()
    low = needle.lower()
    return [ f"{number}: {line}" for number, line in enumerate( lines, 1 ) if low in line.lower() ][ :limit ]
