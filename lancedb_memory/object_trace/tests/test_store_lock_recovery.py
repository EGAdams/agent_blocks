"""A write that meets a lock must not leave its transaction open.

2026-12-26, SQMC: one locked write in Bridge Live kept its read snapshot for the life of the process. Every later
write on that connection failed with "database is locked", and no checkpoint could pass it, so the write-ahead log
grew to 391 MB beside a 235 MB database.
"""
from __future__ import annotations

import sqlite3
import time
from pathlib import Path

import pytest

from object_trace.adapters.sqlite_store import SqliteTraceStore
from object_trace.models import TraceEvent, TraceObject


def _object( name: str ) -> TraceObject:
    return TraceObject( object_id=name, kind="bridge.task", created_at=time.time(), state="running" )


def _event( name: str ) -> TraceEvent:
    return TraceEvent( event_id=name, object_id="a", at=time.time(), kind="progress" )


WRITES = { "put_object": lambda s: s.put_object( _object( "b" )), "put_event": lambda s: s.put_event( _event( "e1" )),
           "prune": lambda s: s.prune() }


@pytest.mark.parametrize( "write", WRITES.values(), ids=WRITES.keys())
def test_a_locked_write_lets_go_so_later_writes_and_checkpoints_work( tmp_path: Path, write ) -> None:
    path  = tmp_path / "trace.db"
    store = SqliteTraceStore( path )
    store.put_object( _object( "a" ))
    store._conn.execute( "PRAGMA busy_timeout=20" )
    other = sqlite3.connect( path, isolation_level=None )
    other.execute( "BEGIN IMMEDIATE" )
    other.execute( "UPDATE trace_objects SET label = 'held'" )
    with pytest.raises( sqlite3.OperationalError, match="locked" ):
        write( store )
    other.execute( "COMMIT" )

    assert not store._conn.in_transaction
    assert store.put_event( _event( "e2" )), "the store recovers once the lock is gone"
    busy, frames, done = other.execute( "PRAGMA wal_checkpoint(TRUNCATE)" ).fetchone()
    assert ( busy, frames, done ) == ( 0, 0, 0 ), "nothing pins the write-ahead log"
    other.close()
    store.close()
