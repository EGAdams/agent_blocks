"""Failure Triage's Bridge half, offline: the gateway's failure feed is a fake, the lesson store is a dict (and,
where lancedb is installed, a real LanceDB table in a tmpdir). No network, no gateway, no token."""
from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ADWS = Path( __file__ ).resolve().parents[ 2 ]
sys.path.insert( 0, str( ADWS ))

from failure_triage.fingerprint import RuleFingerprinter          # noqa: E402
from failure_triage.ledger import JsonClusterLedger               # noqa: E402
from failure_triage.lessons import LessonKeeper, build_lesson     # noqa: E402
from failure_triage.models import Failure, LessonHit, OperationalLesson   # noqa: E402
from failure_triage.owners import JsonOwnerTable                  # noqa: E402
from failure_triage.reconcile import mark_fixed, reconcile        # noqa: E402
from failure_triage.router import PostOfficeRouter, YolandaNotifier, routed_text   # noqa: E402
from failure_triage.sources import FailedMailboxSource, GatewayFailureSource, HttpMonitorFeed   # noqa: E402
from failure_triage.tests.test_triage import NoSecrets, ops, write_failed   # noqa: E402
from failure_triage.triage import TriagePass                      # noqa: E402

NOW    = datetime( 2026, 12, 9, 12, 0, tzinfo=timezone.utc )
T      = int( NOW.timestamp())
FP, OWNERS = RuleFingerprinter(), JsonOwnerTable()
SHAPE  = ( 'the notes agent takes a JSON object whose "notes" key names the operation, e.g. {"notes": "list"} | '
           '{"notes": "read", "id": "<filename>"}; this prompt does not fit: it is not JSON' )
REFUSED = 'refused by the worker: a notes task is JSON, e.g. {"notes": "list"} | {"notes": "read", "id": "<filename>"}'


def contract( n: int, at: int, client: str = "chatgpt-bridge" ) -> dict:
    return { "kind": "prompt_contract", "task_id": None, "client": client, "agent": "notes", "operation": "inspect",
             "workspace": "notes", "machine": "gateway", "worker_id": None, "attempts": 0, "error": SHAPE,
             "problem": SHAPE, "recommended_action": 'Resend it as JSON, e.g. {"notes": "list"}.',
             "created_at": at, "failed_at": at, "in_request": None,
             "notice": { "state": "delivered", "alert_id": f"al_{ n }" }, "later_success": None }


def rejected( n: int, at: int, later: dict | None = None ) -> dict:
    return { "kind": "task_rejected", "task_id": f"t_{ n }", "client": "chatgpt-bridge", "agent": "notes",
             "operation": "inspect", "workspace": "notes", "machine": "SQMC", "worker_id": "w1", "attempts": 1,
             "error": REFUSED, "problem": REFUSED, "recommended_action": "Correct the request and submit again.",
             "created_at": at - 5, "failed_at": at, "in_request": None,
             "notice": { "state": "acknowledged", "alert_id": f"al_t{ n }" }, "later_success": later }


class FakeFeed:
    def __init__( self, pages: list[ dict ]) -> None:
        self.pages, self.asked = pages, []

    def get( self, path: str, query: dict[ str, str ]) -> dict:
        self.asked.append(( path, dict( query )))
        return self.pages.pop( 0 ) if self.pages else { "failures": [], "complete": True }


class DictLessons:
    def __init__( self ) -> None:
        self.rows: dict[ str, OperationalLesson ] = {}
        self.puts = 0

    def get( self, lesson_id: str ) -> OperationalLesson | None:
        return self.rows.get( lesson_id )

    def put( self, lesson: OperationalLesson ) -> None:
        self.rows[ lesson.id ], self.puts = lesson, self.puts + 1

    def search( self, query: str, agent: str = "", limit: int = 5 ) -> list[ LessonHit ]:
        return [ LessonHit( lesson=l, distance=0.0 ) for l in self.rows.values() if not agent or l.agent == agent ][ :limit ]


# -- the gateway source ---------------------------------------------------------------------------------

