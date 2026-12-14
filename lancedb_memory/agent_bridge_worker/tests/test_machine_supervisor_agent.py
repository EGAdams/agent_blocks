"""MachineSupervisorAgent and its uv command adapter, offline. No machine is reached and no todo is given.

    cd lancedb_memory
    .venv/bin/python -m agent_bridge_worker.tests.test_machine_supervisor_agent
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert( 0, str( Path( __file__ ).resolve().parents[ 2 ]))

from agent_bridge_worker.adapters.machine_supervisor_process import UvMachineSupervisorCommands
from agent_bridge_worker.machine_supervisor_agent import MachineSupervisorAgent
from agent_bridge_worker.models import OutcomeKind
from agent_bridge_worker.tests.test_deploy_agent import FakeCommands, run, task
from agent_bridge_worker.tests.test_bridge_worker import TASK_ID
from agent_comms.tests.fakes import FakeClock

MESSAGE = "20261114T120001Z_6eee5cde_from_supervisor-sqmc"


class Commands( FakeCommands ):
    def start( self, operation, flags ):
        return super().start( operation, flags, False )


def ans( ok=True, verified=True, retryable=False, line="3 machines", **data ) -> dict:
    return { "ok": ok, "verified": verified, "retryable": retryable, "line": line, "data": data, "adw_id": "0badc0de" }


def test_reading_a_mailbox_is_inspect_and_becomes_flags():
    c = Commands( ans( line="BATI: 2 new", counts={ "new": 2 }))
    out = run( MachineSupervisorAgent( c, FakeClock()), task({ "supervisor": "mailbox", "machine": "BATI", "box": "new" }, "inspect" ))
    assert out.kind == OutcomeKind.SUCCEEDED and out.details[ "adw_id" ] == "0badc0de" and '"new": 2' in out.body
    op, flags, _ = c.calls[ 0 ]
    assert op == "mailbox" and flags == { "machine": "BATI", "box": "new", "task-id": TASK_ID, "client": "eg-chatgpt" }
    assert run( MachineSupervisorAgent( c, FakeClock()), task({ "supervisor": "read", "machine": "SQMC", "id": MESSAGE },
                                                              "inspect" )).kind == OutcomeKind.SUCCEEDED
    assert c.calls[ 1 ][ 1 ][ "id" ] == MESSAGE


def test_a_todo_is_implement_and_its_text_is_one_value():
    c = Commands( ans( line="todo queued on R46", id=MESSAGE, machine="R46" ))
    text = "Find out why --the scanner; restarted `last night` && say so."
    out = run( MachineSupervisorAgent( c, FakeClock()), task({ "supervisor": "todo", "machine": "R46", "text": text }))
    assert out.kind == OutcomeKind.SUCCEEDED
    op, flags, _ = c.calls[ 0 ]
    assert op == "todo" and flags == { "machine": "R46", "text": text, "task-id": TASK_ID, "client": "eg-chatgpt" }


def test_a_queued_todo_names_the_read_that_proves_it_done():
    # rq_0fc36ccf500810416e5ac792 (2026-11-27) closed as completed when its todo was only queued. The todo's result
    # now says it is not done yet and carries the read the gateway waits for (RequestWatch::handedOver).
    c = Commands( ans( line=f"todo queued for supervisor-sqmc as { MESSAGE }", id=MESSAGE, machine="SQMC", outcome="queued" ))
    out = run( MachineSupervisorAgent( c, FakeClock()), task({ "supervisor": "todo", "machine": "SQMC", "text": "x" }))
    assert out.kind == OutcomeKind.SUCCEEDED and "(queued, not done yet)" in out.summary
    handoff = out.details[ "handoff" ]
    assert handoff[ "prompt" ] == { "supervisor": "read", "machine": "SQMC", "id": MESSAGE }
    assert handoff[ "agent" ] == "machine-supervisor" and handoff[ "operation" ] == "inspect"
    c = Commands( ans( line="todo queued", id="../../etc/passwd" ))     # an id that is not one names no read
    out = run( MachineSupervisorAgent( c, FakeClock()), task({ "supervisor": "todo", "machine": "SQMC", "text": "x" }))
    assert out.kind == OutcomeKind.FAILED and not out.retryable and "handoff" not in out.details


def test_a_blocker_after_the_display_excerpt_reaches_the_gateway():
    report = {"reached": True, "diagnosis": "machine healthy " * 40, "needs": "Release review required"}
    message = {"id": MESSAGE, "task_type": "todo", "result": json.dumps(report)}
    c = Commands(ans(machine="SQMC", box="completed", message=message))
    out = run(MachineSupervisorAgent(c, FakeClock()),
              task({"supervisor": "read", "machine": "SQMC", "id": MESSAGE}, "inspect"))
    assert out.details["handoff_state"]["report"]["needs"] == report["needs"]
    assert "Release review required" not in out.details["handoff_state"]["result"]


def test_a_read_says_which_box_the_message_is_in():
    message = { "id": MESSAGE, "result": "report written", "error": None }
    c = Commands( ans( line=f"{ MESSAGE } is in completed", machine="SQMC", box="completed", message=message ))
    out = run( MachineSupervisorAgent( c, FakeClock()), task({ "supervisor": "read", "machine": "SQMC", "id": MESSAGE }, "inspect" ))
    assert out.details[ "handoff_state" ] == { "id": MESSAGE, "box": "completed", "machine": "SQMC",
                                               "result": "report written", "error": "" }
    c = Commands( ans( ok=False, verified=False, line="supervisor-sqmc holds no message" ))
    out = run( MachineSupervisorAgent( c, FakeClock()), task({ "supervisor": "read", "machine": "SQMC", "id": MESSAGE }, "inspect" ))
    assert out.kind == OutcomeKind.FAILED and "handoff_state" not in out.details


def test_reads_are_inspect_and_a_todo_is_not():
    c = Commands( ans())
    agent = MachineSupervisorAgent( c, FakeClock())
    assert run( agent, task({ "supervisor": "machines" }, "inspect" )).kind == OutcomeKind.SUCCEEDED
    assert run( agent, task({ "supervisor": "todo", "machine": "BATI", "text": "x" }, "inspect" )).kind == OutcomeKind.REFUSED
    assert run( agent, task({ "supervisor": "status", "machine": "BATI" })).kind == OutcomeKind.REFUSED
    assert len( c.calls ) == 1


def test_a_todo_sent_under_the_wrong_key_is_refused_with_the_prompt_that_works():
    # t_376042e69e3ba95cfdb8720a (2026-11-27): the text arrived as "todo", not "text". The refusal was right; it
    # did not say what to send instead, so nothing could correct it without a person reading the source.
    c = Commands( ans())
    out = run( MachineSupervisorAgent( c, FakeClock()),
               task({ "supervisor": "todo", "machine": "SQMC", "todo": "enroll Dad's computer" }, "implement" ))
    assert out.kind == OutcomeKind.REFUSED and c.calls == []
    assert "todo does not take: todo; it takes machine, text" in out.summary
    assert '{"supervisor": "todo", "machine": "SQMC", "text": "<what to do>"}' in out.summary
    status = run( MachineSupervisorAgent( c, FakeClock()), task({ "supervisor": "status", "box": "new" }, "inspect" ))
    assert "it takes machine, profile, e.g." in status.summary and c.calls == []


def test_bad_values_never_reach_the_adw():
    c = Commands( ans())
    agent = MachineSupervisorAgent( c, FakeClock())
    for bad, op in (({ "supervisor": "mailbox", "machine": "../etc" }, "inspect" ),
                    ({ "supervisor": "mailbox", "machine": "--json-out=/x" }, "inspect" ),
                    ({ "supervisor": "mailbox", "machine": "BATI", "box": "../../home" }, "inspect" ),
                    ({ "supervisor": "read", "machine": "BATI", "id": "../../.ssh/id_ed25519" }, "inspect" ),
                    ({ "supervisor": "read", "machine": "BATI" }, "inspect" ),
                    ({ "supervisor": "status" }, "inspect" ),
                    ({ "supervisor": "status", "machine": "BATI", "path": "/etc" }, "inspect" ),
                    ({ "supervisor": "machines", "text": "x" }, "inspect" ),
                    ({ "supervisor": "todo", "machine": "BATI" }, "implement" ),
                    ({ "supervisor": "todo", "machine": "BATI", "text": "   " }, "implement" ),
                    ({ "supervisor": "todo", "machine": "BATI", "text": "x" * 4001 }, "implement" ),
                    ({ "supervisor": "todo", "machine": "BATI", "text": "x", "box": "new" }, "implement" ),
                    ({ "supervisor": "todo", "text": "x" }, "implement" ),
                    ({ "supervisor": "restart", "machine": "BATI" }, "implement" ),
                    ( "not json", "inspect" )):
        assert run( agent, task( bad, op )).kind == OutcomeKind.REFUSED, bad
    assert c.calls == []


def test_a_machine_that_is_off_is_failed_with_its_line():
    c = Commands( ans( ok=False, verified=False, retryable=True, line="R46 did not answer; it may be switched off" ))
    out = run( MachineSupervisorAgent( c, FakeClock()), task({ "supervisor": "status", "machine": "R46" }, "inspect" ))
    assert out.kind == OutcomeKind.FAILED and out.retryable and "switched off" in out.summary


def test_an_unreachable_mailbox_is_retryable_and_a_missing_message_is_not():
    """2026-12-10 repair, defects B and C: the ADW's state and retryable reach the gateway unchanged."""
    gone = { "ok": False, "verified": False, "retryable": True, "state": "unreachable", "adw_id": "0badc0de",
             "line": "BATI did not answer", "data": { "machine": "BATI", "state": "unreachable" }}
    out = run( MachineSupervisorAgent( Commands( gone ), FakeClock()),
               task({ "supervisor": "read", "machine": "BATI", "id": MESSAGE }, "inspect" ))
    assert out.kind == OutcomeKind.FAILED and out.retryable and out.details[ "state" ] == "unreachable"
    missing = { "ok": False, "verified": False, "retryable": False, "state": "not_found", "adw_id": "0badc0de",
                "line": f"no message { MESSAGE } on BATI", "data": { "machine": "BATI", "state": "not_found" }}
    out = run( MachineSupervisorAgent( Commands( missing ), FakeClock()),
               task({ "supervisor": "read", "machine": "BATI", "id": MESSAGE }, "inspect" ))
    assert out.kind == OutcomeKind.FAILED and not out.retryable and out.details[ "state" ] == "not_found"


