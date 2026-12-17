"""The pass itself, over a real trace file and incident folder, with a fake n8n and a fake clock."""
import contextlib
import json

import pytest
from object_trace.adapters.sqlite_store import SqliteTraceStore
from object_trace.tracer import ObjectTracer

from supervisor_mirror.adapters.incidents import FileIncidentReader
from supervisor_mirror.adapters.runtime import FileStateStore
from supervisor_mirror.adapters.trace import TraceRunSource
from supervisor_mirror.interfaces import N8nUnavailable
from supervisor_mirror.mirror import PER_PASS, Mirror


class Clock:
    def __init__(self):
        self.at = 1_800_000_000.0

    def now(self):
        return self.at


class N8n:
    def __init__(self):
        self.beats, self.down, self.fail_after = [], False, None

    def alive(self):
        if self.down:
            raise N8nUnavailable("n8n did not answer")

    def post(self, beat):
        if self.down or (self.fail_after is not None and len(self.beats) >= self.fail_after):
            raise N8nUnavailable("n8n answered 500")
        self.beats.append(beat)


class Processes:
    def __init__(self):
        self.alive = set()

    def running(self, pid):
        return pid in self.alive


class World:
    def __init__(self, folder):
        self.clock, self.n8n, self.processes = Clock(), N8n(), Processes()
        self.incidents = folder / "incidents"
        self.incidents.mkdir()
        self.path, self.store = folder / "trace.db", FileStateStore(folder)
        self.tracer = ObjectTracer(SqliteTraceStore(self.path), clock=self.clock)
        self.count = 0

    def begin(self, label, implementation="machine_supervisor"):
        self.count += 1
        adw_id = f"{self.count:08x}"
        return self.tracer.begin("adw.run", f"adw.run:{adw_id}", implementation=implementation, label=label,
                                 run_id=adw_id, adw_id=adw_id)

    def ran(self, label, ok=True, line="done", state="completed"):
        trace = self.begin(label)
        outputs = {"state": state, "verified": ok, "retryable": False}
        trace.succeed(outputs=outputs, message=line) if ok else trace.fail(line, outputs=outputs)
        return trace.object.adw_id

    def look(self, minutes=1):
        self.clock.at += minutes * 60
        return Mirror("TEST", "/root", TraceRunSource(self.path), FileIncidentReader(self.incidents), self.processes,
                      self.n8n, self.store, self.clock).run()


@pytest.fixture
def world(tmp_path):
    made = World(tmp_path)
    made.look()
    return made


def test_a_failed_run_is_an_execution_of_its_own_that_says_why(world):
    adw_id = world.ran("watch", ok=False, line="TEST: 1/2 checks passing; failing: worker", state="permanent_failure")
    world.look()
    [beat] = world.n8n.beats
    assert (beat.adw_id, beat.lane, beat.outcome, beat.state) == (adw_id, "watch", "failed", "permanent_failure")
    assert "failing: worker" in beat.line
    world.look()
    assert len(world.n8n.beats) == 1                     # once


def test_the_same_failure_is_shown_hourly_with_its_count_and_then_its_recovery(world):
    for _ in range(40):
        world.ran("watch", ok=False, line="TEST: 1/2 checks passing; failing: worker")
        world.look(2)
    assert [beat.repeats for beat in world.n8n.beats if beat.outcome == "failed"] == [0, 29]
    world.ran("watch", line="TEST: 2/2 checks passing")
    world.look()
    last = world.n8n.beats[-1]
    assert (last.outcome, last.recovered_after) == ("succeeded", 40)
    assert world.store.load().failures == {}


def test_a_different_failure_of_the_same_adw_is_shown_at_once(world):
    world.ran("watch", ok=False, line="failing: worker")
    world.ran("watch", ok=False, line="failing: worker, disk")
    world.look()
    assert len(world.n8n.beats) == 2


def test_quiet_runs_are_counted_into_one_execution_every_half_hour(world):
    for _ in range(16):
        world.ran("watch", line="TEST: 2/2 checks passing")
        world.ran("continue", state="no_work")
        world.look(2)
    [beat] = world.n8n.beats
    assert beat.lane == "routine" and beat.routine["watch"]["ok"] >= 14 and beat.routine["continue"]["failed"] == 0


def test_a_run_whose_process_is_gone_is_shown_once_as_never_finished(world):
    dead, alive = world.begin("followup"), world.begin("todo --work")
    world.tracer.begin("adw.run", "adw.run:other", implementation="another_workflow", label="not ours")
    world.processes.alive = set()
    source = TraceRunSource(world.path)
    pids = {run.adw_id: run.pid for run in source.running(0, world.clock.at + 999)}
    assert set(pids) == {dead.object.adw_id, alive.object.adw_id}
    world.look()                                          # still inside the grace
    assert world.n8n.beats == []
    world.processes.alive = set(pids.values())            # both share this test's pid
    world.look(5)
    assert world.n8n.beats == []
    world.processes.alive = set()
    world.look(), world.look()
    assert [beat.outcome for beat in world.n8n.beats] == ["unfinished", "unfinished"]


