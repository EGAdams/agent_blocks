"""INoteReads over the existing Dad Home Notes ADW (`adws/adw_dad_home_note.py`), run with the worker's own
interpreter. The arguments go in on stdin (`--args -`), never on the command line, and only the two read actions
are accepted here as well as in the agent. The ADW prints its Answer as its last stdout line; its SSSF lifecycle
log goes before it, and the ADW id is in that answer."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from ..deploy_agent import DeployCommandFailed

READ_ACTIONS = frozenset({ "list", "read" })


class RunningNoteRead:
    def __init__( self, process: subprocess.Popen, out: Path, err: Path, hard_limit: float, started: float ) -> None:
        self._p, self._out, self._err = process, out, err
        self._limit, self._started = hard_limit, started

    def poll( self ) -> dict | None:
        code = self._p.poll()
        if code is None:
            if time.monotonic() - self._started > self._limit:
                self.stop()
                raise DeployCommandFailed( "the Notes ADW hung and was stopped" )
            return None
        try:
            lines = [ l for l in self._out.read_text( encoding="utf-8", errors="replace" ).splitlines() if l.strip()]
            answer = json.loads( lines[ -1 ]) if lines else None
        except ( OSError, ValueError ):
            answer = None
        finally:
            self._cleanup()
        if not isinstance( answer, dict ) or "ok" not in answer:
            raise DeployCommandFailed( f"exit status { code }, no answer line" )
        return answer

    def stop( self ) -> None:
        if self._p.poll() is None:
            self._p.kill()
            self._p.wait( timeout=10 )
        self._cleanup()

    def _cleanup( self ) -> None:
        for path in ( self._out, self._err ):
            path.unlink( missing_ok=True )


class DadHomeNoteReads:
    def __init__( self, adw: Path, cwd: Path, python: str = sys.executable, hard_limit: float = 90.0 ) -> None:
        self._adw, self._cwd, self._python, self._limit = adw, cwd, python, hard_limit

    def argv( self ) -> list[ str ]:
        return [ self._python, str( self._adw ), "--args", "-" ]

    def start( self, args: dict[ str, str ]) -> RunningNoteRead:
        if args.get( "action" ) not in READ_ACTIONS or set( args ) - { "action", "note_id" }:
            raise DeployCommandFailed( "only list and read are run from here" )
        paths = []
        for kind in ( "out", "err" ):
            handle, path = tempfile.mkstemp( prefix=f"dad_notes_{ kind }_" )
            os.close( handle )
            paths.append( Path( path ))
        out, err = paths
        try:
            with open( out, "wb" ) as stdout, open( err, "wb" ) as stderr:
                process = subprocess.Popen( self.argv(), cwd=self._cwd, stdin=subprocess.PIPE, stdout=stdout,
                                            stderr=stderr, start_new_session=True,
                                            env={ **os.environ, "PYTHONUNBUFFERED": "1" })
                process.stdin.write( json.dumps( args ).encode( "utf-8" ))
                process.stdin.close()
        except OSError as exc:
            for path in paths:
                path.unlink( missing_ok=True )
            raise DeployCommandFailed( f"could not start the Notes ADW ({ type( exc ).__name__ })" ) from None
        return RunningNoteRead( process, out, err, self._limit, time.monotonic())
