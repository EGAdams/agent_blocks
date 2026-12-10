"""Regression tests for the 2026-12-10 supervisor reliability repair (defects B, C, D, E, F and I).

Each test names its defect. They run offline: three Receivers in one process, file stores in tmp_path.
"""
import io
import json
from contextlib import redirect_stdout

import pytest
from agent_comms.models import TaskStatus

from machine_supervisor import envelopes
from machine_supervisor.adapters.mailer import ChainMailer
from machine_supervisor.adapters.stores import FileEscalationLedger, FileFollowUpLedger
from machine_supervisor.adw import finish
from machine_supervisor.errors import Undelivered
from machine_supervisor.models import AgentReport, Mail, MailReceipt, Ran
from machine_supervisor.operations.collect import Collector
from machine_supervisor.operations.courier import Courier
from machine_supervisor.operations.escalation_mail import EscalationMail
from machine_supervisor.operations.followup import IdleFollowUp
from machine_supervisor.operations.handlers import AlertHandler
from machine_supervisor.operations.locks import request_lock
from machine_supervisor.operations.mailbox import Mailboxes
from machine_supervisor.operations.receive import Receiver
from machine_supervisor.operations.todo import TodoPoster, TodoWorker
from machine_supervisor.adapters.usage_limit import ClaudeUsageLimit

from .fakes import (Counter, FakeAgent, FakeClock, FakeLock, FakeMailer, FakeProbe, FakeToast, Log, LoopCarrier,
                    Stores, catalog)


def answer_of(**kwargs) -> dict:
    out = io.StringIO()
    with redirect_stdout(out):
        finish(None, as_json=True, **kwargs)
    return json.loads(out.getvalue().strip().splitlines()[-1])


# --- B: retryable is decided by the outcome, never hard-coded -------------------------------------------------

@pytest.mark.parametrize("ok,state,retryable,ended", [
    (False, "unreachable", True, "unreachable"),
    (False, "busy", True, "busy"),
    (False, "retryable_failure", True, "retryable_failure"),
    (False, "not_found", False, "not_found"),
    (False, None, False, "permanent_failure"),
    (True, None, False, "completed"),
    (True, "no_work", False, "no_work"),
    (False, "made-up", False, "permanent_failure"),
])
def test_b_finish_derives_retryable_from_the_state(ok, state, retryable, ended):
    said = answer_of(ok=ok, line="x", data={"state": state} if state else {})
    assert said["retryable"] is retryable and said["state"] == ended


def test_b_an_explicit_state_wins_over_the_data():
    said = answer_of(ok=True, line="x", data={"state": "completed"}, state="busy")
    assert said["state"] == "busy" and said["retryable"] is True


# --- shared sites ---------------------------------------------------------------------------------------------

class Site:
    def __init__(self, tmp_path, name, carrier, clock):
        root = tmp_path / name
        root.mkdir()
        self.catalog, self.stores = catalog(root, name), Stores(root)
        self.agent, self.toast, self.nudge = FakeAgent(name), FakeToast(), Counter()
        self.courier = Courier(self.catalog, self.stores.boxes, carrier, clock)
        self.receiver = Receiver(self.catalog, self.stores.boxes, {"alert": AlertHandler(self.toast)}, self.nudge,
                                 clock, Log())
        carrier.receivers[name] = self.receiver


class LossyCarrier(LoopCarrier):
    """Delivers, then loses the reply `lose` times: what an SSH timeout after the far side's receive looks like."""
    def __init__(self, lose: int = 1) -> None:
        super().__init__()
        self.lose, self.carried = lose, []

    def carry(self, machine, envelope, timeout: int):
        self.carried.append(envelope.id)
        reply = super().carry(machine, envelope, timeout)
        if self.lose > 0:
            self.lose -= 1
            raise Undelivered(f"{machine.name}: timed out after {timeout}s")
        return reply


@pytest.fixture
def lossy(tmp_path):
    carrier, clock = LossyCarrier(), FakeClock()
    sites = {name: Site(tmp_path, name, carrier, clock) for name in ("BATI", "SQMC")}
    return carrier, sites


