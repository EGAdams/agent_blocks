"""The Recent Transactions page (an iframe in the dashboard's ROL Finance > Reports tab) and where it is published."""
from __future__ import annotations

import subprocess
import tempfile
from datetime import datetime
from html import escape
from pathlib import Path

from .models import OrgDecision, ShapedStatement, StoreOutcome

PAGE_NAME = "recent_transactions.html"
ORG_NAMES = { 1: "ROL Finance", 3: "Other (not ROL Finance)" }


def render( statement: ShapedStatement, org: OrgDecision, outcome: StoreOutcome, when: datetime ) -> str:
    rows = "".join( f"<tr><td>{ escape( t[ 'date' ])}</td><td>{ escape( t[ 'description' ])}</td>"
                    f"<td class='n'>{ -t[ 'amount' ]:,.2f}</td></tr>" for t in reversed( statement.transactions )) \
           or "<tr><td colspan='3' class='m'>No debits were read.</td></tr>"
    skipped = "".join( f"<li>{ escape( s.description )} <span class='m'>-- { escape( s.reason )}</span></li>" for s in statement.skipped )
    mode = "DRY RUN -- nothing was written" if outcome.dry_run else "stored"
    status = ( f"{ outcome.parsed } debit(s) checked: { outcome.stored } new, { outcome.duplicates } already in the books, "
               f"{ outcome.uncategorized } waiting for a vendor/category, { outcome.failed } failed" ) if outcome.ran \
             else f"Not stored: { escape( outcome.error )}"
    problems = "".join( f"<li>{ escape( p )}</li>" for p in outcome.problems )
    warnings = "".join( f"<li>{ escape( w.message )}</li>" for w in outcome.warnings )
    return ( "<!doctype html><html lang='en'><head><meta charset='utf-8'><title>Recent Transactions</title><style>"
             "body{font-family:Arial,sans-serif;margin:0;padding:20px;background:#f1f5f9;color:#0f172a}"
             "section{background:#fff;border-radius:12px;padding:18px 20px;max-width:1100px;margin:0 auto;box-shadow:0 1px 3px rgba(0,0,0,.08)}"
             "h1{font-size:1.4rem;margin:0 0 4px}table{width:100%;border-collapse:collapse;font-size:.95rem}"
             "th,td{padding:8px 10px;border-bottom:1px solid #e5e7eb;text-align:left}th{background:#0f172a;color:#fff}"
             ".n{text-align:right}.m{color:#6b7280}.tag{display:inline-block;padding:2px 8px;border-radius:8px;background:#e0f2fe}"
             "</style></head><body><section>"
             f"<h1>Recent Transactions</h1><p class='m'>{ escape( statement.bank_name )} &bull;{ escape( statement.account_last4 or '????' )} "
             f"&mdash; <span class='tag'>ORG { org.org_id }: { escape( ORG_NAMES.get( org.org_id, '' ))}</span> ({ escape( org.reason )})<br>"
             f"Read { when:%Y-%m-%d %H:%M } &bull; { mode }</p><p>{ status }.</p>"
             "<table><tr><th>Date</th><th>Description</th><th class='n'>Amount</th></tr>" + rows + "</table>"
             + ( f"<h2>Not stored</h2><ul>{ skipped }</ul>" if skipped else "" )
             + ( f"<h2>Problems</h2><ul>{ problems }</ul>" if problems else "" )
            + ( f"<h2>Warnings -- stored, but a person should check</h2><ul>{ warnings }</ul>" if warnings else "" )
            + "</section></body></html>" )


class FilePagePublisher:
    """Writes the page into the dashboard's ADW Generated folder -- here, or on another machine over scp."""

    def __init__( self, directory: str, host: str = "" ):
        self._directory, self._host = directory, host

    def publish( self, html: str, name: str = PAGE_NAME ) -> str:
        if not self._host:
            target = Path( self._directory ).expanduser()
            target.mkdir( parents=True, exist_ok=True )
            ( target / name ).write_text( html )
            return str( target / name )
        with tempfile.TemporaryDirectory() as tmp:
            local = Path( tmp ) / name
            local.write_text( html )
            subprocess.run( [ "scp", "-q", str( local ), f"{ self._host }:{ self._directory }/{ name }" ], check=True, timeout=120 )
        return f"{ self._host }:{ self._directory }/{ name }"
