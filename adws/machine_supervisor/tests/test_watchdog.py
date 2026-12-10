"""The Level-3 watchdog (operations/watchdog.py), offline: fake systemd and cron, real lock files and processes.

Phase 3 of the 2026-12-10 reliability repair, plus defect G (recovery stays inside the one hung task).
"""
import os
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone

import pytest

from machine_supervisor.adapters.stores import FileOutbox, FlockLock
from machine_supervisor.adapters.watchdog import FileWatchdogState, LockFileHolders, PosixProcesses
from machine_supervisor.models import LockHolder, Machine, Ran, UnitStatus, WatchdogSpec
from machine_supervisor.operations.watchdog import Watchdog

from .fakes import Counter, FakeClock, FakeLock, Log, catalog


class Units:
    """systemd as a script: each unit's states in order; restart() pops the next one."""
    def __init__(self, states: dict[str, list[UnitStatus]]) -> None:
        self.states, self.restarted = states, []

    def look(self, unit: str) -> UnitStatus:
        return self.states[unit][0]

    def restart(self, unit: str) -> Ran:
        self.restarted.append(unit)
        if len(self.states[unit]) > 1:
            self.states[unit].pop(0)
        return Ran(code=0)


def failed(exit_status: int = 1) -> UnitStatus:
    return UnitStatus(unit="u", active="failed", result="exit-code", exit_status=exit_status)


ACTIVE = UnitStatus(unit="u", active="active", result="success")


class Holders:
    def __init__(self, held: list[LockHolder]) -> None:
        self.list = held

    def held(self) -> list[LockHolder]:
        return list(self.list)


class Processes:
    def __init__(self, dies_on: str = "term") -> None:
        self.dies_on, self.dead, self.signals = dies_on, set(), []

    def alive(self, pid: int) -> bool:
        return pid not in self.dead

    def stop(self, pid: int, force: bool) -> bool:
        self.signals.append((pid, "KILL" if force else "TERM"))
        if force or self.dies_on == "term":
            self.dead.add(pid)
        return True


class Watch:
    def __init__(self, age: float | None = 60, scheduled: bool = True, fixes: bool = True) -> None:
        self._age, self._scheduled, self.fixes, self.runs = age, scheduled, fixes, 0

    def age(self):
        return self._age

    def scheduled(self) -> bool:
        return self._scheduled

    def run_once(self) -> Ran:
        self.runs += 1
        if self.fixes:
            self._age = 1
        return Ran(code=0)


def build(tmp_path, units=None, holders=None, processes=None, watch=None, spec=None, clock=None):
    machine = catalog(tmp_path).me().model_copy(update={"watchdog": spec or WatchdogSpec(
        units=list((units.states if units else {}).keys()), settle_seconds=0)})
    outbox, flush = FileOutbox(tmp_path / "outbox"), Counter()
    dog = Watchdog(machine, units or Units({}), holders or Holders([]), processes or Processes(),
                   FileWatchdogState(tmp_path / "watchdog_state.json"), watch or Watch(), outbox, flush, FakeLock(),
                   clock or FakeClock(), Log(), "*/2 * * * * python adw_machine_watch.py")
    return dog, outbox, flush


def by_target(state):
    return {f.target: f for f in state.findings}


def test_all_healthy_does_nothing_and_mails_nobody(tmp_path):
    units = Units({"worker.service": [ACTIVE]})
    dog, outbox, flush = build(tmp_path, units=units)
    state = dog.run()
    assert {f.state for f in state.findings} == {"healthy"}
    assert units.restarted == [] and outbox.pending() == [] and flush.nudges == 0
    assert state.last_run is not None


def test_a_failed_unit_is_restarted_and_proven_running(tmp_path):
    units = Units({"worker.service": [failed(), ACTIVE]})
    dog, outbox, flush = build(tmp_path, units=units)
    found = by_target(dog.run())["unit:worker.service"]
    assert found.state == "recovered" and units.restarted == ["worker.service"]
    assert len(outbox.pending()) == 1 and flush.nudges == 1


