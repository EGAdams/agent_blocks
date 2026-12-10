"""Collecting from a machine that cannot reach us, and handing it its answers.

The collected machine runs an unrestricted agent, so what is taken from it is narrow and enforced here:
a reply only to a handoff this machine sent to it (or passed on to it, see relay.py: that reply is then delivered
to the supervisor that asked), and a request only of a type in ACCEPTED, which are
handled by plain code. Nothing it says can wake an agent here.
"""
from __future__ import annotations

from agent_comms.models import Envelope, MessageKind

from .. import envelopes
from ..errors import Refused, Undelivered
from ..interfaces import ICollectionPoint, IHandoffBoxes, ILock, IMachineCatalog, IRunLog
from ..models import Machine
from ..outcomes import BUSY, COMPLETED, NO_WORK

ACCEPTED = ("echo",)
LOCK = "collect"


def file_reply(boxes: IHandoffBoxes, sender: str, reply: Envelope) -> str:
    """File one reply from `sender` into the inbox. It must answer a handoff we sent there; raises Refused."""
    asked = boxes.find(reply.correlation_id or "")
    if reply.kind is not MessageKind.REPLY or reply.sender != sender or not envelopes.ID_PATTERN.match(reply.id):
        raise Refused(f"not a reply from {sender}")
    if asked is None or asked[0] != "sent" or asked[1].recipient != sender:
        raise Refused(f"reply {reply.id} answers nothing sent to {sender}")
    if boxes.find(reply.id) is not None:
        return f"reply {reply.id} already filed"
    boxes.receive(reply.model_copy(update={"recipient": asked[1].sender}))
    claimed = boxes.claim(reply.id)
    if claimed is not None:
        boxes.settle(claimed, ok=True)
    return f"reply {reply.id} to {reply.correlation_id} filed"


class Collector:
    def __init__(self, catalog: IMachineCatalog, point: ICollectionPoint, boxes: IHandoffBoxes, receiver,
                 lock: ILock, log: IRunLog) -> None:
        self._catalog, self._point, self._boxes, self._receiver = catalog, point, boxes, receiver
        self._lock, self._log = lock, log
        self.state = NO_WORK                     # what the last `run` ended in (outcomes.STATES)

    def run(self, adw_id: str = "") -> list[str]:
        """One line per envelope handled, or per machine that did not answer."""
        with self._lock.hold(LOCK) as mine:
            if not mine:
                self.state = BUSY
                return []
            lines = []
            for machine in self._catalog.collected():
                try:
                    for raw in self._point.waiting(machine):
                        try:
                            lines.append(f"collect {machine.name}: {self._one(machine, raw, adw_id)}")
                        except Undelivered as error:      # one answer that cannot go on must not hold up the rest
                            lines.append(f"collect {machine.name}: kept for the next pass ({error})")
                except Undelivered as error:
                    lines.append(f"collect {machine.name}: not reached ({error})")
            for line in lines:
                self._log.line(line)
            self.state = COMPLETED if lines else NO_WORK
            return lines

    def _one(self, machine: Machine, raw: str, adw_id: str) -> str:
        try:
            item = Envelope.model_validate_json(raw)
        except ValueError:
            return "skipped something that is not a handoff"
        try:
            if item.kind is MessageKind.REPLY:
                said = file_reply(self._boxes, machine.agent, item) + self._onward(machine, item)
            else:
                said = self._request(machine, item, adw_id)
        except Refused as error:
            self._point.done(machine, item.id, taken=False)
            return f"refused: {error}"
        self._point.done(machine, item.id, taken=True)
        return said

    def _onward(self, machine: Machine, reply: Envelope) -> str:
        """The answer to a passed-on todo goes to the supervisor that asked. Raises Undelivered to try again."""
        asked = self._boxes.find(reply.correlation_id or "")
        origin = self._catalog.by_agent(asked[1].sender) if asked else None
        if origin is None or origin.name not in machine.relay_from:
            return ""
        self._point.deliver(origin, reply)
        return f", delivered to {origin.name}"

    def _request(self, machine: Machine, item: Envelope, adw_id: str) -> str:
        if item.sender != machine.agent or item.task_type not in ACCEPTED \
                or not envelopes.ID_PATTERN.match(item.id):
            raise Refused(f"{item.task_type[:20]} from {item.sender[:40]} is not accepted from {machine.name}")
        # Answered before but not delivered (the line dropped): send the same answer again.
        reply = next((e for e in self._boxes.box("sent")
                      if e.kind is MessageKind.REPLY and e.correlation_id == item.id), None)
        if reply is None:
            context = {**item.context, "received_adw": adw_id}
            reply = self._receiver.receive(item.model_copy(update={"context": context}).model_dump_json())
        self._point.deliver(machine, reply)
        return f"{item.task_type} {item.id} answered and delivered"
