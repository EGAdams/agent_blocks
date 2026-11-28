"""A machine with no route out (`collected_by` in machines.json) leaves what it has to say in handoffs/collect,
and the collecting machine takes it over the SSH it already has. No key is ever added in the other direction.

    handoffs/collect     waiting to be collected  -> collected | collect_refused
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from agent_comms.models import Envelope, TaskStatus

from .. import envelopes
from ..envelopes import ID_PATTERN, filename, last_json_line
from ..errors import Undelivered
from ..interfaces import ICarrier, IClock, IOutgoing, IRemoteAdw
from ..models import Machine
from .stores import write_atomic

SCRIPT = "adw_machine_outgoing.py"


class FileOutgoingBox:
    def __init__(self, root: Path) -> None:
        self._waiting, self._taken, self._refused = root / "collect", root / "collected", root / "collect_refused"

    def hold(self, envelope: Envelope) -> None:
        write_atomic(self._waiting / filename(envelope), envelope.model_dump_json(indent=2))

    def waiting(self) -> list[Envelope]:
        found = []
        for path in sorted(self._waiting.glob("*.json")) if self._waiting.exists() else []:
            try:
                found.append(Envelope.model_validate_json(path.read_text(encoding="utf-8")))
            except (ValueError, FileNotFoundError):
                continue
        return found

    def done(self, envelope_id: str, taken: bool) -> bool:
        if not ID_PATTERN.match(envelope_id):
            return False
        path = next(iter(sorted(self._waiting.glob(f"*_{envelope_id}_to_*.json"))), None)
        if path is None:
            return False
        target = self._taken if taken else self._refused
        target.mkdir(parents=True, exist_ok=True)
        os.replace(path, target / path.name)
        return True


class CollectedCarrier:
    """ICarrier Decorator. A handoff for the machine that collects this one is held, not carried: there is no
    route to it. The answer says so; the real reply is delivered by the collector later."""
    def __init__(self, inner: ICarrier, me: Machine, outgoing: IOutgoing, clock: IClock) -> None:
        self._inner, self._me, self._outgoing, self._clock = inner, me, outgoing, clock

    def carry(self, machine: Machine, envelope: Envelope, timeout: int) -> Envelope:
        if machine.name != self._me.collected_by:
            return self._inner.carry(machine, envelope, timeout)
        self._outgoing.hold(envelope)
        return envelopes.reply_to(envelope, self._me.agent, TaskStatus.QUEUED,
                                  f"held on {self._me.name} for {machine.name} to collect", None, self._clock.now())


class HeldResults:
    """IResultSink for a collected machine: a finished todo becomes a reply waiting to be collected."""
    def __init__(self, me: Machine, outgoing: IOutgoing, clock: IClock) -> None:
        self._me, self._outgoing, self._clock = me, outgoing, clock

    def finished(self, todo: Envelope) -> None:
        self._outgoing.hold(envelopes.reply_to(todo, self._me.agent, todo.status, todo.result, todo.error,
                                               self._clock.now()))


class NoResults:
    """IResultSink where results are read directly."""
    def finished(self, todo: Envelope) -> None:
        return None


class SshCollectionPoint:
    """ICollectionPoint: the collected machine's `adw_machine_outgoing.py`, run there over SSH."""
    def __init__(self, remote: IRemoteAdw) -> None:
        self._remote = remote

    def waiting(self, machine: Machine) -> list[str]:
        data = self._ask(machine, ["list"], None)
        return [json.dumps(item) for item in data.get("envelopes", [])]

    def deliver(self, machine: Machine, reply: Envelope) -> None:
        self._ask(machine, ["deliver"], reply.model_dump_json())

    def done(self, machine: Machine, envelope_id: str, taken: bool) -> None:
        self._ask(machine, ["taken" if taken else "refused", "--id", envelope_id], None)

    def _ask(self, machine: Machine, args: list[str], stdin: str | None) -> dict:
        ran = self._remote.run(machine, SCRIPT, args, stdin, 60)
        line = last_json_line(ran.out)
        try:
            said = json.loads(line) if line else None
        except ValueError:
            said = None
        if not isinstance(said, dict) or not said.get("ok"):
            raise Undelivered(f"{machine.name}: {said.get('line') if isinstance(said, dict) else ran.said}"[:300])
        return said.get("data") or {}