def test_gateway_records_become_failures_with_the_bridge_ids() -> None:
    feed = FakeFeed([{ "failures": [ contract( 1, T - 60 ), rejected( 2, T - 30 )], "complete": True }])
    found = GatewayFailureSource( feed, since=T - 3600, now=T ).read()
    assert feed.asked == [( "/monitor/failures", { "since": str( T - 3600 ), "limit": "200" })]
    refusal, task = sorted( found, key=lambda f: f.failed_at )
    assert refusal.task_id == "al_1" and refusal.bridge_task_id == "" and refusal.machine == "gateway"
    assert refusal.kind == "prompt_contract" and refusal.source == "gateway" and refusal.sender == "chatgpt-bridge"
    assert task.task_id == task.bridge_task_id == "t_2" and task.task_type == "inspect" and task.notice == "acknowledged"
    assert task.action.startswith( "Correct the request" )


def test_the_window_is_seven_days_and_never_before_install() -> None:
    feed = FakeFeed([])
    GatewayFailureSource( feed, since=0, now=T ).read()
    assert feed.asked[ 0 ][ 1 ][ "since" ] == str( T - 7 * 86400 )


def test_an_incomplete_page_is_followed_and_ids_counted_once() -> None:
    feed = FakeFeed([{ "failures": [ rejected( 1, T - 300 ), contract( 2, T - 200 )], "complete": False },
                     { "failures": [ contract( 2, T - 200 ), rejected( 3, T - 100 )], "complete": True }])
    source = GatewayFailureSource( feed, since=T - 3600, now=T )
    found = source.read()
    assert feed.asked[ 1 ][ 1 ][ "since" ] == str( T - 300 )        # the earlier of the two newest times
    assert sorted( f.task_id for f in found ) == [ "al_2", "t_1", "t_3" ] and source.unreadable == []


def test_a_bad_record_is_reported_and_the_rest_read() -> None:
    bad = rejected( 9, T )
    bad[ "task_id" ], bad[ "notice" ] = None, {}
    source = GatewayFailureSource( FakeFeed([{ "failures": [ bad, rejected( 1, T )], "complete": True }]), 0, T )
    assert [ f.task_id for f in source.read()] == [ "t_1" ] and source.unreadable


def test_a_later_success_marks_the_failure_resolved() -> None:
    record = rejected( 1, T - 600, later={ "task_id": "t_ok", "completed_at": T - 60 })
    ( failure, ) = GatewayFailureSource( FakeFeed([{ "failures": [ record ], "complete": True }]), 0, T ).read()
    assert failure.resolved_task == "t_ok" and failure.resolved_at == datetime.fromtimestamp( T - 60, tz=timezone.utc )


def test_the_http_feed_is_https_only_and_hides_its_token() -> None:
    with pytest.raises( ValueError ):
        HttpMonitorFeed( "http://bridge.example.test/api", "secret-token" )
    feed = HttpMonitorFeed( "https://bridge.example.test/api", "secret-token" )
    assert "secret-token" not in repr( feed )


def test_a_bridge_task_the_post_office_also_saw_is_counted_once( tmp_path: Path ) -> None:
    write_failed( tmp_path / "mailboxes", "notes", REFUSED, 1, NOW - timedelta( minutes=5 ))
    envelope = tmp_path / "mailboxes" / "notes" / "inbox" / "failed" / "1.json"
    import json
    data = json.loads( envelope.read_text())
    data[ "context" ] = { "bridge_task_id": "t_1" }
    envelope.write_text( json.dumps( data ))
    gateway = GatewayFailureSource( FakeFeed([{ "failures": [ rejected( 1, T - 300 )], "complete": True }]), 0, T )
    p = TriagePass([ FailedMailboxSource( tmp_path / "mailboxes" ), gateway ], FP, JsonClusterLedger( tmp_path / "c.json" ),
                   OWNERS, PostOfficeRouter( ops([]), NoSecrets()), YolandaNotifier( ops([]), NoSecrets()),
                   dry_run=True, clock=lambda: NOW )
    assert p.collect() == 1 and p.failures[ 0 ].source == "post-office"


# -- owners and routing ----------------------------------------------------------------------------------

