"""Fakes for the bridge's interfaces: no process, no n8n, no sssf.db."""
from __future__ import annotations

from pathlib import Path

from n8n_bridge.models import PhaseState, RunSummary


class FakeClock:
    def __init__( self, at: float = 1000.0 ):
        self.at = at

    def now( self ) -> float:
        return self.at


class FakeLauncher:
    def __init__( self ):
        self.launches = []
        self.on_exit = None
        self.alive_pids = set()

    def launch( self, spec, record, argv, on_exit ) -> int:
        self.launches.append(( spec.name, record.correlation_id, list( argv )))
        self.on_exit = on_exit
        return 4000 + len( self.launches )

    def alive( self, pid, adw_id ) -> bool:
        return pid in self.alive_pids


class FakePhases:
    def __init__( self ):
        self.rows: dict[ str, list[ PhaseState ]] = {}

    def read( self, adw_id ):
        return list( self.rows.get( adw_id, []))


class FakeResults:
    def __init__( self ):
        self.by_dir: dict[ str, RunSummary ] = {}

    def read( self, path: Path ):
        return self.by_dir.get( str( path.parent ))


class FakeNotifier:
    def __init__( self ):
        self.sent = []
        self.refuse = set()

    def allowed( self, url ) -> bool:
        return url.startswith( "http://127.0.0.1:5678/webhook-waiting/" )

    def deliver( self, url, suffix, body ) -> bool:
        if suffix in self.refuse:
            return False
        self.sent.append(( url, suffix, body ))
        return True


class FakeSignal:
    def __init__( self ):
        self.pokes = 0

    def wait( self, seconds ) -> None:
        return None

    def poke( self ) -> None:
        self.pokes += 1


class FakeLedger:
    def __init__( self ):
        self.writes = []

    def write( self, records, now ) -> None:
        self.writes.append([ r.model_copy() for r in records ])
