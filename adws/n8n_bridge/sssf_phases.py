"""SssfPhaseReader: a run's phases as the ADW debugger recorded them in sssf.db.

The bridge reads the same rows the Object Debugger shows, so n8n and the debugger
can't disagree about a phase. Read-only: the database is opened with mode=ro.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

from .models import PhaseState


class SssfPhaseReader:
    """Implements IPhaseReader."""

    def __init__( self, db_path: Path ):
        self._db_path = db_path

    def read( self, adw_id: str ) -> list[ PhaseState ]:
        if not self._db_path.exists():
            return []
        conn = sqlite3.connect( f"file:{ self._db_path }?mode=ro", uri=True, timeout=5 )
        try:
            rows = conn.execute( "SELECT seq, name, status, started_at, ended_at FROM phases"
                                 " WHERE adw_id = ? ORDER BY seq", ( adw_id, )).fetchall()
        finally:
            conn.close()
        # SSSF inserts a phase as 'fail' and settles it at its end: no end yet means it is running.
        return [ PhaseState( seq=seq, name=name, started_at=started, ended_at=ended,
                             status=( "running" if not ended else "success" if status == "success" else "fail" ))
                 for seq, name, status, started, ended in rows ]