def test_a_todo_being_handed_over_ignores_cancel_but_a_read_stops():
    c = Commands( ans( id=MESSAGE, machine="BATI" ), ticks=2 )
    out = run( MachineSupervisorAgent( c, FakeClock()), task({ "supervisor": "todo", "machine": "BATI", "text": "x" }),
               [ "continue", "cancel", "cancel" ])
    assert out.kind == OutcomeKind.SUCCEEDED and not c.last.stopped
    c = Commands( ans(), ticks=2 )
    out = run( MachineSupervisorAgent( c, FakeClock()), task({ "supervisor": "status", "machine": "SQMC" }, "inspect" ),
               [ "continue", "cancel" ])
    assert out.kind == OutcomeKind.CANCELLED and c.last.stopped


def test_argv_picks_the_adw_and_is_flag_equals_value():
    commands = UvMachineSupervisorCommands( Path( "/uv" ), Path( "/box.py" ), Path( "/todo.py" ), Path( "/" ))
    assert commands.argv( "mailbox", { "machine": "BATI", "box": "new" }, "/r" ) == [
        "/uv", "run", "--quiet", "/box.py", "mailbox", "--box=new", "--machine=BATI", "--json-out=/r" ]
    assert commands.argv( "todo", { "machine": "R46", "text": "--work now" }, "/r" ) == [
        "/uv", "run", "--quiet", "/todo.py", "--machine=R46", "--text=--work now", "--json-out=/r" ]


