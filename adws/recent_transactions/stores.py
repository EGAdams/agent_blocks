"""Mazda's own statement store, run as a subprocess -- here or over SSH on the machine that holds the books.

`store_statement_transactions.py` is the tool Mazda used for the 2025 statements: it checks each row for a
duplicate, resolves the vendor, stores what is new (uncategorized rows wait for review) and attaches the
source document. This module only builds its command line and reads its one JSON report."""
from __future__ import annotations

import json
import shlex
import shutil
import subprocess
import tempfile
from pathlib import Path

from .models import OrgDecision, ShapedStatement, StoreOutcome, StoreWarning

TOOL = "tools/receipt_scanning_tools/store_statement_transactions.py"


class ShellStatementStore:
    def __init__( self, host: str = "", rol_dir: str = "~/rol_finances", python: str = ".venv/bin/python", timeout: int = 300 ):
        self._host, self._rol_dir, self._python, self._timeout = host, rol_dir, python, timeout

    def store( self, statement: ShapedStatement, evidence: Path, org: OrgDecision, apply: bool,
               companions: list[ Path ] | None = None ) -> StoreOutcome:
        if not statement.transactions:
            return StoreOutcome( ran=False, dry_run=not apply, ok=True, error="no debits to store" )
        companions = [ c for c in companions or [] if c.is_file()]
        with tempfile.TemporaryDirectory() as tmp:
            parse_file = Path( tmp ) / "statement.json"
            parse_file.write_text( json.dumps( statement.parse_dict()))
            try:
                where = self._stage( [ parse_file, evidence, *companions ])
                done = self._run( self._command( where, parse_file.name, evidence.name, statement, org, apply,
                                                 [ c.name for c in companions ]))
            except ( OSError, subprocess.SubprocessError ) as exc:
                return StoreOutcome( ran=False, dry_run=not apply, error=f"{ type( exc ).__name__ }: { exc }" )
        return self._outcome( done, apply )

    def _stage( self, files: list[ Path ]) -> str:
        """One folder holding every file the tool is given, here or on the host (they come from two folders here)."""
        made = ( self._run( [ "ssh", self._host, "mktemp -d" ]).stdout.strip() if self._host
                 else tempfile.mkdtemp( prefix="recent_transactions_" ))
        if self._host:
            subprocess.run( [ "scp", "-q", *map( str, files ), f"{ self._host }:{ made }/" ], check=True, timeout=self._timeout )
        else:
            for f in files:
                shutil.copy2( f, Path( made ) / f.name )
        return made

    def _command( self, where: str, parse_name: str, source_name: str, statement: ShapedStatement,
                  org: OrgDecision, apply: bool, companion_names: list[ str ] | None = None ) -> list[ str ]:
        tool = [ self._python, TOOL, "-f", f"{ where }/{ parse_name }", "--source-file", f"{ where }/{ source_name }",
                 "--bank-name", statement.bank_name, "--account-last4", statement.account_last4,
                 "--account-last4-source", "known_cards_workbook" if org.known else "operator",
                 "--org-id", str( org.org_id ), "--document-kind", "source" ]
        for name in companion_names or []:
            tool += [ "--companion-file", f"{ where }/{ name }" ]
        if not apply:
            tool.append( "--dry-run" )
        if not self._host:
            return [ "env", "PYTHONPATH=.", *tool ]
        line = "cd " + self._rol_dir + " && PYTHONPATH=. " + " ".join( shlex.quote( a ) for a in tool )
        return [ "ssh", self._host, line ]

    def _run( self, argv: list[ str ]) -> subprocess.CompletedProcess:
        cwd = None if self._host or argv[ 0 ] == "ssh" else str( Path( self._rol_dir ).expanduser())
        return subprocess.run( argv, capture_output=True, text=True, timeout=self._timeout, cwd=cwd )

    @staticmethod
    def _outcome( done: subprocess.CompletedProcess, apply: bool ) -> StoreOutcome:
        text = done.stdout
        try:
            report = json.loads( text[ text.index( "{" ):] )
        except ValueError:
            return StoreOutcome( ran=True, dry_run=not apply, error=( done.stderr or text or "no report" ).strip()[ -400: ] )
        return StoreOutcome( ran=True, dry_run=bool( report.get( "dry_run" )), ok=bool( report.get( "ok" )) and not report.get( "rejected" ),
                             parsed=int( report.get( "transactions_parsed" ) or 0 ), stored=int( report.get( "stored" ) or 0 ),
                             duplicates=int( report.get( "duplicates" ) or 0 ), uncategorized=int( report.get( "uncategorized" ) or 0 ),
                             failed=int( report.get( "failed" ) or 0 ),
                             expense_ids=[ i for i in report.get( "expense_ids" ) or [] if i > 0 ],
                             duplicate_expense_ids=list( report.get( "duplicate_expense_ids" ) or [] ),
                             problems=list( report.get( "problems" ) or [] ), error=str( report.get( "error" ) or "" ),
                             warnings=[ StoreWarning( expense_id=int( w[ "expense_id" ]),
                                                      related_expense_ids=[ int( r ) for r in w.get( "related_expense_ids" ) or [] ],
                                                      message=str( w.get( "message" ) or "" ))
                                        for w in report.get( "warnings" ) or [] ])
