"""One check per stall, bounded runs, one mail a day. No model, no network."""
from machine_supervisor.adapters.stores import FileFollowUpLedger
from machine_supervisor.models import AgentReport
from machine_supervisor.operations.followup import PER_PASS, IdleFollowUp

from .fakes import FakeClock, FakeLock, FakeMailer, Log


def view(n, **over):
    base = {"request_id": f"rq_{n}", "title": f"job {n}", "phase": "idle", "client": "chat", "last_progress_at": 100,
            "since_progress_seconds": 7200 + n, "deliverables": [],
            "child_tasks": [{"task_id": f"t_{n}", "agent": "codex", "state": "succeeded"}]}
    return {**base, **over}


class Source:
    def __init__(self, views):
        self.views = views

    def open_requests(self):
        return self.views


class Checker:
    def __init__(self, error=""):
        self.seen, self.error = [], error

    def check(self, found, quiet_hours):
        self.seen.append(found["request_id"])
        return AgentReport(machine="SQMC", role="followup", diagnosis="stopped", needs="EG decides", error=self.error)


def build(tmp_path, views, checker=None):
    checker, mailer = checker or Checker(), FakeMailer()
    clock = FakeClock()
    clock.at = clock.at.replace(hour=18)                 # past the mail hour in any US time zone
    pass_ = IdleFollowUp(Source(views), checker, FileFollowUpLedger(tmp_path / "f.json"), mailer, FakeLock(), clock, Log())
    return pass_, checker, mailer, clock


def test_each_stall_is_checked_once_in_bounded_passes_and_mailed_once_a_day(tmp_path):
    views = [view(n) for n in range(PER_PASS + 2)]
    run, checker, mailer, clock = build(tmp_path, views)
    assert len(run.run().checked) == PER_PASS
    assert len(run.run().checked) == 2
    assert run.run().checked == [] and len(checker.seen) == PER_PASS + 2
    assert len(mailer.mails) == 1 and "EG decides" in mailer.mails[0].body
    views[0]["last_progress_at"] = 200                   # it moved and stalled again
    assert run.run().checked == ["rq_0"]
    clock.at = clock.at.replace(day=clock.at.day + 1)
    run.run()
    assert len(mailer.mails) == 2


def test_executing_blocked_and_fresh_requests_are_left_alone(tmp_path):
    running = view(1, child_tasks=[{"task_id": "t", "agent": "a", "state": "running"}])
    run, checker, mailer, _ = build(tmp_path, [running, view(2, blocked_on="EG"), view(3, since_progress_seconds=60)])
    outcome = run.run()
    assert (outcome.idle, checker.seen, mailer.mails) == (0, [], [])


def test_an_agent_that_cannot_answer_stops_the_pass_and_is_tried_only_twice(tmp_path):
    run, checker, _, _ = build(tmp_path, [view(1)], Checker(error="usage limit"))
    for _ in range(4):
        run.run()
    assert checker.seen == ["rq_1", "rq_1"]


def test_the_morning_mail_waits_until_every_idle_request_has_been_looked_at(tmp_path):
    run, _, mailer, clock = build(tmp_path, [view(n) for n in range(PER_PASS + 1)])
    clock.at = clock.at.astimezone().replace(hour=9)
    run.run()
    assert mailer.mails == []
    run.run()
    assert len(mailer.mails) == 1 and "Not checked yet" not in mailer.mails[0].body