# --- D: a lost acknowledgement never becomes a second assignment ----------------------------------------------

def test_d_a_lost_reply_is_reconciled_by_carrying_the_same_envelope_again(lossy):
    carrier, sites = lossy
    bati, sqmc = sites["BATI"], sites["SQMC"]
    reply = bati.courier.send(bati.catalog.get("SQMC"), "alert", "disk full", {"title": "t"}, 30)
    assert len(carrier.carried) == 2 and carrier.carried[0] == carrier.carried[1]       # same id both times
    assert len(sqmc.toast.shown) == 1                                                    # handled once
    assert len(sqmc.stores.boxes.box("completed")) == 1
    assert reply.outcome is TaskStatus.SUCCEEDED and reply.context.get("filed_as") == carrier.carried[0]
    assert bati.stores.boxes.box("undelivered") == [] and len(bati.stores.boxes.box("sent")) == 1


def test_d_a_todo_whose_reply_was_lost_is_queued_once(lossy):
    carrier, sites = lossy
    bati, sqmc = sites["BATI"], sites["SQMC"]
    ok, line, data = TodoPoster(bati.catalog, bati.courier).post("SQMC", "rotate the logs", "operator")
    assert ok and len(sqmc.stores.boxes.box("new")) == 1 and sqmc.stores.boxes.box("new")[0].id == data["id"]


class MeanwhileCarrier(LossyCarrier):
    """Loses the first reply, then lets the far side move on before the second carry lands."""
    def __init__(self, meanwhile) -> None:
        super().__init__(lose=1)
        self.meanwhile = meanwhile

    def carry(self, machine, envelope, timeout: int):
        if len(self.carried) == 1:
            self.meanwhile()
        return super().carry(machine, envelope, timeout)


def todo_sites(tmp_path, meanwhile_for):
    clock = FakeClock()
    carrier = MeanwhileCarrier(lambda: meanwhile_for(sites["SQMC"]))
    sites = {name: Site(tmp_path, name, carrier, clock) for name in ("BATI", "SQMC")}
    return carrier, sites


def test_d_a_lost_todo_reply_counts_as_filed_once_when_already_running(tmp_path):
    carrier, sites = todo_sites(tmp_path, lambda sqmc: sqmc.stores.boxes.claim(sqmc.stores.boxes.box("new")[0].id))
    ok, line, data = TodoPoster(sites["BATI"].catalog, sites["BATI"].courier).post("SQMC", "rotate the logs", "operator")
    sqmc = sites["SQMC"].stores.boxes
    assert ok and data["already_filed"] and data["state"] == "running" and "not filed again" in line
    assert len(carrier.carried) == 2 and sqmc.box("new") == [] and len(sqmc.box("in_process")) == 1


def test_d_a_lost_todo_reply_counts_as_filed_once_when_already_done(tmp_path):
    def finish_it(sqmc):
        TodoWorker(sqmc.catalog, sqmc.stores.boxes, sqmc.agent, FakeLock(), Log(), ClaudeUsageLimit(),
                   FakeClock()).work()
    carrier, sites = todo_sites(tmp_path, finish_it)
    ok, line, data = TodoPoster(sites["BATI"].catalog, sites["BATI"].courier).post("SQMC", "rotate the logs", "operator")
    sqmc = sites["SQMC"]
    assert ok and data["already_filed"] and data["state"] == "completed" and "already done" in line
    assert len(sqmc.stores.boxes.box("completed")) == 1 and len(sqmc.agent.seen) == 1     # worked once


def test_d_an_unreachable_todo_target_is_retryable_not_permanent(tmp_path):
    carrier, clock = LoopCarrier(), FakeClock()
    sites = {name: Site(tmp_path, name, carrier, clock) for name in ("BATI", "SQMC")}
    carrier.down.add("SQMC")
    ok, line, data = TodoPoster(sites["BATI"].catalog, sites["BATI"].courier).post("SQMC", "x", "operator")
    assert not ok and data["state"] == "unreachable" and answer_of(ok=ok, line=line, data=data)["retryable"]


