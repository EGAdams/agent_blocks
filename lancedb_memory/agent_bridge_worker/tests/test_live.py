"""Bridge Live, offline: a tiny local gateway, a temporary trace store, and no SSH."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path( __file__ ).resolve().parents[ 2 ]
sys.path[ :0 ] = [ str( ROOT ), str( ROOT.parent / "adws" )]

from agent_bridge_worker.adapters.gateway_events import HttpTaskEvents  # noqa: E402
from agent_bridge_worker.live.cursor import FileCursor  # noqa: E402
from agent_bridge_worker.live.interfaces import TaskEvent  # noqa: E402
from agent_bridge_worker.live.relay import TaskEventRelay  # noqa: E402
from agent_bridge_worker.live.trace import TaskTrace  # noqa: E402
from agent_bridge_worker.live.wake import FileBell, SshBell, WorkerWaker  # noqa: E402
from agent_bridge_worker.polling import WorkerNotAuthorised  # noqa: E402
from object_trace.adapters.sqlite_store import SqliteTraceStore  # noqa: E402


def event( seq: int, state: str = "queued", lane: str = "general" ) -> TaskEvent:
    return TaskEvent( seq=seq, task_id="t_" + "a" * 24, state=state, agent="codex", operation="inspect", workspace="agent_blocks",
                      lane=lane, at=int( time.time()))


class Recorder:
    def __init__( self ) -> None:
        self.seen: list[ int ] = []
        self.rung = 0

    def handle( self, item: TaskEvent ) -> None:
        self.seen.append( item.seq )

    def ring( self ) -> None:
        self.rung += 1


class Waiter:
    """Stops the relay after `limit` waits."""

    def __init__( self, limit: int ) -> None:
        self.waits: list[ float ] = []
        self._limit = limit

    @property
    def stopping( self ) -> bool:
        return len( self.waits ) >= self._limit

    def wait( self, seconds: float ) -> bool:
        self.waits.append( seconds )
        return self.stopping


def _gateway( answers: list ) -> tuple[ ThreadingHTTPServer, list[ str ]]:
    """Each connection gets the next answer: a status code, or the messages to stream before the line drops."""
    asked: list[ str ] = []

    class Handler( BaseHTTPRequestHandler ):
        def do_GET( self ) -> None:  # noqa: N802
            asked.append( self.path )
            answer = answers.pop( 0 ) if answers else 500
            self.send_response( answer if isinstance( answer, int ) else 200 )
            self.end_headers()
            for message in [] if isinstance( answer, int ) else answer:
                self.wfile.write( json.dumps( message ).encode() + b"\n" )

        def log_message( self, *_: object ) -> None: ...

    server = ThreadingHTTPServer(( "127.0.0.1", 0 ), Handler )
    threading.Thread( target=server.serve_forever, daemon=True ).start()
    return server, asked


def test_a_dropped_stream_resumes_after_the_last_event_handled() -> None:
    task = lambda seq: { "type": "task", **event( seq ).model_dump()}  # noqa: E731
    server, asked = _gateway([[ { "type": "hello", "seq": 4 }, task( 5 ), task( 6 )], [ { "type": "hello", "seq": 6 }, task( 7 )], 500 ])
    with tempfile.TemporaryDirectory() as folder:
        cursor, sink, waiter = FileCursor( Path( folder ) / "cursor" ), Recorder(), Waiter( 3 )
        TaskEventRelay( HttpTaskEvents( f"http://127.0.0.1:{ server.server_port }", "x" ), [ sink ], cursor, waiter, lambda _: None ).run()
        assert sink.seen == [ 5, 6, 7 ] and cursor.read() == 7
        assert asked == [ "/monitor/stream", "/monitor/stream?after=6", "/monitor/stream?after=7" ]
        assert waiter.waits == [ 2, 2, 4 ], "an event resets the pause; a failure doubles it"
    server.shutdown()


def test_a_rejected_token_stops_it() -> None:
    server, asked = _gateway([ 401 ])
    with tempfile.TemporaryDirectory() as folder:
        relay = TaskEventRelay( HttpTaskEvents( f"http://127.0.0.1:{ server.server_port }", "x" ), [], FileCursor( Path( folder ) / "c" ),
                                Waiter( 5 ), lambda _: None )
        try:
            relay.run()
            raise AssertionError( "kept going with a rejected token" )
        except WorkerNotAuthorised:
            assert len( asked ) == 1
    server.shutdown()


def test_one_failing_sink_does_not_stop_the_others() -> None:
    class Broken:
        def handle( self, item: TaskEvent ) -> None:
            raise RuntimeError( "boom" )

    class Source:
        def events( self, after: int | None ):
            yield event( 9 )

    with tempfile.TemporaryDirectory() as folder:
        sink, said, waiter = Recorder(), [], Waiter( 1 )
        sink.handle = lambda item: ( sink.seen.append( item.seq ), waiter.wait( 0 ))
        TaskEventRelay( Source(), [ Broken(), sink ], FileCursor( Path( folder ) / "c" ), waiter, said.append ).run()
        assert sink.seen == [ 9 ] and "Broken failed on event 9" in said[ 0 ]


def test_only_queued_tasks_ring_and_only_the_right_workers() -> None:
    home, away = Recorder(), Recorder()
    waker = WorkerWaker([ home ], [ away ])
    waker.handle( event( 1, "running" ))
    assert ( home.rung, away.rung ) == ( 0, 0 )
    waker.handle( event( 2 ))
    assert ( home.rung, away.rung ) == ( 1, 0 )
    waker.handle( event( 3, lane="cashy-r46" ))
    assert ( home.rung, away.rung ) == ( 1, 1 )


def test_an_unreachable_machine_is_said_and_never_raised() -> None:
    said: list[ str ] = []
    for run in ( lambda *_, **__: subprocess.CompletedProcess([], 255 ), lambda *_, **__: ( _ for _ in ()).throw( subprocess.TimeoutExpired( "ssh", 20 ))):
        SshBell( "R46", "100.72.34.38", 2222, "adamsl", said.append, run )._once()
    assert len( said ) == 2 and all( "could not wake R46" in line for line in said )


def test_a_wake_ends_the_workers_wait_at_once() -> None:
    import adw_bridge_worker as worker
    with tempfile.TemporaryDirectory() as folder:
        path, waiter = Path( folder ) / "wake" / "task", worker.SignalWaiter()
        worker.listen_for_wakes( path, waiter.wake, lambda _: None )
        threading.Timer( 0.2, FileBell( path ).ring ).start()
        started = time.monotonic()
        assert waiter.wait( 10 ) is False and time.monotonic() - started < 2
        time.sleep( 0.1 )
        waiter.wait( 0.01 )
        started = time.monotonic()
        waiter.wait( 0.3 )
        assert time.monotonic() - started >= 0.25, "one ring, one wake"


def test_a_repeated_event_is_traced_once() -> None:
    with tempfile.TemporaryDirectory() as folder:
        store = SqliteTraceStore( Path( folder ) / "trace.db" )
        trace = TaskTrace( store )
        for item in ( event( 1 ), event( 2, "running" ), event( 2, "running" ), event( 3, "failed" )):
            trace.handle( item )
        name = "bridge-task:t_" + "a" * 24
        assert store.object( name ).state == "failed"
        assert [ e.message for e in store.events( object_id=name )] == [ "queued", "running", "failed" ]
        store.close()


if __name__ == "__main__":
    for test_name, fn in list( globals().items()):
        if test_name.startswith( "test_" ):
            fn()
            print( f"ok  { test_name }" )
    print( "all live tests passed" )
