"""The ledger of what Recent Transactions runs stored: `recently_stored.json` in the dashboard's ADW Generated
folder, read by the dashboard's Recently Stored tab so a person can verify each row. Append-only by id."""
from __future__ import annotations

import json
import subprocess
import tempfile
import time
from pathlib import Path

LEDGER_NAME = "recently_stored.json"
KEEP = 500


def merge( existing: dict, ids: list[ int ], org_id: int, run: str, now: float ) -> dict:
    """Add `ids` once each, keep the newest KEEP entries. Pure."""
    entries = [ e for e in ( existing.get( "entries" ) or [] ) if isinstance( e, dict ) and str( e.get( "id", "" )).isdigit() ]
    seen = { int( e[ "id" ]) for e in entries }
    entries += [ { "id": i, "org_id": org_id, "run": run, "stored_at": now } for i in ids if i > 0 and i not in seen ]
    return { "entries": entries[ -KEEP: ] }


class FileStoredLedger:
    """Here, or on the dashboard's machine over ssh/scp."""

    def __init__( self, directory: str, host: str = "" ):
        self._directory, self._host = directory, host

    def record( self, ids: list[ int ], org_id: int, run: str ) -> int:
        if not ids:
            return 0
        merged = merge( self._load(), ids, org_id, run, time.time())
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