def test_a_unit_that_keeps_failing_is_restarted_within_its_budget_then_left_for_a_person(tmp_path):
    units = Units({"worker.service": [failed()]})               # never comes back
    dog, outbox, _ = build(tmp_path, units=units)
    states = [by_target(dog.run())["unit:worker.service"] for _ in range(6)]
    assert len(units.restarted) == 3                             # max_restarts per window: no restart storm
    assert all(s.state == "failed" for s in states)
    assert "no restart storm" in states[-1].detail
    assert len(outbox.pending()) <= 2                            # once for "failed", not once per run


def test_the_budget_refills_after_the_window(tmp_path):
    units, clock = Units({"worker.service": [failed()]}), FakeClock()
    dog, _, _ = build(tmp_path, units=units, clock=clock)
    for _ in range(4):
        dog.run()
    assert len(units.restarted) == 3
    clock.at += timedelta(minutes=61)
    dog.run()
    assert len(units.restarted) == 4


def test_exit_78_is_a_refused_configuration_and_is_never_restarted(tmp_path):
    units = Units({"worker.service": [failed(78)]})
    dog, outbox, _ = build(tmp_path, units=units)
    found = by_target(dog.run())["unit:worker.service"]
    assert found.state == "left_alone" and units.restarted == []
    assert len(outbox.pending()) == 1


def test_a_cleanly_stopped_unit_is_somebodys_choice_and_is_reported_once(tmp_path):
    units = Units({"worker.service": [UnitStatus(unit="u", active="inactive", result="success")]})
    dog, outbox, _ = build(tmp_path, units=units)
    for _ in range(5):
        dog.run()
    assert units.restarted == [] and len(outbox.pending()) == 1


def test_a_stale_cron_watch_is_run_once_and_checked(tmp_path):
    watch = Watch(age=3600)
    dog, outbox, _ = build(tmp_path, watch=watch)
    found = by_target(dog.run())["watch"]
    assert found.state == "recovered" and watch.runs == 1


def test_a_missing_crontab_line_is_reported_with_the_line_and_never_edited(tmp_path):
    watch = Watch(age=None, scheduled=False)
    dog, outbox, _ = build(tmp_path, watch=watch)
    found = by_target(dog.run())["watch"]
    assert found.state == "failed" and "adw_machine_watch.py" in found.detail
    (_, mail), = outbox.pending()
    assert "*/2 * * * *" in mail.body


def old(name: str, pid: int, minutes: int, command: str = "python /x/adws/adw_machine_supervise.py inc") -> LockHolder:
    return LockHolder(name=name, pid=pid, command=command,
                      since=datetime(2026, 11, 14, 12, 0, tzinfo=timezone.utc) - timedelta(minutes=minutes))


def test_g_only_the_hung_holder_is_stopped(tmp_path):
    holders = Holders([old("supervisor", 101, 300),                # over its 240 min: hung
                       old("request-r_a", 102, 30),                # busy within 120 min: left running
                       old("request-r_b", 103, 500, "vim notes"),  # not a supervisor ADW: never touched
                       old("followup", 104, 10)])
    processes = Processes()
    dog, _, _ = build(tmp_path, holders=holders, processes=processes)
    found = by_target(dog.run())
    assert processes.signals == [(101, "TERM")]
    assert found["lock:supervisor"].state == "recovered"
    assert found["lock:request-r_a"].state == "healthy"
    assert found["lock:request-r_b"].state == "left_alone"
    assert found["lock:followup"].state == "healthy"


def test_a_holder_that_ignores_sigterm_gets_sigkill_on_the_next_run(tmp_path):
    holders, processes = Holders([old("watch", 201, 90)]), Processes(dies_on="kill")
    dog, _, _ = build(tmp_path, holders=holders, processes=processes)
    assert by_target(dog.run())["lock:watch"].state == "recovering"
    assert by_target(dog.run())["lock:watch"].state == "recovered"
    assert processes.signals == [(201, "TERM"), (201, "KILL")]


def test_a_second_watchdog_run_while_one_holds_the_lock_does_nothing(tmp_path):
    dog, _, _ = build(tmp_path)
    with dog._lock.hold("watchdog"):
        assert dog.run() is None


# -- the real adapters: lock files and processes -------------------------------------------------------------------
HOLDER = """
import fcntl, os, sys, time
with open(sys.argv[1], "a+") as s:
    fcntl.flock(s, fcntl.LOCK_EX)
    s.seek(0); s.truncate(); s.write(f"{os.getpid()} {int(sys.argv[2])}\\n"); s.flush()
    print("held", flush=True)
    time.sleep(120)
"""


