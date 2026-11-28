"""A request the Gateway calls running, with nothing running, must be reported as abandoned."""
from supervisor_audit.classify import classify


def view( **over ):
    base = { "request_id": "rq_x", "title": "t", "phase": "running", "client": "oauth: ChatGPT",
             "child_tasks": [ { "task_id": "t_1", "agent": "codex-writer", "state": "succeeded" } ], "deliverables": [] }
    return { **base, **over }


def test_finished_tasks_and_no_follow_up_is_abandoned_not_running():
    found = classify( view())
    assert ( found.actual, found.owner, found.can_close_itself ) == ( "abandoned", "oauth: ChatGPT", False )
    assert "t_1 succeeded and nothing followed" in found.next_action


def test_a_live_task_is_executing():
    found = classify( view( child_tasks = [ { "task_id": "t_2", "agent": "scanner", "state": "running" } ]))
    assert ( found.actual, found.owner ) == ( "executing", "scanner worker" )


def test_a_blocker_names_its_owner():
    found = classify( view( blocked_on = "EG's sign-in", blocked_owner = "EG" ))
    assert ( found.actual, found.owner ) == ( "blocked", "EG" )


def test_status_checks_are_not_work():
    task = { "task_id": "t_3", "agent": "printer", "state": "queued", "status_check": True }
    assert classify( view( child_tasks = [ task ])).actual == "never_started"


def test_handed_over_work_waits_for_a_read():
    deliverable = { "status": "submitted", "why": "todo X was queued; read it once" }
    found = classify( view( deliverables = [ deliverable ]))
    assert found.actual == "awaiting_read" and found.can_close_itself
