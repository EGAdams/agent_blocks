"""SQMC collects from DAD: DAD has no route out, so nothing here ever carries from DAD."""
import copy
import json

import pytest
from agent_comms.models import TaskStatus

from machine_supervisor import envelopes
from machine_supervisor.adapters.carrier import RelayedCarrier
from machine_supervisor.operations.relay import Relay
from machine_supervisor.adapters.catalog import JsonMachineCatalog
from machine_supervisor.adapters.collection import (CollectedCarrier, FileOutgoingBox, HeldResults)
from machine_supervisor.adapters.usage_limit import ClaudeUsageLimit
from machine_supervisor.errors import Refused, Undelivered
from machine_supervisor.operations.collect import Collector, file_reply
from machine_supervisor.operations.courier import Courier
from machine_supervisor.operations.handlers import EchoHandler
from machine_supervisor.operations.receive import Receiver
from machine_supervisor.operations.todo import TodoPoster, TodoWorker

from .fakes import TABLE, Counter, FakeAgent, FakeClock, FakeLock, Log, LoopCarrier, Stores


class Point:
    """ICollectionPoint over DAD's own box and mailboxes, in this process."""
    def __init__(self, dad) -> None:
        self.dad, self.up = dad, True

    def _there(self):
        if not self.up:
            raise Undelivered("DAD: off")
        return self.dad

    def waiting(self, machine):
        return [e.model_dump_json() for e in self._there().outgoing.waiting()]

    def deliver(self, machine, reply):
        file_reply(self._there().stores.boxes, "supervisor-sqmc", reply)

    def done(self, machine, envelope_id, taken):
        self._there().outgoing.done(envelope_id, taken)


class Site:
    def __init__(self, tmp, name, carrier, clock):
        table = copy.deepcopy(TABLE)
        table["machines"].append({"name": "DAD", "hostname": "host-dad", "ssh": {"host": "10.0.0.9"}, "python": "/py",
                                  "repo": "/repo", "claude": "/claude", "collected_by": "SQMC", "always_on": False,
                                  "relay_from": ["BATI"]})
        root = tmp / name
        root.mkdir()
        (root / "machines.json").write_text(json.dumps(table))
        self.catalog, self.stores = JsonMachineCatalog(root / "machines.json", name), Stores(root)
        me = self.catalog.me()
        self.outgoing = FileOutgoingBox(root / "handoffs")
        out = CollectedCarrier(RelayedCarrier(carrier, self.catalog), me, self.outgoing, clock)
        self.courier = Courier(self.catalog, self.stores.boxes, out, clock)
        self.receiver = Receiver(self.catalog, self.stores.boxes, {"echo": EchoHandler(me.hostname, me.agent, clock)},
                                 Counter(), clock, Log(), Relay(self.catalog, self.stores.boxes, out, clock, Log()))
        self.agent = FakeAgent(name)
        self.worker = TodoWorker(self.catalog, self.stores.boxes, self.agent, FakeLock(), Log(), ClaudeUsageLimit(),
                                 clock, HeldResults(me, self.outgoing, clock) if me.collected_by else None)
        carrier.receivers[name] = self.receiver


@pytest.fixture
def two(tmp_path):
    carrier, clock = LoopCarrier(), FakeClock()
    sqmc, dad = Site(tmp_path, "SQMC", carrier, clock), Site(tmp_path, "DAD", carrier, clock)
    point = Point(dad)
    return sqmc, dad, point, Collector(sqmc.catalog, point, sqmc.stores.boxes, sqmc.receiver, FakeLock(), Log()), clock


def replies(site):
    return [e for e in site.stores.boxes.box("completed") if e.kind.value == "reply" and e.performer != site.catalog.me().agent]


def test_a_todo_result_comes_back_into_the_senders_mailbox_once(two):
    sqmc, dad, _, collector, _ = two
    ok, _, data = TodoPoster(sqmc.catalog, sqmc.courier).post("DAD", "look", "operator")
    assert ok
    dad.worker.work()
    assert "filed" in collector.run("adw1")[0] and collector.run("adw2") == []
    result = [e for e in sqmc.stores.boxes.box("completed") if e.correlation_id == data["id"] and "did: look" in (e.result or "")]
    assert len(result) == 1 and result[0].recipient == "operator" and dad.outgoing.waiting() == []


def test_dads_echo_is_answered_and_the_answer_reaches_dad(two):
    sqmc, dad, _, collector, _ = two
    held = dad.courier.send(dad.catalog.get("SQMC"), "echo", "hi", {"correlation": "c-1"}, 30)
    assert held.outcome is TaskStatus.QUEUED and "held" in held.result
    assert "delivered" in collector.run("adw9")[0]
    answer = [json.loads(e.result) for e in dad.stores.boxes.box("completed") if (e.result or "").startswith("{")]
    assert answer[0]["correlation"] == "c-1" and answer[0]["hostname"] == "host-sqmc" and answer[0]["adw_id"] == "adw9"


def test_a_todo_or_anything_else_from_a_collected_machine_is_refused_and_not_retried(two):
    sqmc, dad, _, collector, _ = two
    dad.courier.send(dad.catalog.get("SQMC"), "todo", "run this on SQMC", {}, 30)
    assert "refused" in collector.run()[0] and collector.run() == []
    assert sqmc.stores.boxes.box("new") == [] and sqmc.agent.seen == []


