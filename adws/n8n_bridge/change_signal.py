"""Change signals: what wakes the bridge, without a polling timer for phases.

`KernelFileSignal` reuses the dashboard's own live-topic watcher
(`letta-code/dashboard/monitoring/live_topics.py`, `FileTopics`, inotify), the
same one that moves the Object Debugger when sssf.db's WAL is written. It is
imported by file location rather than copied. `PokeSignal` is the part every
signal shares: a run starting or ending wakes the bridge at once.
"""
from __future__ import annotations

import sys
import threading
from pathlib import Path


class PokeSignal:
    """Implements IChangeSignal with explicit pokes only (tests, and the base of the kernel signal)."""

    def __init__( self ):
        self._event = threading.Event()

    def wait( self, seconds: float ) -> None:
        self._event.wait( max( 0.0, seconds ))
        self._event.clear()

    def poke( self ) -> None:
        self._event.set()


class KernelFileSignal( PokeSignal ):
    """Implements IChangeSignal: pokes itself whenever the kernel reports one of `paths` changed."""

    def __init__( self, paths: list[ Path ], dashboard_root: Path ):
        super().__init__()
        if str( dashboard_root ) not in sys.path:
            sys.path.insert( 0, str( dashboard_root ))
        from monitoring.live_topics import FileTopics      # the dashboard's watcher, reused
        self._topics = FileTopics({ "adw-runs": paths })
        if "adw-runs" not in self._topics.counts:
            raise OSError( f"none of { [ str( p ) for p in paths ]} can be watched" )
        threading.Thread( target=self._relay, name="n8n-bridge-kernel-signal", daemon=True ).start()

    def _relay( self ) -> None:
        seen = dict( self._topics.counts )
        while True:
            now = self._topics.wait( seen, 3600 )
            if now != seen:
                seen = now
                self.poke()
