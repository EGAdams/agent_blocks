"""The dashboard's one colour per supervisor (Phase 5 of the 2026-12-10 reliability repair).

green: healthy; yellow: working, waiting or recovering; yellow_blink: waiting on another agent;
red: a failure or a blocker a person must look at. The worst colour wins, and every reason is kept.
"""
from datetime import timedelta

from machine_supervisor.adapters.watchdog import FileWatchdogState
from machine_supervisor.health import BLINK, GREEN, RED, YELLOW, colour
from machine_supervisor.models import WatchdogFinding, WatchdogState
from machine_supervisor.operations.mailbox import Mailboxes

from .fakes import FakeClock, FakeLock, FakeProbe, Stores, catalog


def test_every_check_passing_is_green():
    assert colour({"failing": [], "outbox": 0}) == {"colour": GREEN, "reasons": ["every check passing"]}


def test_an_always_on_machine_that_does_not_answer_is_red_and_a_switched_off_one_is_yellow():
    assert colour({"state": "unreachable"}, always_on=True)["colour"] == RED
    assert colour({"state": "unreachable"}, always_on=False)["colour"] == YELLOW


def test_a_failing_check_she_is_on_is_yellow_but_one_she_gave_up_on_is_red():
    assert colour({"failing": ["wsl-interop"]})["colour"] == YELLOW
    said = colour({"failing": ["wsl-interop"], "left_alone": {"wsl-interop": {}}})
    assert said["colour"] == RED and "needs a person" in said["reasons"][0]


def test_a_handoff_waiting_on_another_supervisor_blinks():
    assert colour({"outbox": 2})["colour"] == BLINK


def test_watchdog_findings_colour_by_what_it_could_do():
    def of(state):
        return colour({"watchdog": {"findings": [{"target": "unit:x", "state": state, "detail": "d"}]}})["colour"]
    assert of("healthy") == GREEN
    assert of("recovered") == YELLOW and of("recovering") == YELLOW
    assert of("failed") == RED and of("left_alone") == RED


def test_the_worst_colour_wins_and_every_reason_is_kept():
    said = colour({"failing": ["a"], "outbox": 1, "queued_todos": 3, "held_mail": 1, "supervisor_awake": True,
                   "watchdog": {"findings": [{"target": "watch", "state": "failed", "detail": "stale"}]}})
    assert said["colour"] == RED
    assert len(said["reasons"]) == 6
    assert said["reasons"][0].startswith("watchdog: watch failed")


def status_of(tmp_path, watchdog_state=None, failing=()):
    stores = Stores(tmp_path)
    kept = FileWatchdogState(tmp_path / "watchdog_state.json")
    if watchdog_state is not None:
        kept.save(watchdog_state)
    reader = Mailboxes(catalog(tmp_path, "BATI"), stores.boxes, None, FakeProbe(set(failing)), stores.state,
                       FakeLock(), stores.outbox, FakeClock(), kept)
    return reader.status("BATI")


def test_the_status_read_carries_health_and_the_watchdog_last_run(tmp_path):
    clock = FakeClock()
    ok, _, data = status_of(tmp_path, WatchdogState(last_run=clock.now() - timedelta(minutes=3), findings=[
        WatchdogFinding(target="unit:agent-bridge-worker-machine", state="recovered", detail="restarted")]))
    assert ok and data["outbox"] == 0
    assert data["watchdog"]["last_run"] and data["watchdog"]["findings"][0]["state"] == "recovered"
    assert data["health"]["colour"] == YELLOW


def test_a_status_read_with_nothing_wrong_is_green(tmp_path):
    ok, _, data = status_of(tmp_path, WatchdogState(last_run=FakeClock().now()))
    assert ok and data["health"] == {"colour": GREEN, "reasons": ["every check passing"]}
