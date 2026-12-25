"""The bridge's promises, offline: one run per correlation id, one run per document at a time,
events in order and never lost, and nothing about the money in what n8n or the supervisor see."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from n8n_bridge.bridge import AdwBridge, RunConflict, outbox
from n8n_bridge.ledger import JsonRunLedger, ledger_row
from n8n_bridge.models import PhaseState, RunRecord, RunSummary, StartRequest
from n8n_bridge.notifier import N8nResumeNotifier
from n8n_bridge.result_summary import ResultFileSummary
from n8n_bridge.run_store import SqliteRunStore
from n8n_bridge.table import RequestRefused, build_argv, load_table

from .fakes import (FakeClock, FakeLauncher, FakeLedger, FakeNotifier, FakePhases, FakeResults,
                    FakeSignal)

RESUME = "http://127.0.0.1:5678/webhook-waiting/77"
PHASES = [ "normalize", "classify", "extract", "resolve", "judge", "validate",
           "commit", "project", "verify", "publish" ]


class Rig:
    def __init__( self, tmp: Path ):
        self.inbox = tmp / "inbox"
        self.inbox.mkdir()
        self.scan = self.inbox / "scan.pdf"
        self.scan.write_bytes( b"%PDF-1.4 one document" )
        self.clock, self.launcher, self.phases = FakeClock(), FakeLauncher(), FakePhases()
        self.results, self.notifier, self.signal, self.ledger = FakeResults(), FakeNotifier(), FakeSignal(), FakeLedger()
        self.store = SqliteRunStore( tmp / "state" / "runs.sqlite3" )
        self.bridge = AdwBridge( load_table(), self.store, self.launcher, self.phases, self.results,
                                 self.notifier, self.signal, self.ledger, self.clock,
                                 self.inbox, tmp / "runs", heartbeat_seconds=15 )

    def request( self, cid: str = "c-1", resume: str | None = RESUME, **params ) -> StartRequest:
        return StartRequest( adw="finance_intake", correlation_id=cid, resume_url=resume,
                             params={ "scan": "scan.pdf", **params })

    def settle( self, adw_id: str, names: list[ str ], status: str = "success" ) -> None:
        self.phases.rows[ adw_id ] = [ PhaseState( seq=i, name=n, status=status, started_at="t", ended_at="t" )
                                       for i, n in enumerate( names, start=1 )]


@pytest.fixture
def rig( tmp_path: Path ) -> Rig:
    return Rig( tmp_path )


# ── the table: n8n gives values, never flags or paths outside the inbox ─────

def test_the_table_turns_values_into_the_adws_own_flags( rig ):
    spec = load_table()[ "finance_intake" ]
    argv = build_argv( spec, { "scan": "scan.pdf", "org_id": 3, "doc_kind": "statement" }, rig.inbox )
    assert argv == [ "--scan", str( rig.scan.resolve()), "--source", "n8n Inbox",
                     "--doc-kind", "statement", "--org-id", "3" ]


@pytest.mark.parametrize( "params, words", [
    ({ "scan": "scan.pdf", "extra": "x" }, "unknown parameter" ),
    ({ "scan": "../outside.pdf" }, "not in the n8n inbox" ),
    ({ "scan": "/etc/passwd" }, "not in the n8n inbox" ),
    ({ "scan": "missing.pdf" }, "not in the n8n inbox" ),
    ({ "scan": "scan.pdf", "org_id": 7 }, "must be one of" ),
    ({ "scan": "scan.pdf", "org_id": "3; rm" }, "whole number" ),
    ({ "scan": "scan.pdf", "source": "--config=/tmp/x" }, "plain text" ),
    ({ "scan": "scan.pdf", "doc_kind": "anything" }, "must be one of" ),
    ({}, "scan is required" ),
])
def test_anything_else_is_refused_before_a_process_starts( rig, params, words ):
    ( rig.inbox.parent / "outside.pdf" ).write_bytes( b"x" )
    with pytest.raises( RequestRefused, match=words ):
        build_argv( load_table()[ "finance_intake" ], params, rig.inbox )


def test_a_resume_url_off_this_machines_n8n_is_refused():
    notifier = N8nResumeNotifier( "http://127.0.0.1:5678" )
    assert notifier.allowed( RESUME )
    assert not notifier.allowed( "http://evil.example/webhook-waiting/77" )
    assert not notifier.allowed( "http://127.0.0.1:5678/rest/workflows" )
    assert not notifier.allowed( "http://127.0.0.1:9999/webhook-waiting/77" )


# ── run once ────────────────────────────────────────────────────────────────

def test_a_repeated_correlation_id_returns_the_run_and_starts_nothing( rig ):
    first, again = rig.bridge.start( rig.request())
    second, duplicate = rig.bridge.start( rig.request())
    assert ( again, duplicate ) == ( False, True )
    assert second.adw_id == first.adw_id and second.attempts == 2
    assert len( rig.launcher.launches ) == 1


def test_the_same_document_cannot_run_twice_at_once( rig ):
    rig.bridge.start( rig.request( "c-1" ))
    with pytest.raises( RunConflict ) as conflict:
        rig.bridge.start( rig.request( "c-2" ))
    assert conflict.value.running.correlation_id == "c-1"
    assert len( rig.launcher.launches ) == 1


def test_a_correlation_id_cannot_be_reused_for_another_adw( rig ):
    rig.bridge.start( rig.request())
    table = load_table()
    rig.bridge._table = { **table, "other": table[ "finance_intake" ].model_copy( update={ "name": "other" })}
    with pytest.raises( RequestRefused, match="already names" ):
        rig.bridge.start( StartRequest( adw="other", correlation_id="c-1", params={ "scan": "scan.pdf" }))


def test_a_retried_n8n_execution_hears_everything_again_and_nothing_reruns( rig ):
    record, _ = rig.bridge.start( rig.request())
    rig.settle( record.adw_id, PHASES[ :2 ])
    rig.bridge.tick()
    assert [ s for _, s, _ in rig.notifier.sent ] == [ "normalize", "classify" ]
    retry = "http://127.0.0.1:5678/webhook-waiting/78"
    rig.bridge.start( rig.request( resume=retry ))
    rig.bridge.tick()
    assert [( u[ -2: ], s ) for u, s, _ in rig.notifier.sent[ 2: ]] == [( "78", "normalize" ), ( "78", "classify" )]
    assert len( rig.launcher.launches ) == 1


# ── watching and telling n8n ────────────────────────────────────────────────

def test_phases_reach_n8n_in_order_then_the_result( rig ):
    record, _ = rig.bridge.start( rig.request())
    rig.settle( record.adw_id, PHASES[ :3 ])
    rig.phases.rows[ record.adw_id ].append( PhaseState( seq=4, name="resolve", status="running" ))
    rig.bridge.tick()
    assert [ s for _, s, _ in rig.notifier.sent ] == PHASES[ :3 ]
    assert rig.store.get( "c-1" ).current_phase() == "resolve"
    rig.settle( record.adw_id, PHASES )
    rig.results.by_dir[ record.run_dir ] = RunSummary( accepted=True, outcome="not_financial", doc_kind="other" )
    rig.launcher.on_exit( "c-1", 0 )
    rig.bridge.tick()
    assert [ s for _, s, _ in rig.notifier.sent ] == [ *PHASES, "result" ]
    result = rig.notifier.sent[ -1 ][ 2 ]
    assert result[ "accepted" ] and result[ "outcome" ] == "not_financial" and result[ "status" ] == "succeeded"
    assert rig.store.get( "c-1" ).status == "succeeded"


def test_a_refused_event_is_retried_later_and_nothing_after_it_jumps_ahead( rig ):
    record, _ = rig.bridge.start( rig.request())
    rig.settle( record.adw_id, PHASES[ :3 ])
    rig.notifier.refuse = { "classify" }
    wait = rig.bridge.tick()
    assert [ s for _, s, _ in rig.notifier.sent ] == [ "normalize" ]
    assert 0 < wait <= 0.5
    rig.notifier.refuse = set()
    rig.clock.at += 1
    rig.bridge.tick()
    assert [ s for _, s, _ in rig.notifier.sent ] == PHASES[ :3 ]


def test_n8n_that_never_listens_becomes_a_visible_failure( rig ):
    record, _ = rig.bridge.start( rig.request())
    rig.settle( record.adw_id, PHASES[ :1 ])
    rig.notifier.refuse = { "normalize" }
    for _ in range( 70 ):
        rig.clock.at += 11
        rig.bridge.tick()
    stuck = rig.store.get( "c-1" )
    assert stuck.delivery_error == "n8n did not accept the 'normalize' event"
    assert ledger_row( stuck )[ "error" ] == stuck.delivery_error


def test_an_adw_that_dies_without_a_result_fails_and_its_unrun_phases_say_so( rig ):
    record, _ = rig.bridge.start( rig.request())
    rig.settle( record.adw_id, PHASES[ :2 ])
    rig.phases.rows[ record.adw_id ].append( PhaseState( seq=3, name="extract", status="running" ))
    rig.launcher.on_exit( "c-1", 1 )
    rig.bridge.tick()
    done = rig.store.get( "c-1" )
    assert done.status == "failed" and "exited with code 1" in done.error
    assert [ p.status for p in done.phases ] == [ "success", "success", "fail", *[ "not_run" ] * 7 ]
    assert rig.notifier.sent[ -1 ][ 1 ] == "result" and not rig.notifier.sent[ -1 ][ 2 ][ "accepted" ]


def test_a_halted_run_is_a_failure_even_with_exit_code_zero( rig ):
    record, _ = rig.bridge.start( rig.request())
    rig.settle( record.adw_id, PHASES )
    rig.results.by_dir[ record.run_dir ] = RunSummary( accepted=False, outcome="halted", problem_count=1 )
    rig.launcher.on_exit( "c-1", 0 )
    rig.bridge.tick()
    assert rig.store.get( "c-1" ).status == "failed"


def test_after_a_restart_a_run_whose_process_is_gone_is_closed_from_its_result( rig, tmp_path ):
    record, _ = rig.bridge.start( rig.request())
    rig.settle( record.adw_id, PHASES )
    rig.results.by_dir[ record.run_dir ] = RunSummary( accepted=True, outcome="stored", stored_count=1 )
    restarted = AdwBridge( load_table(), rig.store, rig.launcher, rig.phases, rig.results, rig.notifier,
                           rig.signal, rig.ledger, rig.clock, rig.inbox, tmp_path / "runs" )
    restarted.tick()                                  # pid 4001 is not alive
    assert rig.store.get( "c-1" ).status == "succeeded"


def test_a_live_process_survives_a_bridge_restart( rig, tmp_path ):
    record, _ = rig.bridge.start( rig.request())
    rig.launcher.alive_pids.add( record.pid )
    restarted = AdwBridge( load_table(), rig.store, rig.launcher, rig.phases, rig.results, rig.notifier,
                           rig.signal, rig.ledger, rig.clock, rig.inbox, tmp_path / "runs" )
    restarted.tick()
    assert rig.store.get( "c-1" ).active


# ── what the supervisor and n8n see ─────────────────────────────────────────

def test_the_ledger_carries_ids_and_counts_never_the_money( rig, tmp_path ):
    record, _ = rig.bridge.start( rig.request())
    run_dir = Path( record.run_dir )
    run_dir.mkdir( parents=True )
    ( run_dir / "result.json" ).write_text( json.dumps({
        "outcome": "stored", "doc_kind": "receipt", "merchant": "SECRET SHOP", "amount": "123.45",
        "expense_ids": [ 9001 ], "problems": [ "amount 123.45 looked odd" ], "judgment_calls": 2 }))
    summary = ResultFileSummary().read( run_dir / "result.json" )
    assert summary.stored_count == 1 and summary.problem_count == 1 and summary.accepted
    record.summary, record.status = summary, "succeeded"
    row = ledger_row( record )
    text = json.dumps( row ) + json.dumps([ e.body for e in outbox( record.model_copy( update={
        "phases": [ PhaseState( seq=i, name=n, status="success" ) for i, n in enumerate( PHASES, 1 )]}),
        load_table()[ "finance_intake" ])])
    assert "SECRET" not in text and "123.45" not in text and "9001" not in text
    assert row[ "status" ] == "succeeded" and row[ "agent" ] == "mazda" and row[ "id" ] == "n8n-adw:c-1"


def test_the_ledger_file_is_a_list_the_supervisor_can_read( rig, tmp_path ):
    rig.bridge.start( rig.request())
    path = tmp_path / "ledger" / "runs_ledger.json"
    JsonRunLedger( path ).write( rig.bridge.recent(), rig.clock.now())
    rows = json.loads( path.read_text())
    assert [ r[ "status" ] for r in rows ] == [ "running" ]
    assert isinstance( rows[ 0 ][ "attempts" ], int ) and isinstance( rows[ 0 ][ "last_update" ], float )


# ── the prompt writer: a multi-line block in, one prompt out ────────────────

def test_a_block_param_keeps_its_lines_and_cannot_be_taken_for_a_flag( tmp_path ):
    spec = load_table()[ "omaps_prompt" ]
    argv = build_argv( spec, { "text": "- first\nsecond", "mode": "IMPLEMENT" }, tmp_path )
    assert argv == [ "--text=- first\nsecond", "--mode", "IMPLEMENT" ]


@pytest.mark.parametrize( "params", [
    { "text": "x" * 20001 }, { "text": "bad\x00byte" }, { "text": "" }, { "text": "ok", "mode": "BOTH" },
    { "text": "ok", "flag": "--x" }])
def test_a_bad_block_is_refused_before_a_process_starts( params, tmp_path ):
    with pytest.raises( RequestRefused ):
        build_argv( load_table()[ "omaps_prompt" ], params, tmp_path )


def test_the_prompt_reaches_n8n_but_never_the_ledger( tmp_path ):
    path = tmp_path / "result.json"
    path.write_text( json.dumps({ "outcome": "drafted", "mode": "DESIGN ONLY", "task_name": "Add a thing",
                                  "drafted_prompt": "# On-Machine Agent Task: SECRET PLAN", "open_questions": [ "which repo?" ]}))
    summary = ResultFileSummary().read( path )
    assert summary.accepted and summary.drafted_prompt.startswith( "# On-Machine" ) and summary.open_questions == [ "which repo?" ]
    assert summary.model_dump( exclude_none=True )[ "drafted_prompt" ]          # the result event body n8n receives
    record = RunRecord( correlation_id="c", adw="omaps_prompt", adw_id="a", agent="omaps_writer", content_sha256="",
                        run_dir=str( tmp_path ), started_at=0.0, last_update=0.0, last_progress_at=0.0,
                        status="succeeded", summary=summary )
    row_text = json.dumps( ledger_row( record ))
    assert "SECRET" not in row_text and "which repo" not in row_text and "Add a thing" not in row_text
