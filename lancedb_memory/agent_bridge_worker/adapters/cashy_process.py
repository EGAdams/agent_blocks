"""ICashyCommands over `adws/adw_cashy_<op>.py`, run with `uv run` as a child process; ITabTitles over loopback CDP.

The ADW comes from a fixed table; every value is passed as `--flag=value`, so a value that starts with a dash is still
just a value. The ADW writes its outcome to a private temp file (`--json-out`). The Chrome it drives is the debug
Chrome on this machine's loopback (port 9222): nothing here listens, and nothing reaches another machine.
"""
from __future__ import annotations

import json
import os
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path

from ..cashy_agent import ADWS, CashyCommandFailed

BOOLEAN = frozenset({ "launch_chrome" })


class RunningCashyCommand:
    def __init__( self, process: subprocess.Popen, out: Path, err: Path, result: Path, hard_limit: float, started: float ) -> None:
        self._p, self._out, self._err, self._result = process, out, err, result
        self._limit, self._started = hard_limit, started

    def poll( self ) -> dict | None:
        code = self._p.poll()
        if code is None:
            if time.monotonic() - self._started > self._limit:
                self.stop()
                raise CashyCommandFailed( "the Cashy workflow hung and was stopped" )
            return None
        try:
            answer = json.loads( self._result.read_text( encoding="utf-8" )) if self._result.stat().st_size else None
            tail   = self._err.read_text( encoding="utf-8", errors="replace" )[ -300: ]
        except ( OSError, ValueError ):
            answer, tail = None, ""
        finally:
            self._cleanup()
        if not isinstance( answer, dict ):
            raise CashyCommandFailed( f"exit status { code }, no outcome file{ ': ' + tail.strip().splitlines()[ -1 ] if tail.strip() else '' }" )
        return answer

    def stop( self ) -> None:
        if self._p.poll() is None:
            self._p.kill()
            self._p.wait( timeout=10 )
        self._cleanup()

    def _cleanup( self ) -> None:
        for path in ( self._out, self._err, self._result ):
            path.unlink( missing_ok=True )


class UvCashyCommands:
    def __init__( self, uv: Path, adws: Path, cwd: Path, port: int = 9222, hard_limit: float = 240.0 ) -> None:
        self._uv, self._adws, self._cwd, self._port, self._limit = uv, adws, cwd, port, hard_limit

    def argv( self, adw: str, flags: dict[ str, str ], result: str ) -> list[ str ]:
        if adw not in set( ADWS.values()):
            raise CashyCommandFailed( f"no such Cashy workflow { adw }" )
        argv = [ str( self._uv ), "run", "--quiet", str( self._adws / f"adw_cashy_{ adw }.py" )]
        for name, value in sorted( flags.items()):
            if name in BOOLEAN:
                if value == "true":
                    argv.append( "--" + name.replace( "_", "-" ))
            else:
                argv.append( f"--{ name.replace( '_', '-' )}={ value }" )
        return argv + [ f"--port={ self._port }", f"--json-out={ result }" ]

    def start( self, adw: str, flags: dict[ str, str ]) -> RunningCashyCommand:
        fd_out, out = tempfile.mkstemp( prefix="cashy_out_" )
        fd_err, err = tempfile.mkstemp( prefix="cashy_err_" )
        fd_res, res = tempfile.mkstemp( prefix="cashy_res_" )
        os.close( fd_res )
        try:
            # A new session: the Chrome a launch starts must outlive this run and a worker restart.
            process = subprocess.Popen( self.argv( adw, flags, res ), cwd=self._cwd, stdin=subprocess.DEVNULL,
                                        stdout=fd_out, stderr=fd_err, env={ **os.environ, "PYTHONUNBUFFERED": "1" },
                                        start_new_session=True )
        except OSError as exc:
            for fd in ( fd_out, fd_err ):
                os.close( fd )
            for path in ( out, err, res ):
                Path( path ).unlink( missing_ok=True )
            raise CashyCommandFailed( f"could not start uv ({ type( exc ).__name__ })" ) from None
        os.close( fd_out )
        os.close( fd_err )
        return RunningCashyCommand( process, Path( out ), Path( err ), Path( res ), self._limit, time.monotonic())