def test_d_a_machine_that_stays_down_is_still_undelivered_once(tmp_path):
    carrier, clock = LoopCarrier(), FakeClock()
    sites = {name: Site(tmp_path, name, carrier, clock) for name in ("BATI", "SQMC")}
    carrier.down.add("SQMC")
    with pytest.raises(Undelivered):
        sites["BATI"].courier.send(sites["BATI"].catalog.get("SQMC"), "alert", "x", {}, 30)
    assert len(sites["BATI"].stores.boxes.box("undelivered")) == 1


class CountingDown(LoopCarrier):
    def __init__(self, said: str) -> None:
        super().__init__()
        self.said, self.tries = said, 0

    def carry(self, machine, envelope, timeout: int):
        self.tries += 1
        raise Undelivered(f"{machine.name}: {self.said}")


@pytest.mark.parametrize("said,tries", [
    ("ssh: connect to host 100.1.2.3 port 2222: Connection timed out", 1),     # off: nothing can have arrived
    ("ssh: Could not resolve hostname x", 1),
    ("timed out after 1020s", 2),                                              # may have arrived: carry again
])
def test_d_a_machine_that_is_off_is_carried_once_one_that_may_have_received_twice(tmp_path, said, tries):
    carrier = CountingDown(said)
    site = Site(tmp_path, "BATI", carrier, FakeClock())
    with pytest.raises(Undelivered):
        site.courier.send(site.catalog.get("SQMC"), "alert", "x", {}, 30)
    assert carrier.tries == tries and len(site.stores.boxes.box("undelivered")) == 1


def test_d_a_helper_still_running_on_the_second_carry_is_working_not_failed(tmp_path):
    from machine_supervisor.adapters.agent import PeerRepairAgent
    from machine_supervisor.models import Incident, Policy

    class StillRunning:
        def send(self, to, task_type, text, context, timeout, priority=50, sender=None):
            asked = envelopes.request("supervisor-bati", "supervisor-sqmc", "help", text, {}, 20, FakeClock().now())
            reply = envelopes.reply_to(asked, "supervisor-sqmc", TaskStatus.RUNNING, "already received", None,
                                       FakeClock().now())
            return reply.model_copy(update={"context": {**reply.context, "filed_as": asked.id}})

    sqmc = catalog(tmp_path, "BATI").get("SQMC")
    incident = Incident(id="i1", machine="BATI", opened_at=FakeClock().now(), checks=[], failures=[])
    report = PeerRepairAgent(sqmc, StillRunning(), Policy()).attempt(incident, "helper")
    assert report.reached and report.error == "" and "still working" in report.diagnosis and not report.believes_fixed


def test_d_a_handoff_carried_again_while_queued_reads_as_queued_not_refused(lossy):
    _, sites = lossy
    sqmc = sites["SQMC"]
    asked = envelopes.request("supervisor-bati", "supervisor-sqmc", "todo", "x", {}, 50, FakeClock().now())
    first = sqmc.receiver.receive(asked.model_dump_json())
    again = sqmc.receiver.receive(asked.model_dump_json())
    assert first.outcome is again.outcome is TaskStatus.QUEUED and len(sqmc.stores.boxes.box("new")) == 1


# --- C: an unreachable machine is not a missing message --------------------------------------------------------

class Remote:
    def __init__(self, sites, down=()):
        self.sites, self.down = sites, set(down)

    def run(self, machine, script, args, stdin, timeout):
        if machine.name in self.down:
            return Ran(code=255, err="ssh: connect to host: Connection timed out")
        there = reader(self.sites[machine.name], self)
        ok, line, data = there.read(machine.name, args[args.index("--id") + 1])
        return Ran(code=0, out=json.dumps({"ok": ok, "line": line, "data": data}))


def reader(site, remote):
    return Mailboxes(site.catalog, site.stores.boxes, remote, FakeProbe(set()), site.stores.state, FakeLock(),
                     site.stores.outbox, FakeClock())


