"""IStatusCommands over `adws/adw_machine_mailbox.py status`, run with the worker's own interpreter (a machine
that only reports its status needs no `uv`; the ADW needs pydantic, which the worker's venv has)."""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from ..deploy_agent import DeployCommandFailed
from .deploy_process import RunningDeployCommand


class MailboxStatusCommands:
    def __init__( self, adw: Path, cwd: Path, python: str = sys.executable, hard_limit: float = 240.0 ) -> None:
        self._adw, self._cwd, self._python, self._limit = adw, cwd, python, hard_limit

    def argv( self, machine: str, result: str ) -> list[ str ]:
        return [ self._python, str( self._adw ), "status", f"--machine={ machine }", f"--json-out={ result }" ]

    def start( self, machine: str ) -> RunningDeployCommand:
        paths = []
        for kind in ( "out", "err", "res" ):
            handle, path = tempfile.mkstemp( prefix=f"computer_status_{ kind }_" )
            os.close( handle )
            paths.append( Path( path ))
        out, err, result = paths
        try:
            with open( out, "wb" ) as stdout, open( err, "wb" ) as stderr:
                process = subprocess.Popen( self.argv( machine, str( result )), cwd=self._cwd, stdin=subprocess.DEVNULL,
                                            stdout=stdout, stderr=stderr, start_new_session=True,
                                            env={ **os.environ, "PYTHONUNBUFFERED": "1" })
        except OSError as exc:
            for path in paths:
                path.unlink( missing_ok=True )
            raise DeployCommandFailed( f"could not start the status ADW ({ type( exc ).__name__ })" ) from None
        return RunningDeployCommand( process, out, err, result, self._limit, time.monotonic())