def test_an_n8n_that_is_down_delays_a_run_and_never_loses_or_doubles_it(world):
    ids = [world.ran("mail", line=f"sent {n}") for n in range(5)]
    world.n8n.down = True
    assert world.look().error
    assert world.store.load().last_error
    world.n8n.down, world.n8n.fail_after = False, 2       # goes down again half-way
    world.look()
    world.n8n.fail_after = None
    world.look()
    assert [beat.adw_id for beat in world.n8n.beats] == ids
    assert world.store.load().last_error == ""


def test_a_backlog_is_worked_off_a_bounded_number_at_a_time(world):
    ids = [world.ran("mail", line="sent") for _ in range(PER_PASS + 5)]
    assert world.look().backlog and len(world.n8n.beats) == PER_PASS
    world.look()
    assert [beat.adw_id for beat in world.n8n.beats] == ids


def test_the_first_pass_does_not_replay_history(tmp_path):
    world = World(tmp_path)
    world.ran("mail"), world.begin("watch")
    world.clock.at += 7200
    recent = world.ran("mail")
    world.look()
    assert [beat.adw_id for beat in world.n8n.beats] == [recent]


def test_a_trace_file_that_starts_again_does_not_stop_the_mirror(world):
    for _ in range(5):
        world.ran("mail")
    world.look()
    state = world.store.load()
    state.seq = 99999
    world.store.save(state)
    world.n8n.beats.clear()
    fresh = world.ran("mail")
    world.look()
    assert fresh in [beat.adw_id for beat in world.n8n.beats]


def test_an_exception_is_shown_with_its_type_and_place(world):
    trace = world.begin("followup")
    try:
        raise OSError("Temporary failure in name resolution")
    except OSError as error:
        trace.fail(error)
    world.look()
    [beat] = world.n8n.beats
    assert beat.error_type == "OSError" and "name resolution" in beat.line


def test_no_money_account_number_or_message_reaches_n8n(world):
    world.ran("talk R46", line="The private answer about Mom's account")
    world.ran("mail", ok=False, line="refused: balance $1,234.56 of account 123456789012")
    world.look()
    said = " ".join(beat.model_dump_json() for beat in world.n8n.beats)
    assert "private" not in said and "1,234.56" not in said and "123456789012" not in said
    assert len(world.n8n.beats) == 2


def test_only_one_pass_runs_at_a_time(world):
    with world.store.only_one() as mine:
        assert mine
        assert world.look() is None


INCIDENT = "20261216T110452Z-test-96ebab"


def attempt(rung, machine, fixed):
    return {"rung": rung, "machine": machine, "fixed": fixed, "at": "x",
            "report": {"machine": machine, "diagnosis": "the unit was down", "actions": ["a"], "needs": ""},
            "recheck": [{"check": "worker", "ok": fixed, "detail": "inactive"}]}


@pytest.mark.parametrize(("attempts", "status", "path"), [
    ([attempt(1, "TEST", True)], "fixed", ["rung 1", "fixed"]),
    ([attempt(1, "TEST", False), attempt(2, "R46", True)], "fixed", ["rung 1", "rung 2", "fixed"]),
    ([attempt(1, "A", False), attempt(2, "B", False), attempt(3, "C", False)], "unresolved",
     ["rung 1", "rung 2", "rung 3", "mail"]),
    ([], "fixed", ["fixed"]),
    ([], "open", ["end"]),
])
def test_an_incident_is_shown_as_the_rungs_it_climbed(world, attempts, status, path):
    (world.incidents / f"{INCIDENT}.json").write_text(json.dumps({
        "id": INCIDENT, "status": status, "attempts": attempts,
        "failures": [{"check": "worker", "ok": False, "detail": "inactive"}]}))
    (world.incidents / "a-directory.json").mkdir()
    world.ran(f"supervise {INCIDENT}", ok=status == "fixed", line=f"incident {INCIDENT}: {status}")
    world.look()
    view = world.n8n.beats[0].incident
    assert [view.next, *(rung.next for rung in view.rungs)] == path
    assert view.failing == ["worker: inactive"]


def test_a_supervise_run_with_no_such_incident_still_shows(world):
    world.ran("supervise ../../etc/passwd", ok=False, line="no incident")
    world.look()
    assert world.n8n.beats[0].incident is None


def test_the_state_store_survives_a_second_holder(tmp_path):
    store = FileStateStore(tmp_path)
    with contextlib.ExitStack() as stack:
        assert stack.enter_context(store.only_one()) is True
        with store.only_one() as second:
            assert second is False
