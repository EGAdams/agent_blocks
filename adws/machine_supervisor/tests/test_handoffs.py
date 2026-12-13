"""The channel end to end, with three Receivers in one process joined by a carrier that skips SSH."""
import json

import pytest
from agent_comms.models import TaskStatus

from machine_supervisor import envelopes
from machine_supervisor.adapters.agent import PeerRepairAgent
from machine_supervisor.adapters.usage_limit import ClaudeUsageLimit
from machine_supervisor.adapters.mailer import ChainMailer, PeerMailer, QuotaAwareMailer
from machine_supervisor.errors import Refused, Undelivered
from machine_supervisor.models import AgentReport, Alert, Incident, Mail, MailReceipt
from machine_supervisor.operations.alerting import AllMachinesAlerter
from machine_supervisor.operations.courier import Courier
from machine_supervisor.operations.handlers import AlertHandler, AskHandler, HelpHandler, MailHandler
from machine_supervisor.operations.mailbox import Mailboxes
from machine_supervisor.operations.receive import Receiver
from machine_supervisor.operations.todo import RESUMES, TodoPoster, TodoWorker, interrupted_todos, queued_todos

from .fakes import (Counter, FakeAgent, FakeClock, FakeLock, FakeMailer, FakeProbe, FakeToast, Log, LoopCarrier,
                    Stores, catalog)


def test_mail_route_waits_for_its_quota_reset_without_blocking_fallback(tmp_path):
    class Limited:
        calls = 0

        def send(self, mail):
            self.calls += 1
            return MailReceipt(sent=False, via="SQMC gmail",
                               detail="You've hit your weekly limit · resets Nov 16, 3am (America/New_York)")

    clock, route = FakeClock(), Limited()
    pending = tmp_path / "SQMC"
    backup = FakeMailer(via="BATI gmail")
    mail = Mail(subject="check", body="body")
    for _ in range(2):
        limited = QuotaAwareMailer(route, pending, clock, "SQMC gmail")
        assert ChainMailer([limited, backup], Stores(tmp_path).outbox).send(mail).via == "BATI gmail"
    assert route.calls == 1
    clock.sleep(3 * 24 * 60 * 60)
    QuotaAwareMailer(route, pending, clock, "SQMC gmail").send(mail)
    assert route.calls == 2


class Site:
    def __init__(self, tmp_path, name, carrier, clock):
        root = tmp_path / name
        root.mkdir()
        self.catalog, self.stores = catalog(root, name), Stores(root)
        self.agent, self.toast, self.gmail, self.nudge = FakeAgent(name), FakeToast(), FakeMailer(via=f"{name} gmail"), Counter()
        self.courier = Courier(self.catalog, self.stores.boxes, carrier, clock)
        self.receiver = Receiver(self.catalog, self.stores.boxes, {
            "alert": AlertHandler(self.toast), "help": HelpHandler(self.agent, self.stores.incidents),
            "ask": AskHandler(self.agent), "mail": MailHandler(self.gmail)}, self.nudge, clock, Log())
        carrier.receivers[name] = self.receiver


@pytest.fixture
def sites(tmp_path):
    carrier, clock = LoopCarrier(), FakeClock()
    made = {name: Site(tmp_path, name, carrier, clock) for name in ("BATI", "SQMC", "R46")}
    made["carrier"] = carrier
    return made


def test_a_handoff_moves_outbox_to_sent_and_inbox_to_completed(sites):
    bati, sqmc = sites["BATI"], sites["SQMC"]
    reply = bati.courier.send(sqmc.catalog.me(), "alert", "body", {"title": "T", "message": "body"}, 30)
    assert reply.outcome is TaskStatus.SUCCEEDED and sqmc.toast.shown[0].title == "T"
    assert len(bati.stores.boxes.box("sent")) == 1 and bati.stores.boxes.box("outbox") == []
    assert [e.task_type for e in sqmc.stores.boxes.box("completed")] == ["alert"]
    assert [e.kind.value for e in bati.stores.boxes.box("completed")] == ["reply"]