def hold_in_child(tmp_path, script_name: str, lock: str, epoch: int) -> subprocess.Popen:
    script = tmp_path / script_name
    script.write_text(HOLDER)
    child = subprocess.Popen([sys.executable, str(script), str(tmp_path / "locks" / f"{lock}.lock"), str(epoch)],
                             stdout=subprocess.PIPE, text=True)
    assert child.stdout.readline().strip() == "held"
    return child


def test_g_real_processes_only_the_hung_supervisor_adw_is_killed(tmp_path):
    (tmp_path / "locks").mkdir()
    now = int(time.time())
    hung = hold_in_child(tmp_path, "adw_machine_continue.py", "request-r_hung", now - 3 * 3600)
    busy = hold_in_child(tmp_path, "adw_machine_followup.py", "request-r_busy", now - 60)
    other = hold_in_child(tmp_path, "someone_elses_tool.py", "collect", now - 3 * 3600)
    try:
        held = {h.name: h for h in LockFileHolders(tmp_path / "locks").held()}
        assert set(held) == {"request-r_hung", "request-r_busy", "collect"}
        assert held["request-r_hung"].pid == hung.pid and "adw_machine_continue.py" in held["request-r_hung"].command

        clock = FakeClock()
        clock.at = datetime.now(timezone.utc)
        dog, _, _ = build(tmp_path, holders=LockFileHolders(tmp_path / "locks"), processes=PosixProcesses(),
                          clock=clock, spec=WatchdogSpec(settle_seconds=0))
        dog._clock.sleep = lambda s: time.sleep(0.5)
        found = by_target(dog.run())
        assert hung.wait(timeout=10) is not None                   # stopped
        assert busy.poll() is None and other.poll() is None        # untouched
        assert found["lock:request-r_hung"].state == "recovered"
        assert found["lock:request-r_busy"].state == "healthy"
        assert found["lock:collect"].state == "left_alone"
        assert {h.name for h in LockFileHolders(tmp_path / "locks").held()} == {"request-r_busy", "collect"}
    finally:
        for child in (hung, busy, other):
            child.kill()
            child.wait()


def test_flock_lock_records_its_holder_and_a_tester_does_not_wipe_it(tmp_path):
    lock = FlockLock(tmp_path / "locks")
    with lock.hold("watch") as mine:
        assert mine
        assert lock.busy("watch")                                   # a tester opens it too
        words = (tmp_path / "locks" / "watch.lock").read_text().split()
        assert words[0] == str(os.getpid())
    assert (tmp_path / "locks" / "watch.lock").read_text() == ""   # released: no stale holder left behind
    assert LockFileHolders(tmp_path / "locks").held() == []


def test_the_watchdog_probe_fails_when_the_timer_stops(tmp_path):
    from machine_supervisor.adapters.self_probes import WatchdogProbe
    from machine_supervisor.models import Check
    clock = FakeClock()
    probe = WatchdogProbe(tmp_path / "watchdog_state.json", clock)
    check = Check(name="watchdog", kind="watchdog", minutes=20)
    assert not probe.look(check).ok                                 # never ran: the timer is not installed
    dog, _, _ = build(tmp_path, clock=clock)
    dog.run()
    assert probe.look(check).ok
    clock.at += timedelta(minutes=30)
    assert not probe.look(check).ok


# -- review fixes: the budget survives a killed run; a stop reaches what the hung ADW started ------------------------

class DyingUnits(Units):
    """systemd whose restart never returns: the watchdog's own run is killed (its timeout, a crash) mid-restart."""
    def restart(self, unit: str) -> Ran:
        super().restart(unit)
        raise KeyboardInterrupt("watchdog run killed mid-restart")


def test_a_watchdog_run_killed_mid_restart_still_spent_its_budget(tmp_path):
    units = DyingUnits({"worker.service": [failed()]})
    dog, _, _ = build(tmp_path, units=units)
    for _ in range(6):
        with pytest.raises(KeyboardInterrupt):
            dog.run()
        if len(units.restarted) == 3:
            break
    found = by_target(dog.run())["unit:worker.service"]             # the fourth run finds the budget spent
    assert len(units.restarted) == 3 and found.state == "failed" and "no restart storm" in found.detail