def test_c_not_found_and_unreachable_are_different_states(lossy):
    _, sites = lossy
    missing = "20261210T120000Z_ab12cd34_from_chatgpt-bridge"
    here = reader(sites["BATI"], Remote(sites))
    ok, _, data = here.read("BATI", missing)
    assert not ok and data["state"] == "not_found"
    ok, _, data = here.read("SQMC", missing)                        # relayed: the far side's state survives
    assert not ok and data["state"] == "not_found"
    ok, line, data = reader(sites["BATI"], Remote(sites, down={"SQMC"})).read("SQMC", missing)
    assert not ok and data["state"] == "unreachable" and "could not be reached" in line
    assert answer_of(ok=ok, line=line, data=data)["retryable"] is True


# --- F: busy, no work and done are three different answers -----------------------------------------------------

def test_f_the_todo_worker_says_busy_rather_than_nothing_done(lossy):
    _, sites = lossy
    sqmc = sites["SQMC"]
    lock = FakeLock()
    worker = TodoWorker(sqmc.catalog, sqmc.stores.boxes, sqmc.agent, lock, Log(), ClaudeUsageLimit(), FakeClock())
    assert worker.work() == [] and worker.state == "no_work"
    lock.taken.add("supervisor")
    assert worker.work() == [] and worker.state == "busy"
    lock.taken.clear()
    TodoPoster(sites["BATI"].catalog, sites["BATI"].courier).post("SQMC", "peek", "operator")
    assert len(worker.work()) == 1 and worker.state == "completed"


def test_f_the_collector_says_busy_rather_than_nothing_to_collect(tmp_path):
    lock = FakeLock()
    collector = Collector(catalog(tmp_path, "SQMC"), None, None, None, lock, Log())
    lock.taken.add("collect")
    assert collector.run() == [] and collector.state == "busy"


# --- E: two passes never work the same request at once ---------------------------------------------------------

class Source:
    def __init__(self, views):
        self.views = views

    def open_requests(self):
        return self.views


class Checker:
    def __init__(self):
        self.seen = []

    def check(self, found, quiet_hours):
        self.seen.append(found["request_id"])
        return AgentReport(machine="SQMC", role="followup", diagnosis="stopped", needs="EG decides")


def test_e_the_followup_passes_over_a_request_the_continuation_holds(tmp_path):
    views = [{"request_id": f"rq_{n}", "title": f"job {n}", "phase": "idle", "client": "chat",
              "last_progress_at": 100, "since_progress_seconds": 7200 + n, "deliverables": [],
              "child_tasks": [{"task_id": f"t_{n}", "agent": "codex", "state": "succeeded"}]} for n in (1, 2)]
    lock, checker = FakeLock(), Checker()
    lock.taken.add(request_lock("rq_1"))
    run = IdleFollowUp(Source(views), checker, FileFollowUpLedger(tmp_path / "f.json"), FakeMailer(), lock,
                       FakeClock(), Log())
    assert run.run().checked == ["rq_2"] and checker.seen == ["rq_2"]
    lock.taken.clear()
    assert run.run().checked == ["rq_1"]                             # taken up once the other pass let go


def test_e_request_lock_names_are_safe_file_names():
    assert request_lock("rq_ab12") == "request-rq_ab12" and "/" not in request_lock("../../etc/passwd")


# --- I: a notification is durable before it is recorded as mailed, and sent once -------------------------------

class Summaries:
    def __init__(self, views):
        self.views = views

    def summaries(self):
        return self.views


class CrashingMailer:
    def send(self, mail):
        raise KeyboardInterrupt("killed between the ledger and the send")


def esc(n, progress=100):
    return {"request_id": f"rq_{n}", "title": f"job {n}", "phase": "idle", "timer": "escalated",
            "last_progress_at": progress, "since_progress": "12 min", "next_action": "next"}


