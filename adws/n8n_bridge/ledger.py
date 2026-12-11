"""JsonRunLedger: bridge runs in the supervisor's task shape (`TaskObservation`), one JSON list.

The file is rewritten on every heartbeat, so its age is the bridge's heartbeat: the
supervisor treats an old file as a bridge that stopped watching. Rows hold ids,
phase names, outcomes and counts -- never a document's contents, an amount or a vendor.
"""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

from .models import RunRecord


def ledger_row( record: RunRecord ) -> dict:
    """One run as the supervisor reads a task. A run n8n could not be told about is a failure too."""
    if record.active:
        status = "running"
    elif record.status == "succeeded" and not record.delivery_error:
        status = "succeeded"
    else:
        status = "failed"
    summary = record.summary
    return {
        "id": f"n8n-adw:{ record.correlation_id }",
        "status": status,
        "attempts": record.attempts,
        "queued_at": record.started_at,
        "started_at": record.started_at,
        "last_update": record.last_update,
        "last_progress_at": record.last_progress_at,
        "completed_at": record.ended_at,
        "agent": record.agent,
        "operation": record.adw,
        "lane": "n8n",
        "adw_id": record.adw_id,
        "correlation_id": record.correlation_id,
        "parent_correlation_id": record.parent_correlation_id,
        "n8n_execution_id": record.n8n_execution_id,
        "phase": record.current_phase(),
        "phases_done": sum( 1 for p in record.phases if p.status in ( "success", "fail", "not_run" )),
        "outcome": summary.outcome if summary else None,
        "review_pending": summary.review_pending if summary else False,
        "error": record.delivery_error or record.error,
    }


class JsonRunLedger:
    """Implements IRunLedger. Written atomically, readable only by the service user."""

    def __init__( self, path: Path ):
        self._path = path

    def write( self, records: list[ RunRecord ], now: float ) -> None:
        self._path.parent.mkdir( parents=True, exist_ok=True, mode=0o700 )
        rows = [ ledger_row( record ) for record in records ]
        handle, temporary = tempfile.mkstemp( dir=self._path.parent, prefix=".ledger-" )
        try:
            with os.fdopen( handle, "w" ) as out:
                json.dump( rows, out, indent=1 )
            os.replace( temporary, self._path )
        except BaseException:
            Path( temporary ).unlink( missing_ok=True )
            raise
