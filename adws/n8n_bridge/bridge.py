"""AdwBridge: the Facade n8n talks to. It starts ADW runs and tells n8n what their phases did.

One correlation id is one run, for good: asking again returns the run already started
(a retried n8n execution adopts it and is told every event again), and the same document
can't be started twice while it is still running. The ADW decides everything; the bridge
only starts it, watches the debugger's phase rows, and forwards them in order.

Nothing polls on a timer for phases: the loop wakes when the kernel reports sssf.db written,
when a run starts or ends, when a refused delivery is due again, or on the heartbeat, which
also rewrites the supervisor's ledger so a silent bridge shows as stale.
"""
from __future__ import annotations

import logging
import threading
import uuid
from pathlib import Path

from .interfaces import (IAdwLauncher, IChangeSignal, IClock, IPhaseReader, IResultReader,
                         IResumeNotifier, IRunLedger, IRunStore)
from .models import AdwSpec, OutboxEvent, PhaseState, RunRecord, StartRequest
from .table import RequestRefused, build_argv, content_sha256

LOG = logging.getLogger( "n8n_bridge" )

MAX_DELIVERY_FAILURES = 65        # 0.5 s doubling to 10 s: about ten minutes of refusals
LEDGER_WINDOW_SECONDS = 86400.0


class RunConflict( RuntimeError ):
    """The same document is already being processed under another correlation id."""

    def __init__( self, running: RunRecord ):
        super().__init__( f"this document is already being processed as { running.correlation_id }" )
        self.running = running


class AdwBridge:

    def __init__( self, table: dict[ str, AdwSpec ], store: IRunStore, launcher: IAdwLauncher,
                  phases: IPhaseReader, results: IResultReader, notifier: IResumeNotifier,
                  signal: IChangeSignal, ledger: IRunLedger, clock: IClock,
                  inbox: Path, runs_root: Path, heartbeat_seconds: float = 15.0 ):
        self._table = table
        self._store = store
        self._launcher = launcher
        self._phases = phases
        self._results = results
        self._notifier = notifier
        self._signal = signal
        self._ledger = ledger
        self._clock = clock
        self._inbox = inbox
        self._runs_root = runs_root
        self._heartbeat = heartbeat_seconds
        self._lock = threading.RLock()
        self._exits: dict[ str, int ] = {}
        self._launched: set[ str ] = set()     # runs this process started; the rest are watched by pid

    # ── what n8n asks ────────────────────────────────────────────────────────

    def start( self, request: StartRequest ) -> tuple[ RunRecord, bool ]:
        """( the run, True if it already existed ). Raises RequestRefused or RunConflict."""
        spec = self._table.get( request.adw )
        if spec is None:
            raise RequestRefused( f"no ADW named { request.adw } in the bridge's table" )
        if request.resume_url and not self._notifier.allowed( request.resume_url ):
            raise RequestRefused( "resume_url is not a waiting webhook on this machine's n8n" )
        with self._lock:
            existing = self._store.get( request.correlation_id )
            if existing is not None:
                return self._again( existing, request ), True
            argv = build_argv( spec, request.params, self._inbox )
            digest = content_sha256( spec, argv )
            running = self._store.active_for_content( spec.name, digest ) if digest else None
            if running is not None:
                raise RunConflict( running )
            now = self._clock.now()
            adw_id = uuid.uuid4().hex[ :8 ]
            record = RunRecord(
                correlation_id=request.correlation_id, parent_correlation_id=request.parent_correlation_id,
                adw=spec.name, adw_id=adw_id, agent=spec.agent, content_sha256=digest,
                run_dir=str( self._runs_root / adw_id ), started_at=now, last_update=now, last_progress_at=now,
                n8n_execution_id=request.n8n_execution_id, n8n_workflow_id=request.n8n_workflow_id,
                resume_url=request.resume_url )
            self._store.put( record )
            try:
                record.pid = self._launcher.launch( spec, record, argv, self._on_exit )
            except OSError as error:
                record.status, record.ended_at = "failed", now
                record.error = f"the ADW could not be started ({ type( error ).__name__ })"
            else:
                self._launched.add( record.correlation_id )
            self._store.put( record )
        LOG.info( "started %s as %s (adw %s)", spec.name, record.correlation_id, record.adw_id )
        self._signal.poke()
        return record, False

    def _again( self, record: RunRecord, request: StartRequest ) -> RunRecord:
        if record.adw != request.adw:
            raise RequestRefused( f"{ request.correlation_id } already names a { record.adw } run" )
        record.attempts += 1
        if request.resume_url and request.resume_url != record.resume_url:
            # A new n8n execution for the same work: tell it everything again, run nothing again.
            record.resume_url = request.resume_url
            record.n8n_execution_id = request.n8n_execution_id or record.n8n_execution_id
            record.delivered, record.delivery_failures, record.next_delivery_at = 0, 0, 0.0
            record.delivery_error = None
        self._store.put( record )
        self._signal.poke()
        return record

    def get( self, correlation_id: str ) -> RunRecord | None:
        return self._store.get( correlation_id )

    def recent( self, limit: int = 50 ) -> list[ RunRecord ]:
        return self._store.recent( self._clock.now() - LEDGER_WINDOW_SECONDS, limit )

    # ── watching ─────────────────────────────────────────────────────────────

    def _on_exit( self, correlation_id: str, code: int ) -> None:
        with self._lock:
            self._exits[ correlation_id ] = code
        self._signal.poke()

    def run_forever( self, stop: threading.Event ) -> None:
        while not stop.is_set():
            try:
                wait = self.tick()
            except Exception:                    # noqa: BLE001 -- one bad pass must not end the watch
                LOG.exception( "bridge pass failed" )
                wait = self._heartbeat
            self._signal.wait( wait )

    def tick( self ) -> float:
        """One pass: refresh running runs, deliver what n8n hasn't heard, rewrite the ledger.
        Returns how long the loop may sleep before something is due."""
        now = self._clock.now()
        for record in self._store.active():
            self._refresh( record.correlation_id, now )
        due = [ self._deliver( record.correlation_id, now ) for record in self.recent( 200 )]
        self._ledger.write( self.recent( 200 ), self._clock.now())
        pending = [ at - now for at in due if at is not None ]
        return max( 0.05, min([ self._heartbeat, *pending ]))

    def _refresh( self, correlation_id: str, now: float ) -> None:
        with self._lock:
            record = self._store.get( correlation_id )
            if record is None or not record.active:
                return
            spec = self._table.get( record.adw )
            code = self._exits.pop( correlation_id, None )
            ended = code is not None or self._vanished( record )
            rows = self._phases.read( record.adw_id )
            merged = _merge( spec.phases if spec else [], rows, ended )
            if [ p.model_dump() for p in merged ] != [ p.model_dump() for p in record.phases ]:
                record.phases, record.last_progress_at = merged, now
            record.last_update = now
            if ended:
                self._finish( record, code, now )
            self._store.put( record )

    def _vanished( self, record: RunRecord ) -> bool:
        """A run this process didn't start (the bridge restarted) is over when its pid is."""
        if record.correlation_id in self._launched:
            return False                      # its reaper will report the exit code
        return record.pid is None or not self._launcher.alive( record.pid, record.adw_id )

    def _finish( self, record: RunRecord, code: int | None, now: float ) -> None:
        self._launched.discard( record.correlation_id )
        summary = self._results.read( Path( record.run_dir ) / "result.json" )
        record.exit_code, record.ended_at, record.summary = code, now, summary
        if summary is not None and summary.accepted and code in ( 0, None ):
            record.status = "succeeded"
        else:
            record.status = "failed"
            if summary is not None:
                record.error = f"ended { summary.outcome } with { summary.problem_count } problem(s); see run { record.adw_id }"
            elif code is not None:
                record.error = f"the ADW exited with code { code } and wrote no result; see run { record.adw_id }"
            else:
                record.error = f"the ADW ended while the bridge was not watching and wrote no result; see run { record.adw_id }"
        LOG.info( "%s ended %s", record.correlation_id, record.status )

    # ── telling n8n ──────────────────────────────────────────────────────────

    def _deliver( self, correlation_id: str, now: float ) -> float | None:
        """Hand n8n the next events in order. Returns when to try again, or None if nothing waits."""
        while True:
            with self._lock:
                record = self._store.get( correlation_id )
                if record is None or not record.resume_url or record.delivery_error:
                    return None
                events = outbox( record, self._table.get( record.adw ))
                if record.delivered >= len( events ):
                    return None
                if now < record.next_delivery_at:
                    return record.next_delivery_at
                url, event = record.resume_url, events[ record.delivered ]
            accepted = self._notifier.deliver( url, event.suffix, event.body )
            with self._lock:
                record = self._store.get( correlation_id )
                if record is None or record.resume_url != url:
                    continue                          # a new execution adopted the run meanwhile
                if accepted:
                    record.delivered += 1
                    record.delivery_failures, record.next_delivery_at = 0, 0.0
                else:
                    record.delivery_failures += 1
                    record.next_delivery_at = now + min( 0.5 * 2 ** ( record.delivery_failures - 1 ), 10.0 )
                    if record.delivery_failures >= MAX_DELIVERY_FAILURES:
                        record.delivery_error = f"n8n did not accept the '{ event.suffix }' event"
                self._store.put( record )
                if not accepted:
                    return None if record.delivery_error else record.next_delivery_at