def test_an_unreachable_machine_is_undelivered_and_filed_as_such(sites):
    sites["carrier"].down.add("R46")
    bati = sites["BATI"]
    with pytest.raises(Undelivered):
        bati.courier.send(bati.catalog.get("R46"), "alert", "x", {}, 30)
    assert len(bati.stores.boxes.box("undelivered")) == 1


def test_the_same_handoff_twice_is_handled_once_and_answered_with_where_it_is(sites):
    """Was: refused. A refusal read as "undelivered" on the sending side, which then sent the work again under a
    new id (defect D, 2026-12-10). The invariant is unchanged and now checked directly: handled exactly once."""
    bati, sqmc = sites["BATI"], sites["SQMC"]
    asked = envelopes.request("supervisor-bati", "supervisor-sqmc", "alert", "x", {}, 50, FakeClock().now())
    first = sqmc.receiver.receive(asked.model_dump_json())
    again = sqmc.receiver.receive(asked.model_dump_json())
    assert len(sqmc.toast.shown) == 1
    assert [e.id for e in sqmc.stores.boxes.box("completed")] == [asked.id] and sqmc.stores.boxes.box("new") == []
    assert again.correlation_id == asked.id and again.context["filed_as"] == asked.id
    assert again.outcome is first.outcome is TaskStatus.SUCCEEDED


def test_only_another_supervisor_may_ask_for_help_alerts_or_mail(sites):
    sqmc = sites["SQMC"]
    for kind in ("alert", "help", "ask", "mail"):
        asked = envelopes.request("chatgpt-bridge", "supervisor-sqmc", kind, "x", {}, 50, FakeClock().now())
        reply = sqmc.receiver.receive(asked.model_dump_json())
        assert reply.outcome is TaskStatus.FAILED and "only from another machine" in reply.error
    assert sqmc.toast.shown == [] and sqmc.gmail.mails == [] and sqmc.agent.seen == []


def test_garbage_and_mail_for_somebody_else_are_refused(sites):
    with pytest.raises(Refused):
        sites["SQMC"].receiver.receive("rm -rf /")
    asked = envelopes.request("supervisor-bati", "supervisor-r46", "alert", "x", {}, 50, FakeClock().now())
    with pytest.raises(Refused):
        sites["SQMC"].receiver.receive(asked.model_dump_json())


def test_help_wakes_the_peer_agent_and_its_report_comes_back(sites, tmp_path):
    bati, sqmc = sites["BATI"], sites["SQMC"]
    me = bati.catalog.me()
    incident = Incident(id="20261114T120000Z-bati-abc123", machine="BATI", opened_at=FakeClock().now(),
                        checks=me.checks[:1], failures=[FakeProbe({"web"}).look(me.checks[0])])
    report = PeerRepairAgent(sqmc.catalog.me(), bati.courier, bati.catalog.policy()).attempt(incident, "helper")
    assert report.machine == "SQMC" and report.role == "helper" and report.reached
    assert sqmc.stores.incidents.get(incident.id).machine == "BATI"       # saved so a question can carry it
    sites["carrier"].down.add("SQMC")
    gone = PeerRepairAgent(sqmc.catalog.me(), bati.courier, bati.catalog.policy()).attempt(incident, "helper")
    assert not gone.reached and "refused" in gone.error


def test_a_question_is_answered_in_the_same_call(sites):
    bati, sqmc = sites["BATI"], sites["SQMC"]
    reply = bati.courier.send(sqmc.catalog.me(), "ask", "is it up?", {}, 30)
    assert reply.result == "SQMC says 42" and sqmc.agent.seen == [("supervisor-bati", "is it up?", None)]


def test_alert_reaches_every_machine_and_says_which_it_missed(sites):
    bati = sites["BATI"]
    sites["carrier"].down.add("R46")
    lines = AllMachinesAlerter(bati.catalog, bati.toast, bati.courier).alert(Alert(title="T", message="M"))
    assert lines[0] == "BATI: shown" and lines[1] == "SQMC: shown" and "R46: NOT shown" in lines[2]


