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
from machine_supervisor.adapters.continuation import Bubblewrap, CloneWorkspace, GatewayRequestDesk
from machine_supervisor.adapters.stores import FileFollowUpLedger
from machine_supervisor.guards.bash_guard import verdict
from machine_supervisor.models import AgentReport, FollowUp, FollowUpLedger, Machine, SavedPatch
from machine_supervisor.operations.continuation import PER_DAY, PER_REQUEST, Continuation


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
        self.changed = [SavedPatch(repository="agent_blocks", revision=revision, branch="supervisor/rq_new",
                                   workspace="SQMC:/w", main="def456", check="applies") for revision in changed]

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


def test_takes_the_oldest_eligible_request_only_and_reports_the_branch(tmp_path):
    desk = Desk()
    source = Source(row("rq_old", quiet=90), row("rq_new", quiet=9000), row("rq_blocked", phase="blocked", quiet=70),
                    row("rq_young", quiet=20), row("rq_busy", phase="recovering"))
    work = make(tmp_path, source, desk, Folders(["abc"]), Agent(diagnosis="Fixed it.", needs="Try it."))
    out = work.run()
    assert out.request_id == "rq_new" and out.idle == 2
    assert out.blocked == 1
    assert desk.calls[0] == ("claim", "rq_new", 1380)
    assert "agent_blocks abc (applies on main def456)" in desk.calls[1][3]
    assert "Try it." in desk.calls[1][3]
    assert desk.calls[1][4] == "request owner" and len(desk.calls) == 2
    source.rows[1]["phase"] = "blocked"
    assignment, = work.pending_reviews()
    assert assignment.request_id == "rq_new"
    assert assignment.review_owner == "request owner"
    assert assignment.patches[0].revision == "abc"
    source.rows[1]["state"] = "completed"
    assert work.pending_reviews() == []


def test_a_saved_patch_still_gets_a_review_when_the_agent_stops_without_an_answer(tmp_path):
    desk = Desk()
    work = make(tmp_path, Source(row("rq_new")), desk, Folders(["abc"]), Agent(reached=False, error="timeout"))
    work.run()
    assert desk.calls[-1][0] == "report"
    assert work.pending_reviews()[0].patches[0].revision == "abc"


def test_saved_patch_is_compared_with_current_main_and_recovered_on_replay(tmp_path):
    class TestBox:
        def argv(self, folder, command):
            return command

    def git(repo, *argv):
        return subprocess.check_output(["git", "-C", str(repo), *argv], text=True).strip()

    def commit(repo, content):
        (repo / "example.txt").write_text(content)
        git(repo, "add", "example.txt")
        git(repo, "-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-qm", "update example")

    repo = tmp_path / "agent_blocks"
    git(tmp_path, "init", "-b", "main", str(repo))
    commit(repo, "initial\n")
    git(repo, "config", "user.name", "Test")
    git(repo, "config", "user.email", "test@example.invalid")
    for _ in range(20):
        git(repo, "commit", "--allow-empty", "-qm", "past work")
    machine = Machine(name="SQMC", hostname="sqmc", ssh={"host": "localhost", "user": "test"},
                      python="/usr/bin/python3", repo=str(repo), claude="/bin/false")
    workspace = CloneWorkspace(tmp_path / "work", [repo], TestBox(), machine)
    clone = workspace.prepare("rq_review") / repo.name
    assert git(clone, "rev-list", "--count", "HEAD") == "20"
    assert git(clone, "rev-parse", "--is-shallow-repository") == "true"
    assert not (clone / ".git/objects/info/alternates").exists()
    (clone / "example.txt").write_text("candidate\n")
    patch, = workspace.keep("rq_review")
    assert patch.check == "applies"
    assert patch.main == git(repo, "rev-parse", "main")
    # Simulate a pass interrupted after the commit was made.
    assert workspace.keep("rq_review") == [patch]
    commit(repo, "other work\n")
    updated, = workspace.keep("rq_review")
    assert updated.revision == patch.revision
    assert updated.check == "needs rebase"
    assert git(repo, "status", "--porcelain") == ""
    commit(repo, "candidate\n")
    assert workspace.keep("rq_review")[0].check == "already present"


def test_a_report_always_names_something_needed_and_a_stall_is_worked_once(tmp_path):
    desk = Desk()
    work = make(tmp_path, Source(row("rq_a")), desk, agent=Agent(diagnosis="Already done.", believes_fixed=True))
    work.run()
    assert desk.calls[1][3] == "Independently verify the result and attach the evidence."
    assert "1 checked" in work.run().note and len(desk.calls) == 2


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
    assert FileFollowUpLedger(tmp_path / "c.json").load().records["rq_a@1000"].error == "RuntimeError: boom"


def test_a_request_its_owner_just_moved_is_left_alone(tmp_path):
    desk = Desk(claims=False)
    assert "1 busy or moved" in make(tmp_path, Source(row("rq_a")), desk).run().note
    assert len(desk.calls) == 1


def test_a_moved_request_does_not_starve_the_next_request(tmp_path):
    class MovedDesk(Desk):
        def claim(self, request_id, seconds):
            super().claim(request_id, seconds)
            return request_id != "rq_a"

    work = make(tmp_path, Source(row("rq_a", quiet=100), row("rq_b", quiet=90)), MovedDesk())
    assert work.run().request_id == "rq_b"


def test_elapsed_attempts_at_the_same_stall_do_not_block_pickup(tmp_path):
    desk = Desk()
    work = make(tmp_path, Source(row("rq_a")), desk)
    for _ in range(PER_REQUEST):
        work.run()
    assert "1 waiting for retry budget" in work.run().note
    work._clock.at += timedelta(days=1, seconds=1)
    assert work.run().request_id == "rq_a"
    assert FileFollowUpLedger(tmp_path / "c.json").load().records["rq_a@1000"].attempts == 1


def test_codex_can_pick_up_a_stall_after_legacy_claude_quota_refusals(tmp_path):
    ledger = FileFollowUpLedger(tmp_path / "c.json")
    rejected_at = Clock.at - timedelta(minutes=1)
    ledger.save(FollowUpLedger(
        runs=[Clock.at - timedelta(minutes=n) for n in range(1, PER_DAY + 1)],
        records={"rq_a@1000": FollowUp(request_id="rq_a", title="rq_a", checked_at=rejected_at,
            attempts=PER_REQUEST, error="You've hit your weekly limit · resets Dec 14, 3am (America/New_York)")}))
    work = Continuation(Source(row("rq_a")), Desk(), Folders(), Agent(diagnosis="looked"),
                        ledger, Lock(), Clock(), Log(), 1200, usage_provider="codex")
    assert work.run().request_id == "rq_a"
    latest = ledger.load()
    assert latest.records["rq_a@1000"].provider == "codex"
    assert rejected_at not in latest.runs and len(latest.runs) == PER_DAY


def test_quota_refusal_preserves_run_budget_and_delays_the_provider(tmp_path):
    class Quota:
        def until(self, error, now):
            assert error == "quota"
            return now + timedelta(hours=1)

    ledger = FileFollowUpLedger(tmp_path / "c.json")
    desk = Desk()
    work = Continuation(Source(row("rq_a")), desk, Folders(), Agent(error="quota"),
                        ledger, Lock(), Clock(), Log(), 1200, usage_limit=Quota(), usage_provider="codex")
    assert work.run().request_id == "rq_a"
    saved = ledger.load()
    assert saved.runs == [] and saved.records["rq_a@1000"].attempts == 0
    assert work.run().state == "waiting" and len(desk.calls) == 2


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