def test_profiles_select_the_enrolled_account_and_keep_the_concrete_mailbox():
    for name, machine, provider in (("eg", "SQMC", "claude"), ("mom", "R46", "claude"), ("dad", "DAD", "codex")):
        commands = Commands(ans(id=MESSAGE, machine=machine))
        result = run(MachineSupervisorAgent(commands, FakeClock()),
                     task({"supervisor": "todo", "profile": name, "text": "Read-only diagnostic"}))
        assert result.kind == OutcomeKind.SUCCEEDED
        assert commands.calls[0][1]["machine"] == machine
        assert "profile" not in commands.calls[0][1]
        assert result.details["profile"] == name
        assert result.details["configured_provider"] == provider
        assert result.details["handoff"]["prompt"]["machine"] == machine


def test_bad_or_ambiguous_profiles_never_launch_a_supervisor():
    for extra in ({"profile": "unknown"}, {"profile": False}, {"profile": "mom", "machine": "SQMC"},
                  {"profile": "mom", "acceptance_check": "worker"}):
        commands = Commands(ans())
        result = run(MachineSupervisorAgent(commands, FakeClock()),
                     task({"supervisor": "todo", "text": "Read-only diagnostic", **extra}))
        assert result.kind == OutcomeKind.REFUSED
        assert commands.calls == []


def test_a_profile_rejects_an_acknowledgement_from_a_different_machine():
    commands = Commands(ans(id=MESSAGE, machine="SQMC"))
    result = run(MachineSupervisorAgent(commands, FakeClock()),
                 task({"supervisor": "todo", "profile": "mom", "text": "Read-only diagnostic"}))
    assert result.kind == OutcomeKind.FAILED and not result.retryable
    assert "handoff" not in result.details


def test_reading_status_by_profile_keeps_the_read_only_operation():
    commands = Commands(ans(machine="R46"))
    result = run(MachineSupervisorAgent(commands, FakeClock()),
                 task({"supervisor": "status", "profile": "mom"}, "inspect"))
    assert result.kind == OutcomeKind.SUCCEEDED
    assert commands.calls[0][0:2] == ("status", {"machine": "R46", "task-id": TASK_ID, "client": "eg-chatgpt"})


if __name__ == "__main__":
    for name, fn in list( globals().items()):
        if name.startswith( "test_" ):
            fn()
            print( "ok  ", name )
    print( "all passed" )