def _merge( names: list[ str ], rows: list[ PhaseState ], ended: bool ) -> list[ PhaseState ]:
    """The table's phases in order, as recorded; after the run, a phase with no row did not run."""
    by_name = { row.name: row for row in rows }
    merged: list[ PhaseState ] = []
    for index, name in enumerate( names, start=1 ):
        row = by_name.get( name )
        if row is None:
            if ended:
                merged.append( PhaseState( seq=index, name=name, status="not_run" ))
            continue
        if ended and row.status == "running":
            row = row.model_copy( update={ "status": "fail" })      # the process is gone
        merged.append( row )
    merged += [ row for row in rows if row.name not in names ]
    return merged


def outbox( record: RunRecord, spec: AdwSpec | None ) -> list[ OutboxEvent ]:
    """Every event n8n should hear for this run, in order: each settled phase, then the result."""
    events: list[ OutboxEvent ] = []
    states = { p.name: p for p in record.phases }
    for name in ( spec.phases if spec else []):
        state = states.get( name )
        if state is None or state.status == "running":
            break
        events.append( OutboxEvent( suffix=name, body={
            "kind": "phase", "correlation_id": record.correlation_id, "adw_id": record.adw_id,
            "phase": name, "seq": state.seq, "status": state.status,
            "started_at": state.started_at, "ended_at": state.ended_at }))
    if not record.active and len( events ) == len( spec.phases if spec else []):
        summary = record.summary.model_dump( exclude_none=True ) if record.summary else {}
        events.append( OutboxEvent( suffix="result", body={
            "kind": "result", "correlation_id": record.correlation_id,
            "parent_correlation_id": record.parent_correlation_id, "adw_id": record.adw_id,
            "status": record.status, "exit_code": record.exit_code, "error": record.error,
            "accepted": record.status == "succeeded", **{ k: v for k, v in summary.items() if k != "accepted" }}))
    return events
