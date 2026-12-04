"""Live events, over a real socket and a real store file. No network beyond loopback.

    cd lancedb_memory && .venv/bin/python object_trace/tests/test_live.py
"""
from __future__ import annotations

import sys
import tempfile
import threading
import time
import traceback
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path( __file__ ).resolve().parents[ 2 ]
sys.path[ :0 ] = [ str( ROOT ), str( ROOT.parent / "adws" )]

from cdp_browser.websocket import StdlibWebSocket                          # noqa: E402
from object_trace.adapters.inotify_signal import InotifySignal             # noqa: E402
from object_trace.adapters.sqlite_store import SqliteTraceStore            # noqa: E402
from object_trace.live import stream as live_stream                        # noqa: E402
from object_trace.models import TraceEvent                                 # noqa: E402
from object_trace.service import InspectionApp, make_handler               # noqa: E402

import json                                                                # noqa: E402


class Served:
    def __init__( self ) -> None:
        self.db    = Path( tempfile.mkdtemp( prefix="olive-" )) / "t.db"
        self.store = SqliteTraceStore( self.db )
        app        = InspectionApp( self.db, None, None, build="test" )
        self.http  = ThreadingHTTPServer(( "127.0.0.1", 0 ), make_handler( app, InotifySignal( self.db )))
        self.http.daemon_threads = True
        self.port  = self.http.server_address[ 1 ]
        threading.Thread( target=self.http.serve_forever, daemon=True ).start()

    def put( self, name: str ) -> bool:
        return self.store.put_event( TraceEvent( event_id=name, object_id="o1", at=time.time(), kind="progress",
                                                 state="running", message=name, data=None, run_id=None, task_id=None ))

    def connect( self, after: int | None = None ) -> "Client":
        return Client( f"ws://127.0.0.1:{ self.port }/api/live" + ( "" if after is None else f"?after_seq={ after }" ))


class Client:
    def __init__( self, url: str ) -> None:
        self.ws = StdlibWebSocket( url, timeout_seconds=5 )

    def next( self, kind: str ) -> dict:
        while ( message := json.loads( self.ws.recv_text()))[ "type" ] != kind:
            pass
        return message

    def names( self, count: int, ack: bool = True ) -> list[ str ]:
        got: list[ str ] = []
        while len( got ) < count:
            page = self.next( "events" )
            got += [ e[ "event_id" ] for e in page[ "events" ]]
            if ack:
                self.ws.send_text( json.dumps({ "ack": page[ "max_seq" ]}))
        return got


def test_a_new_event_is_pushed_at_once() -> None:
    s = Served()
    c = s.connect()
    c.next( "hello" )
    began = time.monotonic()
    s.put( "a" )
    assert c.names( 1 ) == [ "a" ]
    assert time.monotonic() - began < 2, "pushed, not found by a beat"


def test_missed_events_are_replayed_once_after_a_reconnect() -> None:
    s = Served()
    c = s.connect( 0 )
    s.put( "a" )
    assert c.names( 1 ) == [ "a" ]
    c.ws.close()
    s.put( "b" )
    s.put( "c" )
    assert s.put( "c" ) is False, "a repeated event is not stored twice"
    c = s.connect( 1 )
    assert c.names( 2 ) == [ "b", "c" ]
    s.put( "d" )
    assert c.names( 1 ) == [ "d" ]


def test_a_burst_from_another_connection_arrives_whole_and_in_order() -> None:
    s, names = Served(), [ f"e{ i }" for i in range( 450 )]
    c = s.connect( 0 )
    other = SqliteTraceStore( s.db )
    def write() -> None:
        for n in names:
            other.put_event( TraceEvent( event_id=n, object_id="o", at=time.time(), kind="progress", state="running",
                                         message="", data=None, run_id=None, task_id=None ))
    threading.Thread( target=write ).start()
    assert c.names( len( names )) == names


def test_a_client_that_stops_acknowledging_is_held_back() -> None:
    s, old = Served(), live_stream.WINDOW
    live_stream.WINDOW = 3
    try:
        for i in range( 3 ):
            s.put( f"a{ i }" )
        c = s.connect( 0 )
        assert len( c.names( 3, ack=False )) == 3
        s.put( "late" )
        c.ws.settimeout( 1 )
        try:
            c.next( "events" )
            raise AssertionError( "sent past the window" )
        except TimeoutError:
            pass
        c.ws.settimeout( 5 )
        c = s.connect( 0 )
        for i in range( 9 ):
            s.put( f"b{ i }" )
        began = time.monotonic()
        assert len( c.names( 13 )) == 13
        assert time.monotonic() - began < 3, "an acknowledgement wakes the sender"
    finally:
        live_stream.WINDOW = old


def test_pruned_events_are_reported_as_a_gap_and_a_foreign_cursor_as_a_reset() -> None:
    s = Served()
    for n in "abc":
        s.put( n )
    s.store._conn.execute( "DELETE FROM trace_events WHERE seq < 3" )
    s.store._conn.commit()
    c = s.connect( 0 )
    assert c.next( "gap" ) == { "type": "gap", "from_seq": 1, "to_seq": 2 }
    assert c.names( 1 ) == [ "c" ]
    assert s.connect( 99 ).next( "reset" )[ "max_seq" ] == 3


def test_another_site_and_a_plain_request_are_refused() -> None:
    s = Served()
    def status( headers: dict ) -> int:
        try:
            return urllib.request.urlopen( urllib.request.Request( f"http://127.0.0.1:{ s.port }/api/live", headers=headers ),
                                           timeout=5 ).status
        except urllib.error.HTTPError as error:
            return error.code
    assert status({}) == 426
    assert status({ "Upgrade": "websocket", "Sec-WebSocket-Key": "eA==", "Origin": "https://evil.example" }) == 403


if __name__ == "__main__":
    failed = 0
    for name, test in list( globals().items()):
        if name.startswith( "test_" ):
            try:
                test()
                print( "PASS", name )
            except Exception:                                   # noqa: BLE001
                failed += 1
                print( "FAIL", name )
                traceback.print_exc()
    raise SystemExit( bool( failed ))