def test_mail_falls_to_a_peer_then_is_held(sites):
    bati = sites["BATI"]
    bati.gmail.sends = False
    chain = ChainMailer([bati.gmail, *[PeerMailer(p, bati.courier, bati.catalog.policy()) for p in bati.catalog.peers()]],
                        bati.stores.outbox)
    assert chain.send(Mail(subject="S", body="B")).via == "SQMC gmail" and sites["SQMC"].gmail.mails[0].subject == "S"
    sites["SQMC"].gmail.sends = sites["R46"].gmail.sends = False
    held = chain.send(Mail(subject="S2", body="B"))
    assert not held.sent and held.via == "outbox" and bati.stores.outbox.pending()[0][1].subject == "S2"


def test_a_todo_is_queued_then_worked_and_readable_from_another_machine(sites):
    bati, sqmc = sites["BATI"], sites["SQMC"]
    ok, line, data = TodoPoster(bati.catalog, bati.courier).post("SQMC", "check the scanner", "chatgpt-bridge", "task-1")
    assert ok and data["machine"] == "SQMC" and sqmc.nudge.nudges == 1 and queued_todos(sqmc.stores.boxes) == 1
    assert sqmc.agent.seen == []                                           # nothing ran yet
    lines = TodoWorker(sqmc.catalog, sqmc.stores.boxes, sqmc.agent, FakeLock(), Log(), ClaudeUsageLimit(), FakeClock()).work()
    assert "done" in lines[0] and queued_todos(sqmc.stores.boxes) == 0
    box, done = sqmc.stores.boxes.find(data["id"])
    assert box == "completed" and "did: check the scanner" in done.result and done.sender == "chatgpt-bridge"


def test_an_out_of_scope_todo_is_failed_and_keeps_the_report(sites):
    bati, sqmc = sites["BATI"], sites["SQMC"]
    _, _, data = TodoPoster(bati.catalog, bati.courier).post("SQMC", "run release tests", "operator")
    sqmc.agent.work = lambda todo: AgentReport(
        machine="SQMC", role="todo", diagnosis="Machine healthy; release work is outside my scope.",
        needs="Release engineer must run the tests."
    )
    assert "failed" in _worker(sqmc).work()[0]
    box, envelope = sqmc.stores.boxes.find(data["id"])
    assert box == "failed"
    assert envelope.error == "Release engineer must run the tests."
    assert "Machine healthy" in envelope.result


def test_status_counts_claimed_and_deferred_todos_separately(sites):
    bati, sqmc = sites["BATI"], sites["SQMC"]
    poster = TodoPoster(bati.catalog, bati.courier)
    _, _, claimed = poster.post("SQMC", "claimed", "operator")
    _interrupted(sqmc, claimed)
    _, _, delayed = poster.post("SQMC", "usage limited", "operator")
    todo = sqmc.stores.boxes.claim(delayed["id"])
    sqmc.stores.boxes.release(todo.model_copy(update={"context": {"not_before": "2126-01-01T00:00:00Z"}}))
    ok, summary, state = boxes_for(sqmc, Remote(sites)).status("SQMC")
    assert ok and "1 todo(s) in process, 0 ready of 1 queued" in summary
    assert (state["todos_in_process"], state["ready_todos"], state["queued_todos"]) == (1, 0, 1)


def test_a_completed_todo_runs_its_declared_check_separately(sites):
    bati, sqmc = sites["BATI"], sites["SQMC"]
    poster = TodoPoster(bati.catalog, bati.courier)
    assert not poster.post("SQMC", "inspect", "operator", acceptance_check="unconfigured")[0]
    check = sqmc.catalog.me().checks[0].name
    ok, _, data = poster.post("SQMC", "inspect", "operator", acceptance_check=check)
    assert ok
    reader = boxes_for(sqmc, Remote(sites))
    assert "acceptance" not in reader.read("SQMC", data["id"])[2]
    _worker(sqmc).work()
    failed_reader = Mailboxes(sqmc.catalog, sqmc.stores.boxes, Remote(sites), FakeProbe({check}),
                              sqmc.stores.state, FakeLock(), sqmc.stores.outbox, FakeClock())
    assert failed_reader.read("SQMC", data["id"])[2]["acceptance"] == {"check": check, "ok": False, "detail": "down"}
    passed_reader = Mailboxes(sqmc.catalog, sqmc.stores.boxes, Remote(sites), FakeProbe(),
                              sqmc.stores.state, FakeLock(), sqmc.stores.outbox, FakeClock())
    assert passed_reader.read("SQMC", data["id"])[2]["acceptance"] == {"check": check, "ok": True, "detail": "up"}


