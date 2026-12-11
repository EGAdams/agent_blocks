"""One run end to end with real parts: the HTTP interface, a real process, the debugger's phase table,
and a stand-in n8n that, like a chain of Wait nodes, accepts only the next phase it is waiting for."""
from __future__ import annotations

import json
import sqlite3
import sys
import textwrap
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from n8n_bridge.bridge import AdwBridge
from n8n_bridge.change_signal import KernelFileSignal, PokeSignal
from n8n_bridge.http_api import make_server
from n8n_bridge.launcher import SubprocessAdwLauncher
from n8n_bridge.ledger import JsonRunLedger
from n8n_bridge.models import AdwSpec, ParamSpec
from n8n_bridge.notifier import N8nResumeNotifier
from n8n_bridge.result_summary import ResultFileSummary
from n8n_bridge.run_store import SqliteRunStore
from n8n_bridge.sssf_phases import SssfPhaseReader

PHASES = [ "normalize", "classify", "commit", "publish" ]

FAKE_ADW = textwrap.dedent( """
    import json, sqlite3, sys, time
    args = sys.argv[ 1: ]
    value = lambda flag: args[ args.index( flag ) + 1 ]
    db = sqlite3.connect( DB, isolation_level=None )
    for seq, name in enumerate( PHASES, start=1 ):
        db.execute( "INSERT INTO phases VALUES ( ?, ?, ?, ?, 'fail', NULL, 'now', NULL )",
                    ( f"{ value( '--adw-id' )}_{ seq }", value( '--adw-id' ), seq, name ))
        time.sleep( 0.15 )
        db.execute( "UPDATE phases SET status='success', ended_at='later' WHERE phase_id=?",
                    ( f"{ value( '--adw-id' )}_{ seq }", ))
    open( value( '--result-out' ), 'w' ).write( json.dumps({
        "outcome": "not_financial", "doc_kind": "other", "merchant": "SECRET", "amount": "9.99" }))
""" )


class StandInN8n:
    """Wait nodes in a row: only the next suffix is waiting; anything else is 409, as n8n refuses it."""

    def __init__( self, order: list[ str ]):
        self.order, self.heard, self.bodies = order, [], []
        outer = self

        class Handler( BaseHTTPRequestHandler ):
            def log_message( self, *_ ):
                return

            def do_POST( self ):
                suffix = self.path.rsplit( "/", 1 )[ -1 ]
                body = json.loads( self.rfile.read( int( self.headers[ "Content-Length" ])))
                expected = outer.order[ len( outer.heard )] if len( outer.heard ) < len( outer.order ) else None
                ok = suffix == expected
                if ok:
                    outer.heard.append( suffix )
                    outer.bodies.append( body )
                self.send_response( 200 if ok else 409 )
                self.send_header( "Content-Length", "0" )
                self.end_headers()

        self.server = ThreadingHTTPServer(( "127.0.0.1", 0 ), Handler )
        threading.Thread( target=self.server.serve_forever, daemon=True ).start()
        self.base = f"http://127.0.0.1:{ self.server.server_address[ 1 ]}"


def _post( url: str, body: dict, headers: dict | None = None ) -> tuple[ int, dict ]:
    request = urllib.request.Request( url, data=json.dumps( body ).encode(), method="POST",
                                      headers={ "Content-Type": "application/json", **( headers or {})})
    try:
        with urllib.request.urlopen( request, timeout=5 ) as reply:
            return reply.status, json.loads( reply.read())
    except urllib.error.HTTPError as error:
        return error.code, json.loads( error.read() or b"{}" )


def _get( url: str ) -> dict:
    with urllib.request.urlopen( url, timeout=5 ) as reply:
        return json.loads( reply.read())


def _until( check, seconds: float = 20 ) -> None:
    deadline = time.time() + seconds
    while time.time() < deadline:
        if check():
            return
        time.sleep( 0.05 )
    raise AssertionError( "timed out" )


