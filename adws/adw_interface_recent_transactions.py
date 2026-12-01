#!/usr/bin/env -S uv run
# /// script
# requires-python = ">=3.12"
# dependencies = ["pydantic", "python-dotenv", "pyyaml", "rich"]
# ///
"""ADW Interface Recent Transactions -- take Cashy's read of an account's recent activity through Mazda's
statement store, as if the statement had just been scanned, one observable phase per step.

Cashy's `adw_cashy_recent_transactions.py --json-out` leaves the rows; this ADW does the rest:

* `read`    (code) -- load that result; refuse a failed read.
* `shape`   (code) -- keep the posted debits (debits only), name every row it did not keep and why.
* `route`   (code) -- the account's last four digits decide the organization: in the known accounts
                      workbook -> ORG 1 (ROL Finance); unknown, or EG's own -> ORG 3.
* `store`   (code) -- Mazda's `store_statement_transactions.py`: duplicate check, vendor resolution, insert.
                      Dry run unless `--apply`; the books are written only with `--apply`. The read is archived
                      in a folder of its own (scanned_statements/<year>/<name>/<name>.json), with the picture
                      Cashy kept right after sign-in beside it as <name>.jpg.
* `record`  (code) -- only with `--apply`: the ids it stored go into the ledger the dashboard's "Recently
                      Stored" tab reads, so a person can verify each and every one.
* `publish` (code) -- the "Recent Transactions" page the dashboard's Reports tab shows.

Usage:
    uv run adws/adw_interface_recent_transactions.py "why" --read-file adws/adw_data/recent_transactions/cashy_read.json \\
        [--last4 5938] [--apply] [--store-host adamsl@100.102.209.100] [--publish-host adamsl@100.102.209.100] \\
        [--message-out /tmp/line.txt]

Phases: engineer(request) -> code(read) -> code(shape) -> code(route) -> code(store) -> code(record) -> code(publish)
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from sssf_roles import ( ConsoleLifecycleLog, IApplication, IArgumentParser, IConfigLoader,
                         ILifecycleLog, IPhase, IPhaseExecutor, IPhaseHandle, ISessionFactory,
                         LifecycleLogged, ManualContextPhaseExecutor, PrintLifecycleLog,
                         SessionRunFactory, SssfConfigLoader )

from adw_modules import utils
from adw_modules.data_types import PhaseParams
from adw_modules.runner import Run
from recent_transactions import page
from recent_transactions.ledger import FileStoredLedger, warnings_by_id
from recent_transactions.directory import WorkbookOrgDirectory
from recent_transactions.interfaces import IOrgDirectory, IPagePublisher, IStoredLedger, IReadSource, IStatementShaper, IStatementStore
from recent_transactions.models import CashyRead, OrgDecision, ShapedStatement, StoreOutcome
from recent_transactions.shaping import DebitStatementShaper
from recent_transactions.sources import JsonFileReadSource
from recent_transactions.stores import ShellStatementStore

REQUIRED_AGENTS: list[ str ] = []
DATA_DIR = Path( __file__ ).parent / "adw_data" / "recent_transactions"
SQMC_PAGES = "~/agent_blocks/adws/adw_data/web_pages"


@dataclass( frozen=True )
class RecentTransactionsRequest:
    prompt: str
    read_file: str
    last4: str
    bank: str
    apply: bool
    store_host: str
    publish_host: str
    publish_dir: str
    message_out: str
    config: str
    adw_id: str | None


class RequestCapturePhase( LifecycleLogged, IPhase ):
    def __init__( self, engineer: str, request: RecentTransactionsRequest, logger: ILifecycleLog ):
        LifecycleLogged.__init__( self, logger )
        self._engineer, self._request = engineer, request

    @property
    def params( self ) -> PhaseParams:
        return PhaseParams( name="request", kind="engineer", owner=self._engineer,
                            description="Record which Cashy read is being taken in, and whether the books may be written" )

    def act( self, handle: IPhaseHandle ) -> None:
        r = self._request
        handle.log( input=r.prompt, read_file=r.read_file, apply=r.apply, store_host=r.store_host or "(this machine)" )


class ReadPhase( LifecycleLogged, IPhase ):
    def __init__( self, source: IReadSource, logger: ILifecycleLog ):
        LifecycleLogged.__init__( self, logger )
        self._source = source

    @property
    def params( self ) -> PhaseParams:
        return PhaseParams( name="read", kind="code", owner="cashy",
                            description="Load the rows Cashy read off the account's activity page, and refuse a failed read" )

    def act( self, handle: IPhaseHandle ) -> CashyRead:
        read = self._source.read()
        handle.log( ok=read.ok, rows=len( read.rows ), last4=read.last4 or "(unknown)", problem=read.problem )
        return read


class ShapePhase( LifecycleLogged, IPhase ):
    def __init__( self, shaper: IStatementShaper, read: CashyRead, logger: ILifecycleLog ):
        LifecycleLogged.__init__( self, logger )
        self._shaper, self._read = shaper, read

    @property
    def params( self ) -> PhaseParams:
        return PhaseParams( name="shape", kind="code", owner="mazda",
                            description="Keep the posted debits, in the statement shape the store tool reads, and name every row left out" )

    def act( self, handle: IPhaseHandle ) -> ShapedStatement:
        statement = self._shaper.shape( self._read )
        handle.log( debits=len( statement.transactions ), skipped=len( statement.skipped ),
                    first=statement.first_date, last=statement.last_date )
        return statement


class RoutePhase( LifecycleLogged, IPhase ):
    def __init__( self, directory: IOrgDirectory, last4: str, logger: ILifecycleLog ):
        LifecycleLogged.__init__( self, logger )
        self._directory, self._last4 = directory, last4

    @property
    def params( self ) -> PhaseParams:
        return PhaseParams( name="route", kind="code", owner="mazda",
                            description="Decide the organization from the account's last four digits: known accounts are ROL Finance (ORG 1), the rest ORG 3" )

    def act( self, handle: IPhaseHandle ) -> OrgDecision:
        org = self._directory.org_for( self._last4 )
        handle.log( last4=self._last4 or "(unknown)", org_id=org.org_id, known=org.known, reason=org.reason )
        return org


class StorePhase( LifecycleLogged, IPhase ):
    def __init__( self, store: IStatementStore, statement: ShapedStatement, evidence: Path, org: OrgDecision,
                  apply: bool, logger: ILifecycleLog, companions: list[ Path ] | None = None ):
        LifecycleLogged.__init__( self, logger )
        self._store, self._statement, self._evidence, self._org, self._apply = store, statement, evidence, org, apply
        self._companions = companions or []

    @property
    def params( self ) -> PhaseParams:
        return PhaseParams( name="store", kind="code", owner="mazda",
                            description="Run Mazda's statement store: duplicate check, vendor resolution, insert (a dry run unless --apply)" )

    def act( self, handle: IPhaseHandle ) -> StoreOutcome:
        outcome = self._store.store( self._statement, self._evidence, self._org, self._apply, self._companions )
        handle.log( sign_in_screenshot="filed beside the read" if self._companions else "none from Cashy", ran=outcome.ran, dry_run=outcome.dry_run, ok=outcome.ok, parsed=outcome.parsed, stored=outcome.stored,
                    duplicates=outcome.duplicates, uncategorized=outcome.uncategorized, failed=outcome.failed,
                    error=outcome.error, problems="; ".join( outcome.problems ),
                    warnings=" | ".join( f"{ w.expense_id }: { w.message }" for w in outcome.warnings ))
        return outcome


class RecordPhase( LifecycleLogged, IPhase ):
    def __init__( self, ledger: IStoredLedger, outcome: StoreOutcome, org: OrgDecision, adw_id: str, logger: ILifecycleLog ):
        LifecycleLogged.__init__( self, logger )
        self._ledger, self._outcome, self._org, self._adw_id = ledger, outcome, org, adw_id

    @property
    def params( self ) -> PhaseParams:
        return PhaseParams( name="record", kind="code", owner="dashboard",
                            description="List the stored expense ids for the Recently Stored tab, where a person verifies each one" )

    def act( self, handle: IPhaseHandle ) -> int:
        warned = warnings_by_id( self._outcome.warnings )
        total = ( self._ledger.record( self._outcome.expense_ids, self._org.org_id, self._adw_id, warned )
                  if not self._outcome.dry_run else 0 )
        handle.log( recorded=len( self._outcome.expense_ids ) if not self._outcome.dry_run else 0, ledger_size=total,
                    warned=",".join( str( i ) for i in warned ),
                    skipped_because="dry run" if self._outcome.dry_run else "" )
        return total


class PublishPhase( LifecycleLogged, IPhase ):
    def __init__( self, publisher: IPagePublisher, statement: ShapedStatement, org: OrgDecision,
                  outcome: StoreOutcome, logger: ILifecycleLog ):
        LifecycleLogged.__init__( self, logger )
        self._publisher, self._statement, self._org, self._outcome = publisher, statement, org, outcome

    @property
    def params( self ) -> PhaseParams:
        return PhaseParams( name="publish", kind="code", owner="dashboard",
                            description="Write the Recent Transactions page the dashboard's Reports tab shows" )

    def act( self, handle: IPhaseHandle ) -> str:
        where = self._publisher.publish( page.render( self._statement, self._org, self._outcome, datetime.now()), page.PAGE_NAME )
        handle.log( page=where )
        return where


class ArgparseRecentTransactionsParser( LifecycleLogged, IArgumentParser ):
    def __init__( self, description: str, logger: ILifecycleLog ):
        LifecycleLogged.__init__( self, logger )
        self._description = description

    def parse( self, argv: list[ str ]) -> RecentTransactionsRequest:
        p = argparse.ArgumentParser( description=self._description )
        p.add_argument( "prompt", help="inline text or a path to a prompt file; why this is being run" )
        p.add_argument( "--read-file", default=str( DATA_DIR / "cashy_read.json" ), help="the --json-out of adw_cashy_recent_transactions.py" )
        p.add_argument( "--last4", default="", help="the account's last four digits, when Cashy's read does not name it" )
        p.add_argument( "--bank", default="", help="bank key such as fifth_third, when the read does not name it" )
        p.add_argument( "--apply", action="store_true", help="write the new expenses to the books (default: dry run)" )
        p.add_argument( "--store-host", default="", help="ssh host that holds the books (default: this machine)" )
        p.add_argument( "--publish-host", default="", help="ssh host the dashboard runs on (default: this machine)" )
        p.add_argument( "--publish-dir", default=SQMC_PAGES, help="the dashboard's ADW Generated folder on that host" )
        p.add_argument( "--message-out", default="" )
        p.add_argument( "--config", default="adws/adw_sssf_config/sssf.config.yaml" )
        p.add_argument( "--adw-id", default=None )
        a = p.parse_args( argv )
        return RecentTransactionsRequest( prompt=utils.resolve_prompt( a.prompt ), read_file=a.read_file, last4=a.last4, bank=a.bank,
                                          apply=a.apply, store_host=a.store_host, publish_host=a.publish_host,
                                          publish_dir=a.publish_dir, message_out=a.message_out, config=a.config, adw_id=a.adw_id )


class RecentTransactionsApplication( LifecycleLogged, IApplication ):
    def __init__( self, argument_parser: IArgumentParser, config_loader: IConfigLoader, session_factory: ISessionFactory,
                  phase_executor: IPhaseExecutor, logger: ILifecycleLog ):
        LifecycleLogged.__init__( self, logger )
        self._argument_parser, self._config_loader = argument_parser, config_loader
        self._session_factory, self._phase_executor = session_factory, phase_executor

    def run( self, argv: list[ str ]) -> int:
        request = self._argument_parser.parse( argv )
        cfg = self._config_loader.load( request.config )
        self._config_loader.validate( cfg, REQUIRED_AGENTS )
        run = self._session_factory.create( cfg, request.adw_id )
        log: ILifecycleLog = ConsoleLifecycleLog( run )
        go = self._phase_executor.execute
        go( run, RequestCapturePhase( run.engineer, request, log ))
        read = go( run, ReadPhase( JsonFileReadSource( Path( request.read_file ), request.last4, request.bank ), log ))
        if not read.ok:
            return self._finish( run, request, False, f"Nothing taken in: { read.problem }" )
        statement = go( run, ShapePhase( DebitStatementShaper(), read, log ))
        org = go( run, RoutePhase( WorkbookOrgDirectory(), statement.account_last4, log ))
        evidence = self._evidence( run.adw_id, read, request.read_file )
        picture = self._picture( run.adw_id, read )
        outcome = go( run, StorePhase( ShellStatementStore( request.store_host ), statement, evidence, org, request.apply, log,
                                       [ picture ] if picture else [] ))
        go( run, RecordPhase( FileStoredLedger( request.publish_dir, request.publish_host ), outcome, org, run.adw_id, log ))
        go( run, PublishPhase( page.FilePagePublisher( request.publish_dir, request.publish_host ), statement, org, outcome, log ))
        mode = "Dry run" if outcome.dry_run else "Stored"
        line = ( f"{ mode }: { len( statement.transactions )} debit(s) for { statement.bank_name } {statement.account_last4 or '(last four unknown)' } -> ORG { org.org_id }; "
                 f"{ outcome.stored } new, { outcome.duplicates } already there, { outcome.uncategorized } awaiting vendor review, "
                 f"{ outcome.failed } failed; { len( statement.skipped )} row(s) not stored." ) if outcome.ran \
               else f"Nothing stored: { outcome.error or 'no debits' }."
        return self._finish( run, request, outcome.ran and outcome.ok and outcome.failed == 0, line )

    @staticmethod
    def _evidence( adw_id: str, read: CashyRead, read_file: str ) -> Path:
        """The source document the expenses will point at: the read itself, kept beside the run."""
        folder = DATA_DIR / adw_id
        folder.mkdir( parents=True, exist_ok=True )
        target = folder / f"cashy_read_{ read.last4 or 'unknown' }.json"
        target.write_text( Path( read_file ).read_text())
        return target

    @staticmethod
    def _picture( adw_id: str, read: CashyRead ) -> Path | None:
        """Cashy's picture of the bank right after sign-in, kept beside the run too. Mazda files it in the statement's
        own folder next to the read, under the same name (EG, 2026-12-01). None when Cashy kept no picture."""
        source = Path( read.screenshot ) if read.screenshot else None
        if source is None or not source.is_file() or source.stat().st_size == 0:
            return None
        target = DATA_DIR / adw_id / f"cashy_read_{ read.last4 or 'unknown' }{ source.suffix.lower() or '.jpg' }"
        shutil.copy2( source, target )
        return target

    @staticmethod
    def _finish( run: Run, request: RecentTransactionsRequest, accepted: bool, line: str ) -> int:
        if request.message_out:
            Path( request.message_out ).write_text( line + "\n" )
        return run.finish( accepted=accepted, reason=line )


def build_application() -> IApplication:
    """Wire the concrete adapters into the application. The one spot that may."""
    bootstrap_log: ILifecycleLog = PrintLifecycleLog()
    return RecentTransactionsApplication(
        argument_parser = ArgparseRecentTransactionsParser( __doc__, bootstrap_log ),
        config_loader   = SssfConfigLoader(                bootstrap_log ),
        session_factory = SessionRunFactory(               bootstrap_log ),
        phase_executor  = ManualContextPhaseExecutor(      bootstrap_log ),
        logger          =                                  bootstrap_log, )


if __name__ == "__main__":
    sys.exit( build_application().run( sys.argv[ 1: ]))