def test_the_same_bridge_task_is_filed_once_and_the_resend_names_the_first(sites):
    # 2026-11-27: a Bridge task handed out again (lease lost, or resent) must not give the supervisor the work twice.
    bati, sqmc = sites["BATI"], sites["SQMC"]
    poster = TodoPoster(bati.catalog, bati.courier)
    ok, _, first = poster.post("SQMC", "check the scanner", "chatgpt-bridge", "t_1")
    ok2, line, again = poster.post("SQMC", "check the scanner", "chatgpt-bridge", "t_1")
    assert ok and ok2 and again["id"] == first["id"] and again["already_filed"] and "not filed again" in line
    assert queued_todos(sqmc.stores.boxes) == 1 and sqmc.nudge.nudges == 1
    _worker(sqmc).work()
    ok3, _, late = poster.post("SQMC", "check the scanner", "chatgpt-bridge", "t_1")    # even after it finished
    assert ok3 and late["id"] == first["id"] and sqmc.agent.seen == [(first["id"], "todo")]
    assert queued_todos(sqmc.stores.boxes) == 0
    # another Bridge task, another sender, or no Bridge task at all is new work
    assert poster.post("SQMC", "check the scanner", "chatgpt-bridge", "t_2")[2]["id"] != first["id"]
    assert poster.post("SQMC", "check the scanner", "toyota-bridge", "t_1")[2]["id"] != first["id"]
    assert poster.post("SQMC", "x", "operator")[2]["id"] != poster.post("SQMC", "x", "operator")[2]["id"]
    assert queued_todos(sqmc.stores.boxes) == 4


def test_concurrent_delivery_with_different_envelope_ids_admits_one_todo(sites):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    sqmc = sites["SQMC"]
    pair = Barrier(2)

    def deliver(_):
        asked = envelopes.request("chatgpt-bridge", "supervisor-sqmc", "todo", "check disk",
                                  {"bridge_task": "t_once"}, 50, FakeClock().now())
        pair.wait()
        return sqmc.receiver.receive(asked.model_dump_json())

    with ThreadPoolExecutor(2) as pool:
        replies = list(pool.map(deliver, range(2)))
    assert len({r.context.get("filed_as", r.correlation_id) for r in replies}) == 1
    assert queued_todos(sqmc.stores.boxes) == sqmc.nudge.nudges == 1


def test_a_todo_from_a_stranger_is_refused_and_never_worked(sites):
    bati, sqmc = sites["BATI"], sites["SQMC"]
    ok, line, _ = TodoPoster(bati.catalog, bati.courier).post("SQMC", "do a thing", "mallory")
    assert not ok and "may not give" in line and queued_todos(sqmc.stores.boxes) == 0
    assert TodoPoster(bati.catalog, bati.courier).post("MARS", "x", "operator")[0] is False


def test_a_busy_supervisor_leaves_todos_queued(sites):
    bati, sqmc = sites["BATI"], sites["SQMC"]
    TodoPoster(bati.catalog, bati.courier).post("SQMC", "later", "operator")
    lock = FakeLock()
    lock.taken.add("supervisor")
    assert TodoWorker(sqmc.catalog, sqmc.stores.boxes, sqmc.agent, lock, Log(), ClaudeUsageLimit(), FakeClock()).work() == []
    assert queued_todos(sqmc.stores.boxes) == 1


def _interrupted(sqmc, data):
    """What a todo worker killed mid-run leaves behind: the envelope in in_process, nobody holding the lock."""
    assert sqmc.stores.boxes.claim(data["id"]) is not None
    assert interrupted_todos(sqmc.stores.boxes) == 1 and queued_todos(sqmc.stores.boxes) == 0


def _worker(sqmc):
    return TodoWorker(sqmc.catalog, sqmc.stores.boxes, sqmc.agent, FakeLock(), Log(), ClaudeUsageLimit(), FakeClock())


