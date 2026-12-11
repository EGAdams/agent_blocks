"""The bridge's only composition root: the one place concrete classes and paths are named."""
from __future__ import annotations

import logging
import os
import time
from pathlib import Path

from pydantic import BaseModel

from .bridge import AdwBridge
from .change_signal import KernelFileSignal, PokeSignal
from .launcher import SubprocessAdwLauncher
from .ledger import JsonRunLedger
from .notifier import N8nResumeNotifier
from .result_summary import ResultFileSummary
from .run_store import SqliteRunStore
from .sssf_phases import SssfPhaseReader
from .table import load_table

ADWS = Path( __file__ ).resolve().parent.parent
HOME = Path.home()


class BridgeSettings( BaseModel ):
    host:              str = "127.0.0.1"
    port:              int = 5683
    n8n_base:          str = "http://127.0.0.1:5678"
    inbox:             Path = ADWS / "adw_data" / "n8n_bridge" / "inbox"
    state_dir:         Path = HOME / ".local" / "share" / "adw_n8n_bridge"
    sssf_db:           Path = ADWS / "adw_data" / "sssf.db"
    dashboard_root:    Path = HOME / "letta-code" / "dashboard"
    heartbeat_seconds: float = 15.0

    @classmethod
    def from_environment( cls ) -> "BridgeSettings":
        names = { "host": "ADW_N8N_BRIDGE_HOST", "port": "ADW_N8N_BRIDGE_PORT", "n8n_base": "ADW_N8N_BASE",
                  "inbox": "ADW_N8N_BRIDGE_INBOX", "state_dir": "ADW_N8N_BRIDGE_STATE",
                  "sssf_db": "ADW_N8N_BRIDGE_SSSF_DB", "dashboard_root": "ADW_N8N_BRIDGE_DASHBOARD" }
        return cls( **{ field: os.environ[ name ] for field, name in names.items() if os.environ.get( name )})


class SystemClock:
    """Implements IClock."""

    def now( self ) -> float:
        return time.time()


def _signal( settings: BridgeSettings ):
    """The kernel's word that sssf.db changed, through the dashboard's own watcher; pokes alone if it can't watch."""
    try:
        signal = KernelFileSignal([ settings.sssf_db.with_name( "sssf.db-wal" ), settings.sssf_db ],
                                  settings.dashboard_root )
    except ( ImportError, OSError ) as error:
        logging.getLogger( "n8n_bridge" ).warning(
            "no kernel watch on sssf.db (%s); phases move on exits and the heartbeat only", error )
        return PokeSignal()
    logging.getLogger( "n8n_bridge" ).info( "watching sssf.db by kernel notification" )
    return signal


def build_bridge( settings: BridgeSettings ) -> AdwBridge:
    settings.inbox.mkdir( parents=True, exist_ok=True, mode=0o700 )
    settings.state_dir.mkdir( parents=True, exist_ok=True, mode=0o700 )
    return AdwBridge(
        table=load_table(), store=SqliteRunStore( settings.state_dir / "runs.sqlite3" ),
        launcher=SubprocessAdwLauncher(), phases=SssfPhaseReader( settings.sssf_db ),
        results=ResultFileSummary(), notifier=N8nResumeNotifier( settings.n8n_base ),
        signal=_signal( settings ), ledger=JsonRunLedger( settings.state_dir / "runs_ledger.json" ),
        clock=SystemClock(), inbox=settings.inbox, runs_root=settings.state_dir / "runs",
        heartbeat_seconds=settings.heartbeat_seconds )
