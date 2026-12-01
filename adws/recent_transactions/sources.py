"""Where the Cashy read comes from: the --json-out file of adw_cashy_recent_transactions.py."""
from __future__ import annotations

import json
from pathlib import Path

from .models import CashyRead, CashyRow

BANK_NAMES = { "fifth_third": "Fifth Third Bank" }


class JsonFileReadSource:
    """Reads one result file. `last4` / `bank` override whatever the result names, for a read taken off
    a page that was already open (Cashy then does not know which account it is looking at)."""

    def __init__( self, path: Path, last4: str = "", bank: str = "" ):
        self._path = path
        self._last4 = last4
        self._bank = bank

    def read( self ) -> CashyRead:
        try:
            result = json.loads( self._path.read_text())
        except ( OSError, ValueError ) as exc:
            return CashyRead( ok=False, problem=f"could not read { self._path }: { exc }" )
        data    = result.get( "data" ) or {}
        private = data.get( "private" ) or {}
        if not result.get( "ok" ) or "transactions" not in private:
            return CashyRead( ok=False, problem=str( result.get( "line" ) or "the result holds no transactions" ))
        account = private.get( "account" ) or {}
        bank_key = self._bank or str(( data.get( "session" ) or {}).get( "bank" ) or "" )
        return CashyRead( ok=True, last4=self._last4 or str( account.get( "last4" ) or "" ),
                          bank=BANK_NAMES.get( bank_key, bank_key.replace( "_", " " ).title()),
                          rows=[ CashyRow( **r ) for r in private[ "transactions" ]],
                          screenshot=str( private.get( "sign_in_screenshot" ) or "" ))
