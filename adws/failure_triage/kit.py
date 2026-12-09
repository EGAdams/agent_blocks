"""The only module that names Failure Triage's concretes."""
from __future__ import annotations

import os
import sys
from pathlib import Path

ADWS      = Path( __file__ ).resolve().parents[ 1 ]
WORKSPACE = ADWS.parent
LANCEDB   = WORKSPACE / "lancedb_memory"
if str( LANCEDB ) not in sys.path:
    sys.path.insert( 0, str( LANCEDB ))

from .corrections import CaseHistoryCorrections   # noqa: E402
from .fingerprint import RuleFingerprinter          # noqa: E402
from .ledger import JsonClusterLedger               # noqa: E402
from .owners import JsonOwnerTable                  # noqa: E402
from .router import PostOfficeRouter, YolandaNotifier, default_ops   # noqa: E402
from .lessons import LessonKeeper                   # noqa: E402
from .sources import FailedMailboxSource, GatewayFailureSource, HttpMonitorFeed   # noqa: E402
from .status import TriageDesk                      # noqa: E402
from .triage import TriagePass                      # noqa: E402

DATA = Path( os.getenv( "FAILURE_TRIAGE_DATA" ) or ADWS / "adw_data" / "failure_triage" )
GATEWAY_URL   = os.getenv( "FAILURE_TRIAGE_GATEWAY_URL" ) or "https://bridge.americansjewelry.com/api/agent-bridge/v1"
MONITOR_TOKEN = Path( os.getenv( "FAILURE_TRIAGE_MONITOR_TOKEN" ) or Path.home() / ".config" / "agent_bridge" / "monitor_token" )


def post_office_root() -> Path:
    return Path( os.getenv( "AGENT_POST_OFFICE_ROOT" ) or ADWS / "adw_data" / "post_office" )


def _secrets():
    from agent_bridge_worker.redaction import SecretScanner
    return SecretScanner([])


def lessons_dir( data: Path | None = None ) -> Path:
    return Path( os.getenv( "FAILURE_LESSONS_DB" ) or ( data or DATA ) / "lessons" )


def build_lesson_store( data: Path | None = None ):
    """The shared lesson store. Imports lancedb, so only callers that run with it (the pass and the lessons ADW) ask."""
    from .lessons_store import HashingVectoriser, LanceDBLessonStore
    return LanceDBLessonStore( lessons_dir( data ), HashingVectoriser())


def gateway_source( data: Path, dry_run: bool ) -> GatewayFailureSource | None:
    """The Bridge's failures, read with SQMC's monitor token. Off (None) where there is no token. The first pass
    writes the install time to `gateway_since`; nothing older is read, so a week of history is never routed or
    mailed. A dry run never writes it."""
    if not MONITOR_TOKEN.is_file():
        return None
    import time
    mark, now = data / "gateway_since", time.time()
    try:
        since = int( mark.read_text().strip())
    except ( OSError, ValueError ):
        since = int( now )
        if not dry_run:
            mark.parent.mkdir( parents=True, exist_ok=True )
            mark.write_text( f"{ since }\n" )
    feed = HttpMonitorFeed( GATEWAY_URL, MONITOR_TOKEN.read_text( encoding="utf-8" ).strip())
    return GatewayFailureSource( feed, since, now )


def build_pass( dry_run: bool = False, quiet_days: float = 3, repeat_at: int = 2, data: Path | None = None,
                lessons: bool = True ) -> TriagePass:
    root, data = post_office_root(), data or DATA
    secrets = _secrets()
    sources = [ FailedMailboxSource( root / "mailboxes" )]
    bridge = gateway_source( data, dry_run )
    if bridge is not None:
        sources.append( bridge )
    keeper, off = None, ""
    if lessons:
        try:
            keeper = LessonKeeper( build_lesson_store( data ), secrets )
        except ( ImportError, OSError, ValueError ) as exc:   # the ledger, routes and mail never wait on the lessons
            off = f"lessons: { type( exc ).__name__ }: { str( exc )[ :200 ]}"
    triage = TriagePass( sources=sources, fingerprinter=RuleFingerprinter(), lessons=keeper,
                         ledger=JsonClusterLedger( data / "clusters.json" ), owners=JsonOwnerTable(),
                         router=PostOfficeRouter( default_ops, secrets ), notifier=YolandaNotifier( default_ops, secrets ),
                         quiet_days=quiet_days, repeat_at=repeat_at, dry_run=dry_run )
    if off:
        triage.result.unreadable.append( off )
    return triage


def build_desk( data: Path | None = None ) -> TriageDesk:
    return TriageDesk( JsonClusterLedger(( data or DATA ) / "clusters.json" ),
                       CaseHistoryCorrections( post_office_root() / "mechanic_cases.jsonl" ))
