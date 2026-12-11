"""SubprocessAdwLauncher: one detached ADW process per run, its output kept in the run's own folder.

The ADW's console output can name vendors and amounts, so it goes to files only the
service user can read, never to n8n. A reaper thread reports the exit code.
"""
from __future__ import annotations

import os
import subprocess
import threading
from pathlib import Path
from typing import Callable

from .models import AdwSpec, RunRecord
from .table import expand


class SubprocessAdwLauncher:
    """Implements IAdwLauncher."""

    def launch( self, spec: AdwSpec, record: RunRecord, argv: list[ str ],
                on_exit: Callable[[ str, int ], None ]) -> int:
        run_dir = Path( record.run_dir )
        run_dir.mkdir( parents=True, exist_ok=True, mode=0o700 )
        command = [ expand( spec.python ), spec.script, spec.prompt, *argv,
                    spec.result_flag, str( run_dir / "result.json" ),
                    spec.adw_id_flag, record.adw_id ]
        old = os.umask( 0o077 )
        try:
            with open( run_dir / "stdout.log", "ab" ) as out, open( run_dir / "stderr.log", "ab" ) as err:
                process = subprocess.Popen( command, cwd=expand( spec.cwd ), stdin=subprocess.DEVNULL,
                                            stdout=out, stderr=err, start_new_session=True )
        finally:
            os.umask( old )
        threading.Thread( target=self._reap, args=( process, record.correlation_id, on_exit ),
                          name=f"reap-{ record.adw_id }", daemon=True ).start()
        return process.pid

    @staticmethod
    def _reap( process: subprocess.Popen, correlation_id: str, on_exit: Callable[[ str, int ], None ]) -> None:
        on_exit( correlation_id, process.wait())

    def alive( self, pid: int, adw_id: str ) -> bool:
        """A pid is this run's only while its command line still names the run's ADW id."""
        try:
            return adw_id.encode() in Path( f"/proc/{ pid }/cmdline" ).read_bytes()
        except OSError:
            return False