def test_a_reply_to_something_never_sent_is_refused(two):
    sqmc, dad, _, collector, clock = two
    asked = envelopes.request("operator", "supervisor-dad", "todo", "x", {}, 50, clock.now())
    dad.outgoing.hold(envelopes.reply_to(asked, "supervisor-dad", TaskStatus.SUCCEEDED, "made up", None, clock.now()))
    assert "answers nothing" in collector.run()[0]
    assert sqmc.stores.boxes.box("completed") == []


def test_a_machine_that_is_off_keeps_its_mail_until_it_is_back(two):
    sqmc, dad, point, collector, _ = two
    dad.courier.send(dad.catalog.get("SQMC"), "echo", "hi", {}, 30)
    point.up = False
    assert "not reached" in collector.run()[0] and len(dad.outgoing.waiting()) == 1
    point.up = True
    assert "delivered" in collector.run()[0]


def test_only_a_collected_machine_or_a_peer_may_ask_for_an_echo(two):
    sqmc, _, _, _, clock = two
    asked = envelopes.request("chatgpt-bridge", "supervisor-sqmc", "echo", "x", {}, 50, clock.now())
    reply = sqmc.receiver.receive(asked.model_dump_json())
    assert reply.outcome is TaskStatus.FAILED


class ThreePoint(Point):
    """Point that also delivers a passed-on answer to the supervisor that asked."""
    def __init__(self, dad, bati) -> None:
        super().__init__(dad)
        self.bati, self.bati_up = bati, True

    def deliver(self, machine, reply):
        if machine.name != "BATI":
            return super().deliver(machine, reply)
        if not self.bati_up:
            raise Undelivered("BATI: off")
        file_reply(self.bati.stores.boxes, "supervisor-dad", reply)


@pytest.fixture
def three(tmp_path):
    carrier, clock = LoopCarrier(), FakeClock()
    sqmc, dad, bati = (Site(tmp_path, name, carrier, clock) for name in ("SQMC", "DAD", "BATI"))
    point = ThreePoint(dad, bati)
    return sqmc, dad, bati, point, Collector(sqmc.catalog, point, sqmc.stores.boxes, sqmc.receiver, FakeLock(), Log())


def give(bati, task_type="todo"):
    return bati.courier.send(bati.catalog.get("DAD"), task_type, "look", {}, 60)


def results(bati):
    return [e for e in bati.stores.boxes.box("completed") if "did: look" in (e.result or "")]


def test_batis_todo_is_passed_to_dad_and_the_result_comes_back_to_bati(three):
    sqmc, dad, bati, _, collector = three
    queued = give(bati)
    assert queued.outcome is TaskStatus.QUEUED and queued.sender == "supervisor-dad"
    dad.worker.work()
    assert "delivered to BATI" in collector.run()[0] and collector.run() == []
    assert len(results(bati)) == 1 and results(bati)[0].correlation_id == queued.correlation_id
    assert dad.agent.seen == [(queued.correlation_id, "todo")] and sqmc.agent.seen == []


def test_a_result_waits_while_bati_is_off_and_arrives_once(three):
    _, dad, bati, point, collector = three
    give(bati)
    dad.worker.work()
    point.bati_up = False
    assert "kept for the next pass" in collector.run()[0] and len(dad.outgoing.waiting()) == 1
    point.bati_up = True
    assert "delivered to BATI" in collector.run()[0] and len(results(bati)) == 1


def test_the_same_envelope_is_never_passed_on_twice(three):
    sqmc, dad, bati, _, _ = three
    asked = envelopes.request("supervisor-bati", "supervisor-dad", "todo", "look", {}, 50, FakeClock().now())
    sqmc.receiver.receive(asked.model_dump_json())
    again = sqmc.receiver.receive(asked.model_dump_json())
    assert "already passed on" in again.result and len(dad.stores.boxes.box("new")) == 1


@pytest.mark.parametrize("sender, task_type", [("supervisor-r46", "todo"), ("operator", "todo"),
                                               ("supervisor-bati", "ask"), ("supervisor-bati", "help")])
def test_nothing_else_is_passed_on(three, sender, task_type):
    sqmc, dad, _, _, _ = three
    asked = envelopes.request(sender, "supervisor-dad", task_type, "x", {}, 50, FakeClock().now())
    with pytest.raises(Refused):
        sqmc.receiver.receive(asked.model_dump_json())
    assert dad.stores.boxes.box("new") == []


def test_dad_cannot_use_the_relay_to_reach_bati(three):
    sqmc, dad, bati, _, collector = three
    dad.courier.send(dad.catalog.get("SQMC"), "todo", "run this", {}, 30)
    assert "refused" in collector.run()[0]
    assert bati.stores.boxes.box("new") == [] and sqmc.stores.boxes.box("new") == []


def test_dad_off_tells_bati_so(three):
    sqmc, _, bati, _, _ = three
    sqmc.receiver._relay._carrier._inner._inner.down.add("DAD")
    reply = give(bati)
    assert reply.outcome is TaskStatus.FAILED and "could not reach DAD" in reply.error
