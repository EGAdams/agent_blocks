"""A todo for a collected machine from a supervisor that cannot reach it, passed on by the machine that collects it.

Only a `todo`, only from a supervisor named in the target's `relay_from`, and only on its `collected_by` machine.
The envelope keeps its id end to end, and this machine's `sent` copy is what lets the collector accept the answer.
Nothing here gives the target a way to prompt anybody: what comes back is a reply, filed and never acted on.
"""
from __future__ import annotations

from agent_comms.models import Envelope, MessageKind, TaskStatus

from .. import envelopes
from ..errors import Undelivered
from ..interfaces import ICarrier, IClock, IHandoffBoxes, IMachineCatalog, IRunLog

RELAYED = "todo"
TIMEOUT = 60                # inside the sender's own wait for this machine


class Relay:
    def __init__(self, catalog: IMachineCatalog, boxes: IHandoffBoxes, carrier: ICarrier, clock: IClock,
                 log: IRunLog) -> None:
        self._catalog, self._boxes, self._carrier, self._clock, self._log = catalog, boxes, carrier, clock, log

    def takes(self, asked: Envelope) -> bool:
        to, origin = self._catalog.by_agent(asked.recipient), self._catalog.by_agent(asked.sender)
        return (to is not None and origin is not None and to.collected_by == self._catalog.me().name
                and origin.name in to.relay_from and asked.kind is MessageKind.REQUEST
                and asked.task_type == RELAYED and bool(envelopes.ID_PATTERN.match(asked.id)))

    def pass_on(self, asked: Envelope) -> Envelope:
        """The target's own answer, or one from here saying why there is none. Never carried twice."""
        to, me = self._catalog.by_agent(asked.recipient), self._catalog.me().agent
        held = self._boxes.find(asked.id)
        if held is not None and held[0] == "sent":
            return envelopes.reply_to(asked, me, TaskStatus.QUEUED, f"already passed on to {to.name}", None,
                                      self._clock.now())
        carried = asked.model_copy(update={"trace": [*asked.trace, me]})
        self._boxes.post(carried)
        try:
            reply = self._carrier.carry(to, carried, TIMEOUT)
            if reply.kind is not MessageKind.REPLY or reply.correlation_id != asked.id:
                raise Undelivered(f"{to.name} answered a different handoff")
        except Undelivered as error:
            self._boxes.undelivered(carried, str(error))
            self._log.line(f"relay {asked.id}: {to.name} not reached ({error})")
            return envelopes.reply_to(asked, me, TaskStatus.FAILED, None, f"{me} could not reach {to.name}: {error}"[:500],
                                      self._clock.now())
        self._boxes.sent(carried)
        self._log.line(f"relay {asked.id}: {asked.sender} to {to.name}, {reply.outcome.value if reply.outcome else '?'}")
        return reply
