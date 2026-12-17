"""Dad's own notes over the Bridge: list and read, as inspect, nothing else and nothing written."""
import json
import sys
from pathlib import Path

from agent_bridge_worker.adapters.dad_notes_process import DadHomeNoteReads
from agent_bridge_worker.cashy_agent import Machine
from agent_bridge_worker.dad_notes_agent import DadNotesAgent
from agent_bridge_worker.deploy_agent import DeployCommandFailed
from agent_bridge_worker.models import ClaimedTask, OutcomeKind
from agent_bridge_worker.policy import ScopedPolicy

MACHINES = Path( __file__ ).resolve().parents[ 1 ] / "machines.json"
DAD      = Machine.load( MACHINES, "dadscomputer" )
SERMON   = { "note_id": "20261130-173744-2938", "title": "Test Sermon", "text": "In the beginning.",
             "updated_at": "2026-11-30T17:37:44", "revision": "a" * 64 }


class Clock:
    def monotonic( self ) -> float:
        return 0.0

    def sleep( self, seconds: float ) -> None:
        pass


class Done:
    def __init__( self, answer: dict ) -> None:
        self.answer = answer

    def poll( self ) -> dict:
        return self.answer

    def stop( self ) -> None:
        pass


class Reads:
    def __init__( self, answer: dict | None = None ) -> None:
        self.asked, self.answer = [], answer

    def start( self, args: dict ) -> Done:
        self.asked.append( args )
        if self.answer is not None:
            return Done( self.answer )
        if args[ "action" ] == "list":
            return Done({ "ok": True, "line": "listed 1 notes", "data": { "notes": [ SERMON ]}, "adw_id": "11112222" })
        return Done({ "ok": True, "line": "notes read", "data": { "note": SERMON }, "adw_id": "33334444" })


def task( prompt: str, operation: str = "inspect", mode: str = "read_only", sender: str = "chatgpt-bridge" ) -> ClaimedTask:
    return ClaimedTask( task_id="t_" + "0" * 24, lease_token="l_" + "0" * 40, lease_expires_at=1, lease_seconds=60,
                        attempt=1, agent="dad-notes", workspace="dad-notes", operation=operation,
                        approval_mode=mode, prompt=prompt, sender=sender )


def run( prompt: str, operation: str = "inspect", reads: Reads | None = None ):
    reads = reads or Reads()
    out = DadNotesAgent( reads, Clock()).run( task( prompt, operation ), Path( "." ), lambda: "continue" )
    return out, reads.asked


def test_dad_notes_is_served_only_by_dads_machine_lane():
    assert DAD.notes_agent == "dad-notes" and DAD.post_office_agents == ( "dad-codex", "dad-email", "cashy-dad", "shiori" )
    assert "dad-notes" in Machine.lane_agents( MACHINES ) and "" not in Machine.lane_agents( MACHINES )
    assert Machine.load( MACHINES, "desktop-shdbati" ).notes_agent == ""


def test_list_succeeds_without_any_file_changing_and_carries_titles_not_text():
    out, asked = run( '{"notes": "list"}' )
    assert out.kind is OutcomeKind.SUCCEEDED and asked == [{ "action": "list" }]
    assert "Test Sermon" in out.body and "20261130-173744-2938" in out.body and "In the beginning" not in out.body
    assert out.details[ "count" ] == 1 and out.details[ "writes" ] is False and out.details[ "adw_id" ] == "11112222"


def test_read_returns_the_one_note_asked_for():
    out, asked = run( '{"notes": "read", "note_id": "20261130-173744-2938"}' )
    assert out.kind is OutcomeKind.SUCCEEDED and asked == [{ "action": "read", "note_id": "20261130-173744-2938" }]
    assert out.summary.startswith( 'read "Test Sermon"' ) and "In the beginning." in out.body
    assert out.details[ "title" ] == "Test Sermon" and out.details[ "revision" ] == "a" * 64


def test_a_failed_read_is_failed_not_success():
    out, _ = run( '{"notes": "read", "note_id": "20261130-173744-2938"}',
                  reads=Reads({ "ok": False, "line": "KeyError: no such note", "adw_id": "55556666" }))
    assert out.kind is OutcomeKind.FAILED and "no such note" in out.summary


def test_writes_other_fields_and_other_operations_are_refused_before_anything_runs():
    for prompt, operation in (( '{"notes": "list"}', "implement" ),
                              ( '{"notes": "save", "title": "x"}', "inspect" ),
                              ( '{"notes": "trash", "note_id": "20261130-173744-2938"}', "inspect" ),
                              ( '{"notes": "read"}', "inspect" ),
                              ( '{"notes": "read", "note_id": "../../etc/passwd"}', "inspect" ),
                              ( '{"notes": "list", "note_id": "20261130-173744-2938"}', "inspect" ),
                              ( '{"notes": "list", "machine": "SQMC"}', "inspect" ),
                              ( '{"notes": "list", "path": "/home"}', "inspect" ),
                              ( '{"action": "list"}', "inspect" ),
                              ( "read me my sermon", "inspect" ), ( "[]", "inspect" )):
        out, asked = run( prompt, operation )
        assert out.kind is OutcomeKind.REFUSED and asked == [], prompt


def test_the_worker_policy_takes_it_as_a_read_only_inspect():
    policy = ScopedPolicy({ "dad-notes": { "inspect": False }}, frozenset(), frozenset({ "read_only", "workspace_write" }))
    assert policy.refusal( task( '{"notes": "list"}' )) is None
    assert policy.refusal( task( '{"notes": "list"}', "implement", "workspace_write" )) is not None


def test_the_process_adapter_sends_arguments_on_stdin_and_reads_the_last_line( tmp_path: Path ):
    adw = tmp_path / "fake_note_adw.py"
    adw.write_text( "import json, sys\nassert sys.argv[1:] == ['--args', '-']\nargs = json.load(sys.stdin)\n"
                    "print('phase log line')\nprint(json.dumps({'ok': True, 'line': 'x', 'data': {'args': args}, 'adw_id': 'abcd0123'}))\n" )
    running = DadHomeNoteReads( adw, tmp_path, python=sys.executable ).start({ "action": "list" })
    import time
    deadline = time.monotonic() + 20
    while ( answer := running.poll()) is None and time.monotonic() < deadline:
        time.sleep( 0.05 )
    assert answer == { "ok": True, "line": "x", "data": { "args": { "action": "list" }}, "adw_id": "abcd0123" }


def test_the_process_adapter_will_not_start_a_write():
    for args in ({ "action": "save" }, { "action": "trash", "note_id": "20261130-173744-2938" },
                 { "action": "list", "text": "x" }):
        try:
            DadHomeNoteReads( Path( "/nonexistent" ), Path( "." )).start( args )
        except DeployCommandFailed:
            continue
        raise AssertionError( args )


def test_the_real_note_request_model_still_accepts_what_this_agent_sends():
    sys.path.insert( 0, str( Path( __file__ ).resolve().parents[ 3 ] / "adws" ))
    from dad_home.note_requests import NoteRequest
    assert NoteRequest.model_validate({ "action": "list" }).action == "list"
    assert NoteRequest.model_validate({ "action": "read", "note_id": "20261130-173744-2938" }).note_id
