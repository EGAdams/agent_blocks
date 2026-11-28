"""A newly escalated request is mailed once; the backlog at first run is not."""
from datetime import timedelta

from machine_supervisor.adapters.stores import FileEscalationLedger
from machine_supervisor.operations.escalation_mail import EscalationMail

from .fakes import FakeClock, FakeLock, FakeMailer, Log


def view(n, timer="escalated", progress=100):
    return {"request_id": f"rq_{n}", "title": f"job {n}", "phase": "idle", "timer": timer, "last_progress_at": progress,
            "since_progress": "12 min", "next_action": "do the next step"}


class Source:
    def __init__(self, views):
        self.views = views

    def summaries(self):
        return self.views


def test_only_new_escalations_are_mailed_and_again_only_after_progress_and_six_hours(tmp_path):
    source, mailer, clock = Source([view(1)]), FakeMailer(), FakeClock()
    run = EscalationMail(source, FileEscalationLedger(tmp_path / "e.json"), mailer, FakeLock(), clock, Log())
    assert run.run() == "" and mailer.mails == []                       # the backlog is only noted
    source.views = [view(1), view(2), view(3, timer="warning")]
    assert run.run().startswith("sent")
    assert "job 2" in mailer.mails[0].body and "job 1" not in mailer.mails[0].body
    assert run.run() == "" and len(mailer.mails) == 1
    source.views = [view(2, progress=900)]                              # moved and stalled again, too soon
    assert run.run() == ""
    clock.at += timedelta(hours=7)
    assert run.run().startswith("sent") and len(mailer.mails) == 2
