"""Local fixtures only. No live systemctl, gateway calls, tasks or mail."""
import os
import sqlite3
from datetime import timedelta

import pytest

from agent_bridge_worker.adapters.machine_poll import GuardedMachinePoll, MachinePoll, claim_gate
from machine_supervisor.adapters.bridge_health import BridgeHealth
from machine_supervisor.models import UnitStatus, WatchdogSpec

from .fakes import FakeClock
from .test_watchdog import Units, build, by_target

UNIT = BridgeHealth.lane.unit
TARGET = f"unit:{UNIT}"


def test_registration_failures_count_reset_and_interlock(tmp_path):
    path = tmp_path / "poll.json"
    observer = GuardedMachinePoll(path)

    def broken():
        raise RuntimeError("machine lane: shiori is not a post-office agent that takes Bridge work")

    for count in (1, 2):
        with pytest.raises(RuntimeError):
            observer.protect(broken)()
        observer.changed(MachinePoll(phase="waiting", outcome="error"))
        record = observer.read()
        assert record["errors"] == count and record["component"] == "registration/shiori"
        assert record["pid"] == os.getpid() and record["guarded"]
    with claim_gate(path) as mine, pytest.raises(RuntimeError, match="recovery in progress"):
        assert mine
        observer.protect(lambda: pytest.fail("claimed during restart"))()
    observer.changed(MachinePoll(phase="waiting", outcome="idle"))
    assert observer.read()["errors"] == 0


def setup_dog(tmp_path):
    clock = FakeClock()
    units = Units({UNIT: [UnitStatus(unit=UNIT, active="active", pid=11)]})
    spec = WatchdogSpec(units=[UNIT], max_restarts=2, settle_seconds=0)
    dog, outbox, flush = build(tmp_path, units=units, spec=spec, clock=clock)
    monitor = BridgeHealth(tmp_path / "trace.db", tmp_path / "poll.json", tmp_path / "hold")
    dog._bridge = monitor
    poll = MachinePoll(phase="waiting", checked_at=clock.at, next_check_at=clock.at + timedelta(seconds=900),
                       pid=11, guarded=True, errors=2, component="registration/shiori", outcome="error")
    monitor.poll.write_text(poll.model_dump_json())
    return dog, monitor, units, poll, outbox


def test_restart_requires_fresh_pid_and_successful_poll(tmp_path):
    dog, monitor, units, poll, _ = setup_dog(tmp_path)
    units.states[UNIT].append(UnitStatus(unit=UNIT, active="active", pid=12))
    restart = units.restart

    def fixed(unit):
        with claim_gate(monitor.poll) as mine:
            assert not mine
        monitor.poll.write_text(poll.model_copy(update={"pid": 12, "outcome": "idle", "errors": 0}).model_dump_json())
        return restart(unit)

    units.restart = fixed
    finding = by_target(dog.run())[TARGET]
    assert finding.state == "recovered" and "shiori" in finding.detail and "PID 12" in finding.detail
    assert by_target(dog.run())[TARGET].state == "healthy"
    assert units.restarted == [UNIT]


def test_budget_persists_and_escalation_deduplicates(tmp_path):
    dog, monitor, units, poll, outbox = setup_dog(tmp_path)
    for _ in range(3):
        finding = by_target(dog.run())[TARGET]
        assert finding.state == "failed"
    assert "already acted 2 times" in finding.detail and "EG:" in finding.detail
    assert len(units.restarted) == 2 and len(outbox.pending()) == 1
    assert len(dog.status().restarts[TARGET]) == 2


@pytest.mark.parametrize("update", [{"phase": "working"}, {"pid": 3}, {"guarded": False},
                                    {"errors": 1}, {"outcome": "offline"}, {"outcome": "slow_down"}])
def test_never_restart_without_evidence(tmp_path, update):
    dog, monitor, units, poll, _ = setup_dog(tmp_path)
    monitor.poll.write_text(poll.model_copy(update=update).model_dump_json())
    dog.run()
    assert not units.restarted


def test_overdue_idle_poll_respects_claim_lock_hold_and_auth(tmp_path):
    dog, monitor, units, poll, _ = setup_dog(tmp_path)
    monitor.poll.write_text(poll.model_copy(update={"outcome": "idle", "next_check_at":
                            poll.checked_at - timedelta(seconds=190)}).model_dump_json())
    with claim_gate(monitor.poll):
        dog.run()
    monitor.hold.touch()
    dog.run()
    monitor.hold.unlink()
    assert not units.restarted
    dog.run()
    assert len(units.restarted) == 1
    units.states[UNIT] = [UnitStatus(unit=UNIT, active="failed", exit_status=78)]
    assert by_target(dog.run())[TARGET].state == "left_alone"
    assert len(units.restarted) == 1


def test_long_drain_uses_real_lease_events_and_never_kills_work(tmp_path):
    dog, monitor, units, poll, _ = setup_dog(tmp_path)
    monitor.poll.write_text(poll.model_copy(update={"phase": "working", "checked_at":
                            poll.checked_at - timedelta(minutes=20)}).model_dump_json())
    assert by_target(dog.run())[TARGET].state == "failed"
    with sqlite3.connect(monitor.trace) as db:
        db.execute("CREATE TABLE trace_objects(object_id,kind,pid,created_at)")
        db.execute("CREATE TABLE trace_events(object_id,kind,at)")
        db.execute("INSERT INTO trace_objects VALUES(1,'bridge.task_run',11,?)", (poll.checked_at.timestamp(),))
        db.execute("INSERT INTO trace_events VALUES(1,'heartbeat',?)", (poll.checked_at.timestamp(),))
    assert by_target(dog.run())[TARGET].state == "healthy"
    assert not units.restarted