def test_a_stop_saved_before_the_signal_so_a_killed_run_escalates_to_sigkill(tmp_path):
    class DyingProcesses(Processes):
        def stop(self, pid, force):
            super().stop(pid, force)
            if not force:
                raise KeyboardInterrupt("killed right after SIGTERM")

    old = datetime(2026, 11, 14, 8, 0, tzinfo=timezone.utc)
    holder = LockHolder(name="request-r1", pid=4242, command="python adw_machine_continue.py", since=old)
    processes = DyingProcesses(dies_on="never")
    dog, _, _ = build(tmp_path, holders=Holders([holder]), processes=processes)
    with pytest.raises(KeyboardInterrupt):
        dog.run()
    dog.run()
    assert processes.signals == [(4242, "TERM"), (4242, "KILL")]


SPAWNER = """
import subprocess, sys, time
child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])
print(child.pid, flush=True)
time.sleep(120)
"""


def spawn_with_child(tmp_path, new_session: bool):
    script = tmp_path / "adw_machine_spawner.py"
    script.write_text(SPAWNER)
    parent = subprocess.Popen([sys.executable, str(script)], stdout=subprocess.PIPE, text=True,
                              start_new_session=new_session)
    return parent, int(parent.stdout.readline())


def gone(pid: int, within: float = 10) -> bool:
    end = time.time() + within
    while time.time() < end:
        if not PosixProcesses().alive(pid):
            return True
        time.sleep(0.1)
    return False


@pytest.mark.parametrize("new_session", [True, False])
def test_stopping_a_hung_adw_also_stops_the_run_it_started(tmp_path, new_session):
    parent, child = spawn_with_child(tmp_path, new_session)
    try:
        assert PosixProcesses().stop(parent.pid, force=False)
        assert parent.wait(timeout=10) is not None and gone(child)   # the claude/codex child is not orphaned
    finally:
        for pid in (parent.pid, child):
            try:
                os.kill(pid, 9)
            except ProcessLookupError:
                pass
        parent.wait()
    assert os.getpgid(0) == os.getpgid(os.getpid())                 # this test's own group was never signalled


def test_lock_limits_stay_at_least_twice_the_longest_legitimate_run():
    """A slow but healthy pass must never look hung. If a timeout or batch size grows, this fails first."""
    from machine_supervisor.models import Policy
    from machine_supervisor.operations.continuation import LEASE_SPARE
    from machine_supervisor.operations.followup import PER_PASS
    policy, limits = Policy(), WatchdogSpec().lock_minutes
    longest = {"followup": PER_PASS * policy.followup_timeout,
               "continuation": policy.continue_timeout + LEASE_SPARE,
               "request-": policy.continue_timeout + LEASE_SPARE,
               "supervisor": max(policy.todo_batch, 3) * policy.agent_timeout}   # a batch, or three ladder rungs
    for name, seconds in longest.items():
        assert limits[name] * 60 >= 2 * seconds, name


def test_a_unit_not_installed_here_is_named_as_such_and_mailed_once_not_daily(tmp_path):
    units = Units({"ghost.service": [UnitStatus(unit="u", active="inactive", loaded="not-found")]})
    clock = FakeClock()
    dog, outbox, _ = build(tmp_path, units=units, clock=clock)
    found = by_target(dog.run())["unit:ghost.service"]
    assert found.state == "left_alone" and "no such user unit" in found.detail and units.restarted == []
    for _ in range(3):
        clock.at += timedelta(days=1)
        dog.run()
    assert len(outbox.pending()) == 1                               # once, not once a day


def test_left_alone_is_news_again_after_the_target_was_healthy(tmp_path):
    stopped = UnitStatus(unit="u", active="inactive", result="success")
    units, clock = Units({"worker.service": [stopped]}), FakeClock()
    dog, outbox, _ = build(tmp_path, units=units, clock=clock)
    dog.run()
    units.states["worker.service"] = [ACTIVE]
    clock.at += timedelta(minutes=5)
    dog.run()
    units.states["worker.service"] = [stopped]
    clock.at += timedelta(minutes=5)
    dog.run()
    assert len(outbox.pending()) == 2