def test_i_a_crash_after_the_ledger_never_loses_the_mail(tmp_path):
    stores, ledger, source = Stores(tmp_path), FileEscalationLedger(tmp_path / "e.json"), Summaries([])
    noted = EscalationMail(source, ledger, FakeMailer(), FakeLock(), FakeClock(), Log(), stores.outbox)
    noted.run()                                                     # first run: the backlog is only noted
    source.views = [esc(1)]
    crashing = EscalationMail(source, ledger, CrashingMailer(), FakeLock(), FakeClock(), Log(), stores.outbox)
    with pytest.raises(KeyboardInterrupt):
        crashing.run()
    (key, held), = stores.outbox.pending()
    assert "rq_1" in held.body and held.notification_id.startswith("esc-")
    assert "rq_1" in ledger.load().mailed                           # recorded -- and still recoverable


def test_i_one_notification_is_held_and_sent_once_however_often_it_is_retried(tmp_path):
    stores = Stores(tmp_path)
    mail = Mail(subject="s", body="b", notification_id="esc-1")
    key = stores.outbox.hold(mail)
    assert stores.outbox.hold(mail) == key and len(stores.outbox.pending()) == 1
    stores.outbox.drop(key)                                          # sent
    stores.outbox.hold(mail)                                         # a late retry of the same notification
    assert stores.outbox.pending() == []


def test_i_a_sent_escalation_leaves_nothing_held(tmp_path):
    stores, ledger, source = Stores(tmp_path), FileEscalationLedger(tmp_path / "e.json"), Summaries([])
    mailer = FakeMailer()
    run = EscalationMail(source, ledger, ChainMailer([mailer], stores.outbox), FakeLock(), FakeClock(), Log(),
                         stores.outbox)
    run.run()
    source.views = [esc(2)]
    assert run.run().startswith("sent") and len(mailer.mails) == 1 and stores.outbox.pending() == []


def test_i_an_unsent_escalation_is_held_once_not_twice(tmp_path):
    stores, ledger, source = Stores(tmp_path), FileEscalationLedger(tmp_path / "e.json"), Summaries([])
    run = EscalationMail(source, ledger, ChainMailer([FakeMailer(sends=False)], stores.outbox), FakeLock(),
                         FakeClock(), Log(), stores.outbox)
    run.run()
    source.views = [esc(3)]
    assert run.run().startswith("held") and len(stores.outbox.pending()) == 1


def flush(outbox, mailer):
    """What adw_machine_mail.py --flush does, under the same lock."""
    for key, mail in outbox.pending():
        if mailer.send(mail).sent:
            outbox.drop(key)


def test_i_an_escalation_is_not_sent_while_a_flush_holds_the_mail_lock(tmp_path):
    stores, ledger, source, lock = Stores(tmp_path), FileEscalationLedger(tmp_path / "e.json"), Summaries([]), FakeLock()
    mailer = FakeMailer()
    run = EscalationMail(source, ledger, ChainMailer([mailer], stores.outbox), lock, FakeClock(), Log(), stores.outbox)
    run.run()
    source.views = [esc(4)]
    lock.taken.add("mail")                                           # a flush is sending right now
    assert run.run().startswith("held") and mailer.mails == [] and len(stores.outbox.pending()) == 1
    lock.taken.clear()
    flush(stores.outbox, mailer)                                     # that flush, or the next one, sends it
    flush(stores.outbox, mailer)
    assert len(mailer.mails) == 1 and stores.outbox.pending() == []


class FlushOnSave(FileEscalationLedger):
    """A flush that runs between the outbox hold and the direct send: the race the review found."""
    def __init__(self, path, outbox, mailer):
        super().__init__(path)
        self.outbox, self.mailer = outbox, mailer

    def save(self, ledger):
        super().save(ledger)
        flush(self.outbox, self.mailer)


def test_i_an_escalation_a_flush_already_sent_is_not_sent_again(tmp_path):
    stores, source, mailer = Stores(tmp_path), Summaries([]), FakeMailer()
    ledger = FlushOnSave(tmp_path / "e.json", stores.outbox, mailer)
    run = EscalationMail(source, ledger, ChainMailer([mailer], stores.outbox), FakeLock(), FakeClock(), Log(),
                         stores.outbox)
    run.run()
    source.views = [esc(5)]
    assert run.run() == "already sent by a flush" and len(mailer.mails) == 1 and stores.outbox.pending() == []
