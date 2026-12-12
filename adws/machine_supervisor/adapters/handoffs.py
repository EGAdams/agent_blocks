"""IHandoffBoxes on disk, in Swarm-Forge's layout. A message's state is the box its file sits in.

    handoffs/outbox/tmp   written here first, then renamed, so no reader ever sees half a file
    handoffs/outbox       waiting for the carrier        -> sent | failed
    handoffs/inbox/new    arrived, nobody working on it  -> in_process -> completed | failed
                          in_process -> new again when the agent's usage limit was used up (release),
                          and failed -> new for one todo an operator names (requeue)
"""
from __future__ import annotations

import fcntl
import os
from contextlib import contextmanager
from pathlib import Path

from agent_comms.models import Envelope, TaskStatus, utc_now
from agent_comms.state import advance

from ..envelopes import BOXES, ID_PATTERN, INBOX, filename
from ..errors import Refused
from .stores import write_atomic


class FileHandoffBoxes:
    def __init__(self, root: Path) -> None:
        self._root = root
        self._folders = {"new": root / "inbox" / "new", "in_process": root / "inbox" / "in_process",
                         "completed": root / "inbox" / "completed", "failed": root / "inbox" / "failed",
                         "outbox": root / "outbox", "sent": root / "sent", "undelivered": root / "failed"}

    def post(self, envelope: Envelope) -> None:
        tmp = self._root / "outbox" / "tmp" / filename(envelope)
        tmp.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_text(envelope.model_dump_json(indent=2), encoding="utf-8")
        os.replace(tmp, self._folders["outbox"] / filename(envelope))

    def sent(self, envelope: Envelope) -> None:
        self._move(envelope, "outbox", "sent", envelope)

    def undelivered(self, envelope: Envelope, why: str) -> None:
        """One record per message, however often it is retried: a held mail tried every half hour to a machine
        that is off made hundreds of copies. The record counts the tries and keeps the latest reason and id."""
        failed = envelope.model_copy(update={"error": why[:500]})
        earlier = self._same_failure(envelope)
        if earlier is None:
            self._move(envelope, "outbox", "undelivered", failed)
            return
        path, held = earlier
        counted = {**held.context, "undelivered_times": int(held.context.get("undelivered_times") or 1) + 1,
                   "last_undelivered_id": envelope.id, "last_undelivered_at": envelope.created_at.isoformat()}
        write_atomic(path, held.model_copy(update={"context": counted, "error": why[:500]}).model_dump_json(indent=2))
        (self._folders["outbox"] / filename(envelope)).unlink(missing_ok=True)

    def _same_failure(self, envelope: Envelope) -> tuple[Path, Envelope] | None:
        """The newest failed record of the same message: sender, recipient, kind, text and context."""
        def message(e: Envelope) -> tuple:
            context = {k: v for k, v in e.context.items()
                       if k not in ("undelivered_times", "last_undelivered_id", "last_undelivered_at")}
            return e.sender, e.recipient, e.task_type, e.text, context

        wanted, folder = message(envelope), self._folders["undelivered"]
        paths = folder.glob(f"*_from_{envelope.sender}_to_{envelope.recipient}.json") if folder.exists() else []
        for path in sorted(paths, key=lambda p: p.name.split("_", 1)[1], reverse=True):
            try:
                held = Envelope.model_validate_json(path.read_text(encoding="utf-8"))
            except (ValueError, FileNotFoundError):
                continue
            if message(held) == wanted:
                return path, held
        return None

    @contextmanager
    def _inbox_lock(self):
        self._root.mkdir(parents=True, exist_ok=True)
        with (self._root / ".inbox.lock").open("a") as stream:
            fcntl.flock(stream, fcntl.LOCK_EX)
            yield

    def accept(self, envelope: Envelope, rejection: str | None = None) -> tuple[str, Envelope] | None:
        """File the envelope once, or return the original and its inbox location."""
        if not ID_PATTERN.match(envelope.id):
            raise Refused(f"not a handoff id: {envelope.id[:80]}")
        with self._inbox_lock():
            held = self._find(envelope.id)
            if held is not None and held[0] in INBOX:
                return held
            key = envelope.context.get("bridge_task")
            if envelope.task_type == "todo" and key:
                for name in INBOX:
                    for existing in self.box(name):
                        if (existing.task_type == "todo" and existing.sender == envelope.sender
                                and existing.context.get("bridge_task") == key):
                            return name, existing
            box = "new"
            if rejection is not None:
                running = advance(envelope, TaskStatus.RUNNING)
                envelope = advance(running.model_copy(update={"error": rejection, "performer": envelope.recipient}),
                                   TaskStatus.FAILED)
                box = "failed"
            write_atomic(self._folders[box] / filename(envelope), envelope.model_dump_json(indent=2))
            return None

    def receive(self, envelope: Envelope) -> Envelope:
        if self.accept(envelope) is not None:
            raise Refused(f"handoff {envelope.id} was already received")
        return envelope

    def claim(self, envelope_id: str) -> Envelope | None:
        with self._inbox_lock():
            waiting = self._where(envelope_id, "new")
            if waiting is None:
                return None
            queued = Envelope.model_validate_json(waiting.read_text(encoding="utf-8"))
            failed = self._where(envelope_id, "failed")
            if failed is not None and queued.context.get("requeued"):
                old = Envelope.model_validate_json(failed.read_text(encoding="utf-8"))
                if old.completed_at is not None and queued.enqueued_at is not None and queued.enqueued_at >= old.completed_at:
                    failed.unlink()  # a committed manual requeue superseded this older failure
            taken = self._folders["in_process"] / waiting.name
            taken.parent.mkdir(parents=True, exist_ok=True)
            os.rename(waiting, taken)
            running = advance(queued, TaskStatus.RUNNING)
            write_atomic(taken, running.model_dump_json(indent=2))
            return running

    def release(self, envelope: Envelope) -> Envelope:
        with self._inbox_lock():
            waiting = advance(envelope, TaskStatus.QUEUED)
            self._move(envelope, "in_process", "new", waiting)
            return waiting

    def requeue(self, envelope_id: str, why: str) -> Envelope | None:
        """The one way out of inbox/failed, which agent_comms' lifecycle treats as final: same id, same file name,
        back in inbox/new, with the failure it had kept in its context. Written before the failed file is removed."""
        with self._inbox_lock():
            failed = self._where(envelope_id, "failed")
            if failed is None:
                return None
            old = Envelope.model_validate_json(failed.read_text(encoding="utf-8"))
            waiting = old.model_copy(update={
                "status": TaskStatus.QUEUED, "enqueued_at": utc_now(), "completed_at": None, "result": None,
                "error": None, "context": {**old.context, "requeued": why[:300], "previous_error": (old.error or "")[:500]}})
            write_atomic(self._folders["new"] / failed.name, waiting.model_dump_json(indent=2))
            failed.unlink(missing_ok=True)
            return waiting

    def settle(self, envelope: Envelope, ok: bool) -> Envelope:
        with self._inbox_lock():
            done = advance(envelope, TaskStatus.SUCCEEDED if ok else TaskStatus.FAILED)
            self._move(envelope, "in_process", "completed" if ok else "failed", done)
            return done

    def recover_inbox(self) -> None:
        with self._inbox_lock():
            for envelope in self.box("in_process"):
                if envelope.task_type == "todo":
                    self._recover_pending(envelope)

    def box(self, name: str) -> list[Envelope]:
        found = []
        folder = self._folders[name]
        for path in sorted(folder.glob("*.json")) if folder.exists() else []:
            try:
                found.append(Envelope.model_validate_json(path.read_text(encoding="utf-8")))
            except (ValueError, FileNotFoundError):
                continue                                 # moved while we looked, or not a handoff
        return found

    def find(self, envelope_id: str) -> tuple[str, Envelope] | None:
        with self._inbox_lock():
            return self._find(envelope_id)

    def _find(self, envelope_id: str) -> tuple[str, Envelope] | None:
        if not ID_PATTERN.match(envelope_id):
            return None
        for name in ("new", "completed", "failed", "in_process", *BOXES[len(INBOX):]):
            path = self._where(envelope_id, name)
            if path is not None:
                try:
                    return name, Envelope.model_validate_json(path.read_text(encoding="utf-8"))
                except (ValueError, FileNotFoundError):
                    continue
        return None

    def _recover_pending(self, envelope: Envelope) -> None:
        """Repair an interrupted local file transition while holding the inbox mutex."""
        source = self._folders["in_process"] / filename(envelope)
        if any(self._where(envelope.id, name) for name in ("new", "completed", "failed")):
            # The target became durable before the process died removing the source.
            source.unlink(missing_ok=True)
        elif envelope.status is TaskStatus.QUEUED:
            # Claim moved the file but died before recording RUNNING or starting the action.
            target = self._folders["new"] / source.name
            target.parent.mkdir(parents=True, exist_ok=True)
            os.replace(source, target)

    def _where(self, envelope_id: str, box: str) -> Path | None:
        if not ID_PATTERN.match(envelope_id):
            return None
        return next(iter(sorted(self._folders[box].glob(f"*_{envelope_id}_to_*.json"))), None)

    def _move(self, envelope: Envelope, source: str, target: str, content: Envelope) -> None:
        write_atomic(self._folders[target] / filename(envelope), content.model_dump_json(indent=2))
        (self._folders[source] / filename(envelope)).unlink(missing_ok=True)
