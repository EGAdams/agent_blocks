"""The ledger of what Recent Transactions runs stored: `recently_stored.json` in the dashboard's ADW Generated
folder, read by the dashboard's Recently Stored tab so a person can verify each row. Append-only by id.

An entry may carry a `warning`: the tab draws a yellow comment corner on that row, its text the tooltip. A warned
expense that some earlier import stored (Bank 6285's DTE bill, beside Bank 5938's) is added too, so the two rows
are checked side by side."""
from __future__ import annotations

import json
import subprocess
import tempfile
import time
from pathlib import Path

LEDGER_NAME = "recently_stored.json"
KEEP = 500


def merge( existing: dict, ids: list[ int ], org_id: int, run: str, now: float,
           warnings: dict[ int, str ] | None = None ) -> dict:
    """Add `ids` (and any warned id) once each, attach each warning, keep the newest KEEP entries. Pure."""
    warnings = { int( k ): v for k, v in ( warnings or {} ).items() if int( k ) > 0 and v }
    entries = [ e for e in ( existing.get( "entries" ) or [] ) if isinstance( e, dict ) and str( e.get( "id", "" )).isdigit() ]
    seen = { int( e[ "id" ]) for e in entries }
    for i in [ *ids, *warnings ]:
        if i > 0 and i not in seen:
            entries.append( { "id": i, "org_id": org_id, "run": run, "stored_at": now } )
            seen.add( i )
    for entry in entries:
        if int( entry[ "id" ]) in warnings:
            entry[ "warning" ] = warnings[ int( entry[ "id" ])]
    return { "entries": entries[ -KEEP: ] }


def warnings_by_id( warnings: list ) -> dict[ int, str ]:
    """Each StoreWarning as a note on its own row, and a pointer back from every expense it resembles."""
    out: dict[ int, str ] = {}
    for w in warnings:
        if w.expense_id <= 0:   # a dry run's row: nothing was stored, so nothing to mark
            continue
        out[ w.expense_id ] = w.message
        for other in w.related_expense_ids:
            out.setdefault( other, f"Same day and same amount as expense { w.expense_id }, stored from another "
                                   "statement as a separate bill. Check that both bills are real." )
    return out


class FileStoredLedger:
    """Here, or on the dashboard's machine over ssh/scp."""

    def __init__( self, directory: str, host: str = "" ):
        self._directory, self._host = directory, host

    def record( self, ids: list[ int ], org_id: int, run: str, warnings: dict[ int, str ] | None = None ) -> int:
        if not ids and not warnings:
            return 0
        merged = merge( self._load(), ids, org_id, run, time.time(), warnings )
        self._save( merged )
        return len( merged[ "entries" ])

    def _load( self ) -> dict:
        try:
            if not self._host:
                return json.loads(( Path( self._directory ).expanduser() / LEDGER_NAME ).read_text())
            done = subprocess.run( [ "ssh", self._host, f"cat { self._directory }/{ LEDGER_NAME }" ], capture_output=True, text=True, timeout=60 )
            return json.loads( done.stdout ) if done.returncode == 0 else {}
        except ( OSError, ValueError, subprocess.SubprocessError ):
            return {}

    def _save( self, data: dict ) -> None:
        if not self._host:
            target = Path( self._directory ).expanduser()
            target.mkdir( parents=True, exist_ok=True )
            ( target / LEDGER_NAME ).write_text( json.dumps( data ))
            return
        with tempfile.TemporaryDirectory() as tmp:
            local = Path( tmp ) / LEDGER_NAME
            local.write_text( json.dumps( data ))
            subprocess.run( [ "scp", "-q", str( local ), f"{ self._host }:{ self._directory }/{ LEDGER_NAME }" ], check=True, timeout=60 )
