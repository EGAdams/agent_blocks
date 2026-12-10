"""IMessenger: one handoff out through the outbox, its reply in through the inbox. Both are kept on disk.

A carry that fails is tried once more with the SAME envelope before it is called undelivered. The far side may
have filed it and only the reply was lost (an SSH timeout after the receive); the receiver answers a second carry
of an id it holds with where that handoff is now, so the retry reconciles instead of duplicating the work."""
from __future__ import annotations

from agent_comms.models import Envelope, MessageKind

from .. import envelopes
from ..errors import Refused, Undelivered
from ..interfaces import ICarrier, IClock, IHandoffBoxes, IMachineCatalog
from ..models import Machine

ATTEMPTS = 2                # the same envelope, twice: the second carry reconciles a reply lost on the first
# SSH never got in: nothing can have been filed over there, so carrying again only doubles the wait for a machine
# that is off. Only a carry that may have arrived (a timeout after connecting, a garbled reply) is tried again.
NEVER_ARRIVED = ("connect to host", "could not resolve hostname", "no route to host", "connection refused",
                 "network is unreachable", "permission denied (publickey")


class Courier:
    def __init__(self, catalog: IMachineCatalog, boxes: IHandoffBoxes, carrier: ICarrier, clock: IClock) -> None:
        self._catalog, self._boxes, self._carrier, self._clock = catalog, boxes, carrier, clock

    def send(self, to: Machine, task_type: str, text: str, context: dict, timeout: int,
             priority: int = 50, sender: str | None = None) -> Envelope:
        asked = envelopes.request(sender or self._catalog.me().agent, to.agent, task_type, text, context, priority,
                                  self._clock.now())
        self._boxes.post(asked)
        try:
            reply = self._carry(to, asked, timeout)
        except Undelivered as error:
            self._boxes.undelivered(asked, str(error))
            raise
        self._boxes.sent(asked)
        try:                                             # the reply is filed like any other arrival
            self._boxes.receive(reply)
            claimed = self._boxes.claim(reply.id)
            if claimed is not None:
                self._boxes.settle(claimed, ok=True)
        except Refused:
            pass                                         # a reply id we already hold: nothing more to file
        return reply

    def _carry(self, to: Machine, asked: Envelope, timeout: int) -> Envelope:
        for attempt in range(ATTEMPTS):
            try:
                reply = self._carrier.carry(to, asked, timeout)
                if reply.kind is not MessageKind.REPLY or reply.correlation_id != asked.id:
                    raise Undelivered(f"{to.name} answered a different handoff")
                return reply
            except Undelivered as error:
                if attempt == ATTEMPTS - 1 or any(word in str(error).lower() for word in NEVER_ARRIVED):
                    raise
        raise Undelivered(f"{to.name}: not carried")               # unreachable: the loop returns or raises
