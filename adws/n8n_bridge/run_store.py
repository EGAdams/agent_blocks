"""SqliteRunStore: one row per correlation id, so a repeated request finds the run it already started."""
from __future__ import annotations

import sqlite3
import threading
from pathlib import Path

from .models import RunRecord

_SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
  correlation_id TEXT PRIMARY KEY,
  adw            TEXT NOT NULL,
  content_sha256 TEXT NOT NULL,
  status         TEXT NOT NULL,
  started_at     REAL NOT NULL,
  record_json    TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS runs_by_content ON runs ( adw, content_sha256, status );
"""


class SqliteRunStore:
    """Implements IRunStore."""

    def __init__( self, path: Path ):
        path.parent.mkdir( parents=True, exist_ok=True, mode=0o700 )
        self._conn = sqlite3.connect( str( path ), check_same_thread=False, isolation_level=None )
        self._conn.execute( "PRAGMA journal_mode=WAL" )
        self._conn.executescript( _SCHEMA )
        self._lock = threading.Lock()

    def get( self, correlation_id: str ) -> RunRecord | None:
        rows = self._select( "WHERE correlation_id = ?", ( correlation_id, ))
        return rows[ 0 ] if rows else None

    def put( self, record: RunRecord ) -> None:
        with self._lock:
            self._conn.execute(
                "INSERT INTO runs ( correlation_id, adw, content_sha256, status, started_at, record_json )"
                " VALUES ( ?, ?, ?, ?, ?, ? ) ON CONFLICT ( correlation_id ) DO UPDATE SET"
                " status = excluded.status, record_json = excluded.record_json",
                ( record.correlation_id, record.adw, record.content_sha256, record.status,
                  record.started_at, record.model_dump_json()))

    def active( self ) -> list[ RunRecord ]:
        return self._select( "WHERE status = 'running' ORDER BY started_at", ())

    def active_for_content( self, adw: str, content_sha256: str ) -> RunRecord | None:
        rows = self._select( "WHERE adw = ? AND content_sha256 = ? AND status = 'running'",
                             ( adw, content_sha256 ))
        return rows[ 0 ] if rows else None

    def recent( self, since: float, limit: int ) -> list[ RunRecord ]:
        return self._select( "WHERE status = 'running' OR started_at >= ? ORDER BY started_at DESC LIMIT ?",
                             ( since, limit ))

    def _select( self, where: str, args: tuple ) -> list[ RunRecord ]:
        with self._lock:
            rows = self._conn.execute( f"SELECT record_json FROM runs { where }", args ).fetchall()
        return [ RunRecord.model_validate_json( row[ 0 ]) for row in rows ]