class UvBankDesktop:
    """IBankDesktop over `adws/adw_r46_bank_desktop.py`: the bank's login page on screen, no DevTools."""

    def __init__( self, uv: Path, adws: Path, cwd: Path, timeout_seconds: float = 90.0 ) -> None:
        self._argv = [ str( uv ), "run", "--quiet", str( adws / "adw_r46_bank_desktop.py" )]
        self._cwd, self._timeout = cwd, timeout_seconds

    def show( self, bank: str, task_id: str ) -> str:
        fd, result = tempfile.mkstemp( prefix="bank_desk_" )
        os.close( fd )
        try:
            subprocess.run( self._argv + [ f"--bank={ bank }", f"--task-id={ task_id }", f"--json-out={ result }" ],
                            cwd=self._cwd, stdin=subprocess.DEVNULL, capture_output=True, timeout=self._timeout )
            answer = json.loads( Path( result ).read_text( encoding="utf-8" ))
        except ( OSError, ValueError, subprocess.TimeoutExpired ) as exc:
            raise CashyCommandFailed( f"the desktop workflow gave no outcome ({ type( exc ).__name__ })" ) from None
        finally:
            Path( result ).unlink( missing_ok=True )
        if not answer.get( "ok" ):
            raise CashyCommandFailed( str( answer.get( "error", "unknown" ))[ :200 ])
        return "The bank's login page is open and in front on this computer's screen; sign in there."


class LoopbackTabTitles:
    """A tab's title from the debug Chrome's own target list, on 127.0.0.1 only."""

    def __init__( self, port: int = 9222, timeout_seconds: float = 3.0 ) -> None:
        self._url, self._timeout = f"http://127.0.0.1:{ port }/json/list", timeout_seconds

    def title( self, target_id: str ) -> str:
        with urllib.request.urlopen( self._url, timeout=self._timeout ) as response:   # noqa: S310 -- fixed loopback URL
            targets = json.loads( response.read().decode( "utf-8" ))
        return next(( str( t.get( "title" ) or "" ) for t in targets if t.get( "id" ) == target_id ), "" )


class UvHandsFree:
    """IHandsFree over `adws/adw_r46_chrome_allow.py` and `adws/adw_r46_bank_press_login.py`."""

    def __init__( self, uv: Path, adws: Path, cwd: Path, timeout_seconds: float = 90.0 ) -> None:
        self._uv, self._adws, self._cwd, self._timeout = str( uv ), adws, cwd, timeout_seconds

    def allow_chrome( self, approved_by: str, words: str, task_id: str ) -> str:
        answer = self._run( "adw_r46_chrome_allow.py", [ f"--approved-by={ approved_by }", f"--words={ words }" ], task_id )
        if answer.get( "pressed" ):
            return "I pressed Allow in Chrome, because you said to. Cashy is connected."
        return "Cashy was already connected to Chrome, so there was nothing to allow."

    def press_login( self, bank: str, task_id: str ) -> str:
        return str( self._run( "adw_r46_bank_press_login.py", [ f"--bank={ bank }" ], task_id ).get( "title_after", "" ))

    def _run( self, script: str, flags: list[ str ], task_id: str ) -> dict:
        fd, result = tempfile.mkstemp( prefix="hands_free_" )
        os.close( fd )
        argv = [ self._uv, "run", "--quiet", str( self._adws / script ), *flags, f"--task-id={ task_id }", f"--json-out={ result }" ]
        try:
            subprocess.run( argv, cwd=self._cwd, stdin=subprocess.DEVNULL, capture_output=True, timeout=self._timeout )
            answer = json.loads( Path( result ).read_text( encoding="utf-8" ))
        except ( OSError, ValueError, subprocess.TimeoutExpired ) as exc:
            raise CashyCommandFailed( f"{ script } gave no outcome ({ type( exc ).__name__ })" ) from None
        finally:
            Path( result ).unlink( missing_ok=True )
        if not answer.get( "ok" ):
            raise CashyCommandFailed( str( answer.get( "error", "unknown" ))[ :200 ])
        return answer