@pytest.mark.parametrize( "error", [ SHAPE, REFUSED, "refused at the gateway: not JSON" ])
def test_a_prompt_shape_failure_goes_back_to_its_sender( error: str ) -> None:
    rule = OWNERS.match( "notes", FP.normalise( error ), "gateway" )
    assert rule.name == "caller: prompt shape" and rule.owner == "sender" and rule.klass == "caller"


def test_an_unknown_bridge_failure_is_a_plan_for_sonnet_not_the_mechanic() -> None:
    rule = OWNERS.match( "bati-desktop", FP.normalise( "chrome exploded in a new way" ), "gateway" )
    assert rule.name == "bridge: unmatched" and rule.owner == "sonnet" and rule.task_type == "plan"
    same = OWNERS.match( "bati-desktop", FP.normalise( "chrome exploded in a new way" ), "post-office" )
    assert same.name == "unmatched"


def test_a_gateway_cluster_routes_with_where_to_look() -> None:
    clusters: dict = {}
    failure = Failure( task_id="t_7", bridge_task_id="t_7", agent="bati-desktop", sender="chatgpt-bridge",
                       task_type="inspect", error="chrome exploded in a new way", failed_at=NOW, source="gateway",
                       kind="task_failed", machine="BATI" )
    reconcile( clusters, [ failure ], FP, OWNERS, NOW )
    ( cluster, ) = clusters.values()
    assert cluster.source == "gateway"
    text = routed_text( cluster, OWNERS.rule( cluster.rule ))
    assert "/monitor/failures" in text and "adw_bridge_worker.py" in text


# -- lessons ----------------------------------------------------------------------------------------------

def gateway_failures( later: dict | None = None ) -> list[ Failure ]:
    feed = FakeFeed([{ "failures": [ contract( 1, T - 900 ), rejected( 2, T - 600, later )], "complete": True }])
    return GatewayFailureSource( feed, 0, T ).read()


def keep( failures: list[ Failure ], store: DictLessons, clusters: dict | None = None, dry: bool = False,
          now: datetime = NOW ) -> tuple[ dict, list[ str ]]:
    clusters = {} if clusters is None else clusters
    reconcile( clusters, failures, FP, OWNERS, now )
    grouped: dict = {}
    for f in failures:
        grouped.setdefault( FP.fingerprint( f.agent, f.error ), []).append( f )
    rules = { cid: OWNERS.rule( c.rule ) for cid, c in clusters.items()}
    return clusters, LessonKeeper( store, NoSecrets()).learn( clusters, grouped, rules, now, dry )


def test_a_malformed_request_is_learned_with_the_shape_to_send() -> None:
    store = DictLessons()
    clusters, written = keep( gateway_failures(), store )
    assert written and all( store.rows[ cid ].state == "open" for cid in written )
    lesson = next( l for l in store.rows.values() if "prompt_contract" in l.kinds )
    assert lesson.agent == "notes" and lesson.machines == [ "gateway" ] and "chatgpt-bridge" in lesson.clients
    assert '{"notes": "list"}' in lesson.lesson and "JSON object" in lesson.root_cause
    assert "al_1" in lesson.task_ids and lesson.corrective_action.startswith( "Resend it as JSON" )


def test_a_quiet_pass_writes_nothing_and_a_dry_run_never_writes() -> None:
    store = DictLessons()
    _, dry = keep( gateway_failures(), store, dry=True )
    assert dry and store.puts == 0
    clusters, _ = keep( gateway_failures(), store )
    puts = store.puts
    _, again = keep( gateway_failures(), store, clusters, now=NOW + timedelta( minutes=15 ))
    assert again == [] and store.puts == puts


def test_a_later_success_verifies_the_lesson() -> None:
    store = DictLessons()
    clusters, _ = keep( gateway_failures(), store )
    _, written = keep( gateway_failures( later={ "task_id": "t_ok", "completed_at": T - 60 }), store, clusters )
    verified = [ store.rows[ cid ] for cid in written ]
    assert verified and verified[ 0 ].state == "verified" and "t_ok" in verified[ 0 ].verified_outcome


