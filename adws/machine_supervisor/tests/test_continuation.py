"""Working idle requests: offline, with fakes for the Gateway, the clones and the agent; the box is checked as argv,
and for real where bubblewrap is installed."""
import shutil
import subprocess
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from io import BytesIO
from pathlib import Path
from urllib.error import URLError

import pytest

from machine_supervisor.adapters import continuation as adapters
from machine_supervisor.adapters.continuation import Bubblewrap, GatewayRequestDesk
from machine_supervisor.adapters.stores import FileFollowUpLedger
from machine_supervisor.guards.bash_guard import verdict
from machine_supervisor.models import AgentReport
from machine_supervisor.operations.continuation import PER_REQUEST, Continuation


def test_gateway_transport_retry_reuses_the_same_idempotent_submission(tmp_path, monkeypatch):
    token = tmp_path / "token"
    token.write_text("test")
    calls = []

    def urlopen(request, timeout):
        calls.append(request.data)
        if len(calls) == 1:
            raise URLError("temporary network failure")
        return BytesIO(b'{"task_id":"original-task"}')

    monkeypatch.setattr(adapters.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(adapters, "sleep", lambda _: None)
    desk = GatewayRequestDesk("https://example.invalid", token)
    assert desk.call("/tasks", {"idempotency_key": "one-assignment"}, retries=2) == {"task_id": "original-task"}
    assert len(calls) == 2 and calls[0] == calls[1]


class Clock:
    at = datetime(2026, 11, 28, 15, 0, tzinfo=timezone.utc)

    def now(self):
        return self.at


class Lock:
    @contextmanager
    def hold(self, name):
        yield True


class Log:
    def line(self, text):
        pass


class Source:
    def __init__(self, *rows):
        self.rows = list(rows)

    def summaries(self):
        return self.rows

    def request(self, request_id):
        return {"request_id": request_id}


def row(rid, phase="idle", quiet=300, at=1000):
    return {"request_id": rid, "title": rid, "phase": phase, "since_progress_seconds": quiet, "last_progress_at": at}


class Desk:
    def __init__(self, claims=True):
        self.calls, self.claims = [], claims

    def claim(self, request_id, seconds):
        self.calls.append(("claim", request_id, seconds))
        return self.claims

    def report(self, request_id, finding, needs, owner):
        self.calls.append(("report", request_id, finding, needs, owner))
        return True

    def release(self, request_id, reason):
        self.calls.append(("release", request_id, reason))
        return True


class Folders:
    def __init__(self, changed=()):
        self.changed = list(changed)

    def prepare(self, request_id):
        return Path("/nowhere") / request_id

    def keep(self, request_id):
        return self.changed


class Agent:
    def __init__(self, **report):
        self.report = report

    def work(self, view, quiet_hours, folder):
        if "boom" in self.report:
            raise RuntimeError("boom")
        return AgentReport(machine="SQMC", role="continue", **self.report)


def make(tmp_path, source, desk=None, folders=None, agent=None):
    return Continuation(source, desk or Desk(), folders or Folders(), agent or Agent(diagnosis="looked"),
                        FileFollowUpLedger(tmp_path / "c.json"), Lock(), Clock(), Log(), 1200)


def test_takes_the_freshest_idle_request_only_and_reports_the_branch(tmp_path):
    desk = Desk()
    source = Source(row("rq_old", quiet=9000), row("rq_new", quiet=90), row("rq_blocked", phase="blocked", quiet=70),
                    row("rq_young", quiet=20), row("rq_busy", phase="recovering"))
    out = make(tmp_path, source, desk, Folders(["commit abc on branch supervisor/rq_new in SQMC:/w"]),
               Agent(diagnosis="Fixed it.", needs="Try it.")).run()
    assert out.request_id == "rq_new" and out.idle == 2
    assert desk.calls[0] == ("claim", "rq_new", 1380)
    assert desk.calls[1][3] == "Review and release commit abc on branch supervisor/rq_new in SQMC:/w. Try it."
    assert desk.calls[1][4] == "request owner" and len(desk.calls) == 2


def test_a_report_always_names_something_needed_and_a_stall_is_worked_once(tmp_path):
    desk = Desk()
    work = make(tmp_path, Source(row("rq_a")), desk, agent=Agent(diagnosis="Already done.", believes_fixed=True))
    work.run()
    assert desk.calls[1][3] == "Independently verify the result and attach the evidence."
    assert work.run().note == "nothing to take up" and len(desk.calls) == 2


@pytest.mark.parametrize(("report", "changes"), [
    ({"diagnosis": "Could not ship it.", "needs": "Review required."}, []),
    ({"diagnosis": "Local tests passed.", "believes_fixed": True}, ["unreleased commit"]),
    ({"diagnosis": "Blocked.", "believes_fixed": True, "needs": "Release pending."}, []),
])
def test_incomplete_work_does_not_set_the_completion_flag(tmp_path, report, changes):
    desk = Desk()
    work = make(tmp_path, Source(row("rq_a")), desk, Folders(changes), Agent(**report))
    work.run()
    assert not FileFollowUpLedger(tmp_path / "c.json").load().records["rq_a@1000"].done


def test_a_pass_without_a_known_prerequisite_releases_the_lease_and_retries_at_most_twice(tmp_path):
    desk = Desk()
    work = make(tmp_path, Source(row("rq_a")), desk, agent=Agent(diagnosis="I could not finish the inspection."))
    for _ in range(3):
        work.run()
    assert [c[0] for c in desk.calls] == ["claim", "release"] * PER_REQUEST


def test_an_existing_agent_owns_the_prerequisite_when_it_can_clear_it(tmp_path):
    class WorkWithReviewer(Source):
        def request(self, request_id):
            return {"request_id": request_id, "client": "chatgpt", "deliverables": [{"agent": "codex"}]}

    desk = Desk()
    work = make(tmp_path, WorkWithReviewer(row("rq_a")), desk,
                agent=Agent(diagnosis="Candidate ready.", needs="Review the checks.", needs_owner="codex"))
    work.run()
    assert desk.calls[-1] == ("report", "rq_a", "Candidate ready.", "Review the checks.", "codex")


@pytest.mark.parametrize("report", [{"reached": False, "error": "usage limit"}, {"error": "cut off"}])
def test_no_answer_gives_the_request_back_and_is_tried_only_twice(tmp_path, report):
    desk = Desk()
    work = make(tmp_path, Source(row("rq_a")), desk, agent=Agent(**report))
    for _ in range(PER_REQUEST + 2):
        work.run()
    assert [c[0] for c in desk.calls] == ["claim", "release"] * PER_REQUEST


def test_a_crash_releases_the_claim(tmp_path):
    desk = Desk()
    with pytest.raises(RuntimeError):
        make(tmp_path, Source(row("rq_a")), desk, agent=Agent(boom=True)).run()
    assert desk.calls[-1][0] == "release"


def test_a_request_its_owner_just_moved_is_left_alone(tmp_path):
    desk = Desk(claims=False)
    assert "moved" in make(tmp_path, Source(row("rq_a")), desk).run().note
    assert len(desk.calls) == 1


def test_the_boxed_guard_denies_reaching_out():
    for command in ["curl https://example.com", "cd x && ssh host ls", "python3 -c 'open(\"http://localhost:8765\")'",
                    "git commit -m x"]:
        assert verdict(command, False, boxed=True), command
    assert verdict("python -m pytest -q tests && grep -rn curl .", False, boxed=True) is None


@pytest.mark.skipif(not shutil.which("bwrap"), reason="bubblewrap is not installed here")
def test_the_box_hides_the_home_folder_and_writes_only_where_allowed(tmp_path):
    home = tmp_path / "home"
    folder = home / "work"
    folder.mkdir(parents=True)
    secret = home / "secret"
    secret.write_text("s")
    resolver = Path("/etc/resolv.conf").resolve()
    allowed = str(resolver) if resolver.is_relative_to("/mnt") or resolver.is_relative_to("/run") else ""
    script = ('test ! -e "$1" && test "$(find /mnt /run -mindepth 1 ! -type d)" = "$2" '
              '&& ! touch /usr/x 2>/dev/null && touch made')
    command = ["/bin/sh", "-c", script, "isolation-test", str(secret), allowed]
    done = subprocess.run(Bubblewrap(home, [], []).argv(folder, command), capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    assert (folder / "made").exists()


def test_a_paused_pass_claims_nothing_and_starts_no_agent(tmp_path):
    flag, desk = tmp_path / "paused", Desk()
    flag.write_text("EG: too many alerts")
    outcome = Continuation(Source(row("rq_1")), desk, Folders(), None, FileFollowUpLedger(tmp_path / "c.json"),
                           Lock(), Clock(), Log(), 600, paused=flag.exists).run()
    assert desk.calls == [] and "paused" in outcome.note
