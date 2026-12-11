"""The bridge's loopback HTTP interface, for n8n's HTTP Request node.

POST /runs           start (or find) one run              201 new, 200 already known
GET  /runs/<id>      one run, by correlation id
GET  /runs           the last day's runs
GET  /health         is the bridge up

Loopback only, bodies at most 64 KiB, and a request that carries a browser Origin is
refused, so a web page open on this machine can't start a run.
"""
from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlsplit

from pydantic import ValidationError

from .bridge import AdwBridge, RunConflict
from .models import RunRecord, StartRequest
from .table import RequestRefused

MAX_BODY = 64 * 1024


def run_view( record: RunRecord, duplicate: bool | None = None ) -> dict:
    view = record.model_dump( mode="json", exclude={ "resume_url", "pid", "run_dir" })
    view[ "phase" ] = record.current_phase()
    if duplicate is not None:
        view[ "duplicate" ] = duplicate
    return view


def make_server( bridge: AdwBridge, host: str, port: int ) -> ThreadingHTTPServer:
    if host not in ( "127.0.0.1", "::1", "localhost" ):
        raise ValueError( "the bridge listens on loopback only" )

    class Handler( BaseHTTPRequestHandler ):
        server_version = "adw-n8n-bridge"

        def log_message( self, *_args ) -> None:          # bodies never reach a log
            return

        def _send( self, status: int, body: dict ) -> None:
            data = json.dumps( body ).encode()
            self.send_response( status )
            self.send_header( "Content-Type", "application/json" )
            self.send_header( "Content-Length", str( len( data )))
            self.end_headers()
            self.wfile.write( data )

        def _refuse_browser( self ) -> bool:
            if self.headers.get( "Origin" ):
                self._send( 403, { "error": "browser requests are refused" })
                return True
            return False

        def do_GET( self ) -> None:
            if self._refuse_browser():
                return
            path = urlsplit( self.path ).path.rstrip( "/" )
            if path == "/health":
                self._send( 200, { "ok": True, "running": sum( 1 for r in bridge.recent() if r.active )})
            elif path == "/runs":
                self._send( 200, { "runs": [ run_view( r ) for r in bridge.recent()]})
            elif path.startswith( "/runs/" ):
                record = bridge.get( unquote( path[ len( "/runs/" ):]))
                self._send( 200, run_view( record )) if record else self._send( 404, { "error": "no such run" })
            else:
                self._send( 404, { "error": "not found" })

        def do_POST( self ) -> None:
            if self._refuse_browser():
                return
            if urlsplit( self.path ).path.rstrip( "/" ) != "/runs":
                self._send( 404, { "error": "not found" })
                return
            try:
                length = int( self.headers.get( "Content-Length", "0" ))
            except ValueError:
                length = -1
            if length < 0 or length > MAX_BODY:
                self._send( 413, { "error": f"the body must be at most { MAX_BODY } bytes" })
                return
            try:
                request = StartRequest.model_validate_json( self.rfile.read( length ))
            except ValidationError as error:
                fields = sorted({ ".".join( str( p ) for p in e[ "loc" ]) or "body" for e in error.errors()})
                self._send( 400, { "error": "invalid request", "fields": fields })
                return
            try:
                record, duplicate = bridge.start( request )
            except RunConflict as conflict:
                self._send( 409, { "error": str( conflict ), "running_correlation_id": conflict.running.correlation_id })
                return
            except RequestRefused as refused:
                self._send( 400, { "error": str( refused )})
                return
            self._send( 200 if duplicate else 201, run_view( record, duplicate ))

    return ThreadingHTTPServer(( host, port ), Handler )