def test_a_recorded_fix_corrects_and_survives_the_window() -> None:
    store = DictLessons()
    clusters, _ = keep( gateway_failures(), store )
    cid = next( iter( clusters ))
    mark_fixed( clusters[ cid ], "abc123 notes prompts are JSON in the brief", NOW )
    before = store.rows[ cid ]
    _, written = keep([], store, clusters, now=NOW + timedelta( days=8 ))
    after = store.rows[ cid ]
    assert cid in written and "abc123" in after.corrective_action
    # eight quiet days after the fix close the cluster, and that is the proof
    assert after.state == "verified" and "No recurrence" in after.verified_outcome
    assert after.root_cause == before.root_cause and after.context == before.context   # nothing learned is lost


def test_a_secret_never_reaches_the_store() -> None:
    store = DictLessons()
    failure = Failure( task_id="t_1", bridge_task_id="t_1", agent="cashy-r46", sender="chatgpt-bridge",
                       task_type="inspect", error="login failed for sk-live-abc", failed_at=NOW - timedelta( hours=1 ),
                       source="gateway", kind="task_failed", machine="R46" )
    keep([ failure ], store )
    ( lesson, ) = store.rows.values()
    assert "sk-live" not in lesson.model_dump_json() and lesson.error.startswith( "(withheld" )


def test_a_pass_with_a_broken_store_still_routes_and_reports( tmp_path: Path ) -> None:
    class Broken:
        def learn( self, *a, **k ):
            raise RuntimeError( "lance is down" )
    gateway = GatewayFailureSource( FakeFeed([{ "failures": [ contract( 1, T - 60 )], "complete": True }]), 0, T )
    p = TriagePass([ gateway ], FP, JsonClusterLedger( tmp_path / "c.json" ), OWNERS,
                   PostOfficeRouter( ops([]), NoSecrets()), YolandaNotifier( ops([]), NoSecrets()),
                   dry_run=True, clock=lambda: NOW, lessons=Broken())
    p.collect(); p.reconcile(); p.route(); p.learn(); p.notify()
    report = p.report()
    assert any( "lance is down" in u for u in report.unreadable ) and report.read == 1


def test_build_lesson_for_an_unknown_cause_says_so() -> None:
    clusters: dict = {}
    failure = Failure( task_id="p1", agent="opus", sender="toyota", task_type="build", error="something new",
                       failed_at=NOW )
    reconcile( clusters, [ failure ], FP, OWNERS, NOW )
    ( cluster, ) = clusters.values()
    lesson = build_lesson( cluster, [ failure ], OWNERS.rule( cluster.rule ), None, NOW )
    assert lesson.machines == [ "SQMC post office" ] and lesson.state == "open" and lesson.lesson


# -- the LanceDB store --------------------------------------------------------------------------------------

def test_lancedb_round_trip_and_search( tmp_path: Path ) -> None:
    pytest.importorskip( "lancedb" )
    sys.path.insert( 0, str( ADWS.parent / "lancedb_memory" ))
    from failure_triage.lessons_store import HashingVectoriser, LanceDBLessonStore
    store = LanceDBLessonStore( tmp_path / "lessons", HashingVectoriser())
    clusters, _ = keep( gateway_failures(), store )
    other = Failure( task_id="p1", agent="opus", sender="toyota", task_type="build", error="usage limit reached",
                     failed_at=NOW - timedelta( hours=1 ))
    keep([ other ], store )
    cid = next( c for c in clusters if store.get( c ) and "prompt_contract" in store.get( c ).kinds )
    assert store.get( cid ).agent == "notes" and store.get( "nope" ) is None
    hits = store.search( "notes list prompt not JSON", limit=3 )
    assert hits and hits[ 0 ].lesson.agent == "notes"
    assert all( h.lesson.agent == "opus" for h in store.search( "notes", agent="opus" ))
    assert store.search( "", agent="notes" )[ 0 ].lesson.agent == "notes"
    # a rewrite replaces the row, never adds a second one
    store.put( store.get( cid ).model_copy( update={ "state": "verified" }))
    reopened = LanceDBLessonStore( tmp_path / "lessons", HashingVectoriser())
    assert reopened.get( cid ).state == "verified"
    assert sum( 1 for h in reopened.search( "", limit=20 ) if h.lesson.id == cid ) == 1