def test_an_interrupted_todo_is_resumed_once_and_finished_not_failed(sites):
    # 2026-11-27: an orphan in in_process used to be failed outright ("the worker stopped before finishing").
    bati, sqmc = sites["BATI"], sites["SQMC"]
    ok, _, data = TodoPoster(bati.catalog, bati.courier).post("SQMC", "check the scanner", "chatgpt-bridge", "task-1", resume_safe=True)
    _interrupted(sqmc, data)
    lines = _worker(sqmc).work()
    assert "interrupted; back in the queue to resume (1 of 1)" in lines[0] and "done" in lines[1]
    assert sqmc.agent.seen == [(data["id"], "todo")]                       # worked exactly once after the resume
    box, done = sqmc.stores.boxes.find(data["id"])
    assert box == "completed" and done.context[RESUMES] == 1 and "interrupted_at" in done.context
    assert interrupted_todos(sqmc.stores.boxes) == 0 and queued_todos(sqmc.stores.boxes) == 0


def test_a_todo_interrupted_again_after_its_resume_fails_and_is_not_tried_forever(sites):
    bati, sqmc = sites["BATI"], sites["SQMC"]
    _, _, data = TodoPoster(bati.catalog, bati.courier).post("SQMC", "read-only check", "chatgpt-bridge", resume_safe=True)
    _interrupted(sqmc, data)
    sqmc.agent.work = lambda envelope: (_ for _ in ()).throw(SystemExit("killed"))   # the worker dies again
    with pytest.raises(SystemExit):
        _worker(sqmc).work()
    assert interrupted_todos(sqmc.stores.boxes) == 1
    lines = _worker(sqmc).work()
    assert "failed (the worker stopped again after 1 resume" in lines[0] and len(lines) == 1
    box, failed = sqmc.stores.boxes.find(data["id"])
    assert box == "failed" and "again after 1 resume" in failed.error


def test_crash_before_recording_the_claim_restores_queued_work(sites):
    bati, sqmc = sites["BATI"], sites["SQMC"]
    _, _, data = TodoPoster(bati.catalog, bati.courier).post("SQMC", "not started", "operator")
    folder = sqmc.stores.boxes._root / "inbox"
    pending = folder / "in_process"
    pending.mkdir()
    queued = next((folder / "new").glob("*.json"))
    queued.rename(pending / queued.name)
    assert "done" in _worker(sqmc).work()[0]
    assert sqmc.stores.boxes.find(data["id"])[0] == "completed"
    assert sqmc.agent.seen == [(data["id"], "todo")]


def test_crash_after_terminal_write_does_not_replay_the_old_running_file(sites):
    bati, sqmc = sites["BATI"], sites["SQMC"]
    _, _, data = TodoPoster(bati.catalog, bati.courier).post("SQMC", "done", "operator", resume_safe=True)
    folder = sqmc.stores.boxes._root / "inbox"
    claimed = sqmc.stores.boxes.claim(data["id"])
    source = next((folder / "in_process").glob("*.json"))
    raw = source.read_text()
    sqmc.stores.boxes.settle(claimed.model_copy(update={"result": "done"}), ok=True)
    source.write_text(raw)
    assert _worker(sqmc).work() == []
    assert sqmc.agent.seen == [] and not source.exists()
    assert sqmc.stores.boxes.find(data["id"])[0] == "completed"


def test_crash_after_writing_a_manual_requeue_keeps_the_new_attempt(sites):
    bati, sqmc = sites["BATI"], sites["SQMC"]
    _, _, data = TodoPoster(bati.catalog, bati.courier).post("SQMC", "safe", "operator", resume_safe=True)
    boxes = sqmc.stores.boxes
    claimed = boxes.claim(data["id"])
    boxes.settle(claimed.model_copy(update={"error": "quota"}), ok=False)
    failed = next((boxes._root / "inbox" / "failed").glob("*.json"))
    raw = failed.read_text()
    assert boxes.requeue(data["id"], "quota reset") is not None
    failed.write_text(raw)
    assert boxes.claim(data["id"]) is not None
    boxes.recover_inbox()
    assert boxes.find(data["id"])[0] == "in_process"
    assert not failed.exists()


