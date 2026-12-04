#!/usr/bin/env python3
"""Bridge Live: keeps one connection to the gateway open and passes every task event on as it happens.

    lancedb_memory/.venv/bin/python adws/adw_bridge_live.py --url https://bridge.americansjewelry.com/api/agent-bridge/v1

Runs on SQMC as `agent-bridge-live.service`. A queued task wakes the workers that may run it, and every change of
state goes to the trace store, which pushes it to the Object Debugger. It reads the gateway with the read-only
monitor token and can claim, change or send nothing. Read `agent_bridge/docs/LIVE_EVENTS.md` first.
"""
from __future__ import annotations

import argparse
import json
import os
import signal
import socket
import sys
import threading
from datetime import datetime
from pathlib import Path

ROOT = Path( __file__ ).resolve().parents[ 1 ]
sys.path.insert( 0, str( ROOT / "lancedb_memory" ))

from agent_bridge_worker.adapters.gateway_events import HttpTaskEvents  # noqa: E402
from agent_bridge_worker.live.cursor import FileCursor  # noqa: E402
from agent_bridge_worker.live.relay import TaskEventRelay  # noqa: E402
from agent_bridge_worker.live.trace import TaskTrace  # noqa: E402
from agent_bridge_worker.live.wake import FileBell, SshBell, WorkerWaker  # noqa: E402
from agent_bridge_worker.polling import WorkerNotAuthorised  # noqa: E402
from object_trace.adapters.sqlite_store import SqliteTraceStore  # noqa: E402
from object_trace.factory import trace_db_path  # noqa: E402

MACHINES = ROOT / "adws" / "machine_supervisor" / "machines.json"
EXIT_NOT_AUTHORISED = 78


class StopWaiter:
    """IWaiter for a process whose main thread spends its life reading: the signal ends the read itself."""

    def __init__( self ) -> None:
        self._stop = threading.Event()
        for sig in ( signal.SIGTERM, signal.SIGINT ):
            signal.signal( sig, self._end )

    def _end( self, *_: object ) -> None:
        self._stop.set()
        raise SystemExit( 0 )

    @property
    def stopping( self ) -> bool:
        return self._stop.is_set()

    def wait( self, seconds: float ) -> bool:
        return self._stop.wait( seconds )


def say( line: str ) -> None:
    print( f"{ datetime.now():%Y-%m-%d %H:%M:%S} live: { line }", flush=True )


def main( argv: list[ str ] | None = None ) -> int:
    parser = argparse.ArgumentParser( description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter )
    parser.add_argument( "--url", required=True )
    parser.add_argument( "--token-file", default=os.path.expanduser( "~/.config/agent_bridge/monitor_token" ))
    parser.add_argument( "--cursor", default=os.path.expanduser( "~/.cache/agent_bridge/live_cursor" ))
    args = parser.parse_args( argv )

    here    = socket.gethostname().lower()
    others  = [ SshBell( m[ "name" ], m[ "ssh" ][ "host" ], m[ "ssh" ][ "port" ], m[ "ssh" ][ "user" ], say )
                for m in json.loads( MACHINES.read_text( encoding="utf-8" ))[ "machines" ] if m[ "hostname" ].lower() != here ]
    sinks   = [ WorkerWaker([ FileBell()], others ), TaskTrace( SqliteTraceStore( trace_db_path()))]
    source  = HttpTaskEvents( args.url, Path( args.token_file ).read_text( encoding="utf-8" ).strip())
    try:
        TaskEventRelay( source, sinks, FileCursor( Path( args.cursor )), StopWaiter(), say ).run()
    except WorkerNotAuthorised as error:
        say( f"stopping: { error } -- check the monitor token" )
        return EXIT_NOT_AUTHORISED
    return 0


if __name__ == "__main__":
    sys.exit( main())