@pytest.fixture
def world( tmp_path: Path ):
    sssf = tmp_path / "sssf.db"
    db = sqlite3.connect( sssf )
    db.execute( "PRAGMA journal_mode=WAL" )
    db.execute( "CREATE TABLE phases ( phase_id TEXT PRIMARY KEY, adw_id TEXT, seq INT, name TEXT,"
                " status TEXT, error TEXT, started_at TEXT, ended_at TEXT )" )
    db.close()
    script = tmp_path / "fake_adw.py"
    script.write_text( f"DB = { str( sssf )!r }\nPHASES = { PHASES!r }\n" + FAKE_ADW )
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    ( inbox / "letter.pdf" ).write_bytes( b"%PDF a letter, not a bill" )
    spec = AdwSpec( name="fake_intake", script=str( script ), python=sys.executable, cwd=str( tmp_path ),
                    prompt="test", agent="mazda", phases=PHASES, content_param="scan",
                    params={ "scan": ParamSpec( flag="--scan", kind="path", required=True )})
    n8n = StandInN8n([ *PHASES, "result" ])
    dashboard = Path.home() / "letta-code" / "dashboard"
    try:
        signal = KernelFileSignal([ sssf.with_name( "sssf.db-wal" ), sssf ], dashboard )
    except ( ImportError, OSError ):
        signal = PokeSignal()
    bridge = AdwBridge({ spec.name: spec }, SqliteRunStore( tmp_path / "state" / "runs.sqlite3" ),
                       SubprocessAdwLauncher(), SssfPhaseReader( sssf ), ResultFileSummary(),
                       N8nResumeNotifier( n8n.base ), signal, JsonRunLedger( tmp_path / "state" / "ledger.json" ),
                       type( "Clock", (), { "now": staticmethod( time.time )})(), inbox, tmp_path / "runs",
                       heartbeat_seconds=30 )   # long: only the kernel and pokes may move it
    stop = threading.Event()
    threading.Thread( target=bridge.run_forever, args=( stop, ), daemon=True ).start()
    server = make_server( bridge, "127.0.0.1", 0 )
    threading.Thread( target=server.serve_forever, daemon=True ).start()
    yield { "api": f"http://127.0.0.1:{ server.server_address[ 1 ]}", "n8n": n8n, "tmp": tmp_path,
            "signal": signal }
    stop.set()
    server.shutdown()
    n8n.server.shutdown()


def test_one_run_from_n8n_to_the_adw_and_back( world ):
    api, n8n = world[ "api" ], world[ "n8n" ]
    resume = f"{ n8n.base }/webhook-waiting/501"
    start = { "adw": "fake_intake", "correlation_id": "demo-1", "params": { "scan": "letter.pdf" },
              "resume_url": resume, "n8n_execution_id": "501" }
    status, run = _post( f"{ api }/runs", start )
    assert status == 201 and run[ "duplicate" ] is False and run[ "status" ] == "running"

    status, again = _post( f"{ api }/runs", start )
    assert status == 200 and again[ "duplicate" ] and again[ "adw_id" ] == run[ "adw_id" ]
    status, conflict = _post( f"{ api }/runs", { **start, "correlation_id": "demo-2" })
    assert status == 409 and conflict[ "running_correlation_id" ] == "demo-1"

    _until( lambda: "result" in n8n.heard, seconds=10 )        # well inside the 30 s heartbeat
    assert n8n.heard == [ *PHASES, "result" ]
    final = n8n.bodies[ -1 ]
    assert final[ "accepted" ] and final[ "outcome" ] == "not_financial" and final[ "correlation_id" ] == "demo-1"
    assert "SECRET" not in json.dumps( n8n.bodies ) and "9.99" not in json.dumps( n8n.bodies )

    record = _get( f"{ api }/runs/demo-1" )
    assert record[ "status" ] == "succeeded" and record[ "attempts" ] == 2
    assert [ p[ "status" ] for p in record[ "phases" ]] == [ "success" ] * len( PHASES )
    _until( lambda: json.loads(( world[ "tmp" ] / "state" / "ledger.json" ).read_text())[ 0 ][ "status" ] == "succeeded" )
    assert len( list(( world[ "tmp" ] / "runs" ).iterdir())) == 1        # one process, ever


def test_phases_move_by_the_kernels_word_not_a_timer( world ):
    if not isinstance( world[ "signal" ], KernelFileSignal ):
        pytest.skip( "the dashboard's live_topics watcher is not on this machine" )
    sssf = world[ "tmp" ] / "sssf.db"
    seen = KernelFileSignal([ sssf.with_name( "sssf.db-wal" ), sssf ], Path.home() / "letta-code" / "dashboard" )
    time.sleep( 0.2 )
    started = time.time()
    db = sqlite3.connect( world[ "tmp" ] / "sssf.db", isolation_level=None )
    db.execute( "INSERT INTO phases VALUES ( 'x_1', 'x', 1, 'normalize', 'fail', NULL, 'now', NULL )" )
    seen.wait( 5 )
    assert time.time() - started < 2


def test_the_interface_refuses_browsers_and_bad_requests( world ):
    api = world[ "api" ]
    status, _ = _post( f"{ api }/runs", { "adw": "fake_intake", "correlation_id": "x" },
                       { "Origin": "http://example.com" })
    assert status == 403
    status, body = _post( f"{ api }/runs", { "adw": "fake_intake", "correlation_id": "bad id!" })
    assert status == 400 and "correlation_id" in body[ "fields" ]
    status, body = _post( f"{ api }/runs", { "adw": "nope", "correlation_id": "x" })
    assert status == 400 and "no ADW named" in body[ "error" ]
    status, body = _post( f"{ api }/runs", { "adw": "fake_intake", "correlation_id": "x",
                                             "params": { "scan": "letter.pdf" },
                                             "resume_url": "http://example.com/webhook-waiting/1" })
    assert status == 400 and "resume_url" in body[ "error" ]