def test_an_interrupted_todo_with_unspecified_retry_safety_is_not_run_again(sites):
    bati, sqmc = sites["BATI"], sites["SQMC"]
    _, _, data = TodoPoster(bati.catalog, bati.courier).post("SQMC", "might have external effects", "operator")
    _interrupted(sqmc, data)
    assert "reconcile possible effects" in _worker(sqmc).work()[0]
    assert sqmc.stores.boxes.find(data["id"])[0] == "failed"
    assert sqmc.agent.seen == []


def test_a_resumed_todos_brief_says_check_what_the_first_attempt_did(tmp_path):
    from machine_supervisor.adapters.briefs import FileBriefWriter
    from .fakes import catalog
    from pathlib import Path
    briefs = FileBriefWriter(catalog(tmp_path, "SQMC"), Path(envelopes.__file__).parent / "prompts")
    todo = envelopes.request("chatgpt-bridge", "supervisor-sqmc", "todo", "look at X", {}, 50, FakeClock().now())
    assert "interrupted" not in briefs.todo(todo) and "$" not in briefs.todo(todo)
    resumed = briefs.todo(todo.model_copy(update={"context": {RESUMES: 1, "interrupted_at": "2026-11-27T15:00:00Z"}}))
    assert "previous attempt at this todo was interrupted" in resumed and "do not repeat a change" in resumed
    assert "2026-11-27T15:00:00Z" in resumed and "$" not in resumed


class Remote:
    """IRemoteAdw that answers as the other machine's adw_machine_mailbox.py would."""
    def __init__(self, sites):
        self.sites, self.calls = sites, []

    def run(self, machine, script, args, stdin, timeout):
        from machine_supervisor.models import Ran
        self.calls.append((machine.name, script, args))
        if machine.name in self.sites["carrier"].down:
            return Ran(code=255, err="ssh: connect to host: Connection refused")
        there = boxes_for(self.sites[machine.name], self)
        ok, line, data = (there.mailbox(machine.name, args[args.index("--box") + 1]) if args[0] == "mailbox"
                          else there.status(machine.name))
        return Ran(code=0, out="adw noise\n" + json.dumps({"ok": ok, "line": line, "data": data}))


def boxes_for(site, remote):
    return Mailboxes(site.catalog, site.stores.boxes, remote, FakeProbe({"unit"}), site.stores.state, FakeLock(),
                     site.stores.outbox, FakeClock())


def test_the_mailbox_reader_reads_here_and_relays_from_there(sites):
    bati, sqmc = sites["BATI"], sites["SQMC"]
    TodoPoster(bati.catalog, bati.courier).post("SQMC", "peek", "operator")
    remote = Remote(sites)
    reader = boxes_for(bati, remote)
    assert reader.machines()[2]["machines"][0]["here"] is True
    ok, line, data = reader.mailbox("SQMC", "new")
    assert ok and data["messages"][0]["text"] == "peek" and remote.calls[0][:2] == ("SQMC", "adw_machine_mailbox.py")
    ok, line, data = reader.status("BATI")
    assert ok and data["failing"] == ["unit"] and "1/2 checks passing" in line
    assert reader.mailbox("BATI")[2]["counts"]["sent"] == 1
    assert reader.mailbox("BATI", "../etc")[0] is False and reader.read("BATI", "../../x")[0] is False
    sites["carrier"].down.add("R46")
    ok, line, _ = reader.status("R46")
    assert not ok and "may be switched off" in line
    with pytest.raises(KeyError):
        reader.status("MARS")


def test_a_retried_message_to_an_unreachable_machine_keeps_one_failed_record(sites):
    sites["carrier"].down.add("R46")
    bati = sites["BATI"]
    r46 = bati.catalog.get("R46")
    for _ in range(3):
        with pytest.raises(Undelivered):
            bati.courier.send(r46, "mail", "S", {"subject": "S", "body": "B"}, 30)
    (held,) = bati.stores.boxes.box("undelivered")
    assert held.context["undelivered_times"] == 3 and held.context["last_undelivered_id"] != held.id
    assert bati.stores.boxes.box("outbox") == []
    for context in ({"subject": "S2", "body": "B"}, {"subject": "S", "body": "other"}):    # a different message
        with pytest.raises(Undelivered):
            bati.courier.send(r46, "mail", "S", context, 30)
    assert len(bati.stores.boxes.box("undelivered")) == 3
