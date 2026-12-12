"""Todos: work somebody (the Star Trek Bridge, EG, a peer) put in a supervisor's mailbox.

TodoPoster puts one in a machine's inbox through the ordinary handoff channel. TodoWorker is the other end:
it takes the supervisor lock, so a todo never runs beside a repair, and settles each todo's own envelope with
what the agent reported -- the mailbox is where the answer is read.

A todo the agent could not start because its usage limit was used up is not a failed todo: it goes back in
inbox/new with `not_before` set to the reset time, and nothing takes it before then. After MAX_DEFERRALS of
those it is failed after all. A todo already filed as failed for that reason (before this rule) is tried again
only when somebody names it: `adw_machine_todo.py --work --id ID`.

An interrupted todo resumes once only if its submitter explicitly declared it safe to retry. Unclassified
work is filed for reconciliation because an external change might already have occurred.
"""
from __future__ import annotations

from datetime import datetime

from agent_comms.models import Envelope, TaskStatus

from ..envelopes import ID_PATTERN
from ..errors import Undelivered
from ..interfaces import (IClock, IHandoffBoxes, ILock, IMachineCatalog, IMessenger, IResultSink, IRunLog, ITodoAgent,
                          IUsageLimit)
from ..outcomes import BUSY, COMPLETED, NO_WORK, NOT_FOUND, PERMANENT_FAILURE, QUEUED, RUNNING, UNREACHABLE

TASK = "todo"
LOCK = "supervisor"
NOT_BEFORE = "not_before"
DEFERRALS = "limit_deferrals"
MAX_DEFERRALS = 6
RESUMES = "interrupted_resumes"
RESUME_SAFE = "resume_safe"
ACCEPTANCE_CHECK = "acceptance_check"
ACCEPTANCE_KINDS = frozenset({"unit", "tcp", "http", "disk"})
MAX_RESUMES = 1


class TodoPoster:
    def __init__(self, catalog: IMachineCatalog, messenger: IMessenger) -> None:
        self._catalog, self._messenger = catalog, messenger

    def post(self, machine: str, text: str, client: str, bridge_task: str = "",
             resume_safe: bool = False, acceptance_check: str = "") -> tuple[bool, str, dict]:
        """(filed, one line, data). `filed` is true only when the receiving machine said it holds the todo: queued
        now, or -- when a lost reply made the courier carry the same envelope again -- already running or done
        there. Either way it is one todo, so nobody should submit it again. `data["state"]` says which."""
        try:
            to = self._catalog.get(machine)
        except KeyError as error:
            return False, str(error.args[0]), {"state": NOT_FOUND}
        if acceptance_check and not any(check.name == acceptance_check and check.kind in ACCEPTANCE_KINDS
                                        for check in to.checks):
            return False, f"{to.name} has no read-only acceptance check named {acceptance_check}", {"state": NOT_FOUND}
        context = {}
        if acceptance_check:
            context[ACCEPTANCE_CHECK] = acceptance_check
        if bridge_task:
            context["bridge_task"] = bridge_task
        if resume_safe:
            context[RESUME_SAFE] = True
        try:
            reply = self._messenger.send(to, TASK, text, context, timeout=60, priority=50, sender=client)
        except Undelivered as error:
            return False, f"{to.name} could not be reached: {error}", {"machine": to.name, "state": UNREACHABLE}
        filed = str(reply.context.get("filed_as") or reply.correlation_id)   # the first one, if it was already filed
        data = {"machine": to.name, "id": filed, "outcome": reply.outcome.value if reply.outcome else ""}
        if acceptance_check:
            data[ACCEPTANCE_CHECK] = acceptance_check
        held = "filed_as" in reply.context                  # the receiver already held this envelope or Bridge task
        if held and reply.outcome in HELD_STATES:
            data.update(already_filed=True, state=HELD_STATES[reply.outcome])
            return True, (f"todo already filed for {to.agent} as {filed} and {HELD_WORDS[reply.outcome]}; "
                          "not filed again"), data
        if reply.outcome is not TaskStatus.QUEUED:
            data["state"] = PERMANENT_FAILURE
            return False, f"{to.name} refused the todo: {reply.error or reply.result or 'no reason given'}", data
        data["state"] = QUEUED
        return True, f"todo queued for {to.agent} as {filed}", data


HELD_STATES = {TaskStatus.QUEUED: QUEUED, TaskStatus.RUNNING: RUNNING, TaskStatus.SUCCEEDED: COMPLETED}
HELD_WORDS = {TaskStatus.QUEUED: "still queued", TaskStatus.RUNNING: "already running",
              TaskStatus.SUCCEEDED: "already done"}


class TodoWorker:
    def __init__(self, catalog: IMachineCatalog, boxes: IHandoffBoxes, agent: ITodoAgent, lock: ILock,
                 log: IRunLog, limit: IUsageLimit, clock: IClock,
                 results: IResultSink | None = None) -> None:
        self._catalog, self._boxes, self._agent, self._lock, self._log = catalog, boxes, agent, lock, log
        self._limit, self._clock = limit, clock
        self._results = results
        self.state = NO_WORK                     # what the last `work` call ended in (outcomes.STATES)

    def work(self, only_id: str | None = None) -> list[str]:
        """One line per todo touched. An empty list means there was nothing to do or the supervisor is busy."""
        if only_id is not None and not ID_PATTERN.match(only_id):
            return [f"not a handoff id: {only_id[:80]}"]
        with self._lock.hold(LOCK) as mine:
            if not mine:
                self._log.line("todo worker: the supervisor is busy; todos stay queued")
                self.state = BUSY
                return []
            self._boxes.recover_inbox()
            lines = [self._orphan(left) for left in self._boxes.box("in_process") if left.task_type == TASK]
            if only_id is not None:
                lines.extend(self._requeue(only_id))
            now = self._clock.now()
            waiting = [e for e in self._boxes.box("new") if e.task_type == TASK
                       and (e.id == only_id if only_id is not None else ready(e, now))]
            for queued in waiting[:self._catalog.policy().todo_batch]:
                claimed = self._boxes.claim(queued.id)
                if claimed is not None:
                    line, limited = self._do(claimed)
                    lines.append(line)
                    if limited:
                        break                            # the rest would hit the same limit
            for line in lines:
                self._log.line(line)
            self.state = COMPLETED if lines else NO_WORK
            return lines

    def _requeue(self, envelope_id: str) -> list[str]:
        found = self._boxes.find(envelope_id)
        if found is None or found[0] != "failed" or found[1].task_type != TASK:
            return []
        if self._limit.until(found[1].error or "", self._clock.now()) is None:
            return [f"todo {envelope_id}: not retried; it failed for a reason other than the usage limit"]
        if found[1].context.get(RESUME_SAFE) is not True:
            return [f"todo {envelope_id}: not retried; reconcile possible effects first"]
        self._boxes.requeue(envelope_id, "failed only because the agent's usage limit was used up")
        return [f"todo {envelope_id}: back in the queue (it failed only on the usage limit)"]

    def _orphan(self, left: Envelope) -> str:
        resumes = int(left.context.get(RESUMES) or 0)
        safe = left.context.get(RESUME_SAFE) is True
        if safe and resumes < MAX_RESUMES:
            self._boxes.release(left.model_copy(update={"context": {
                **left.context, RESUMES: resumes + 1, "interrupted_at": self._clock.now().isoformat()}}))
            return f"todo {left.id}: interrupted; back in the queue to resume ({resumes + 1} of {MAX_RESUMES})"
        reason = (f"the worker stopped again after {resumes} resume(s)" if safe else
                  "the worker stopped; reconcile possible effects before retrying this todo")
        self._settle(left.model_copy(update={"error": reason, "performer": self._catalog.me().agent}), ok=False)
        return f"todo {left.id}: failed ({reason})"

    def _do(self, claimed: Envelope) -> tuple[str, bool]:
        """(one line, whether the agent's usage limit stopped it)."""
        report = self._agent.work(claimed)
        execution_error = report.error or ("" if report.reached else "the agent did not run")
        # Only a provider error can defer work. A reported prerequisite belongs to the task.
        until = self._limit.until(execution_error, self._clock.now()) if execution_error else None
        error = execution_error or report.todo_blocker()
        ok = not error
        deferrals = int(claimed.context.get(DEFERRALS) or 0)
        if (until is not None and deferrals < MAX_DEFERRALS and not report.actions
                and claimed.context.get(RESUME_SAFE) is True):
            self._boxes.release(claimed.model_copy(update={"context": {
                **claimed.context, NOT_BEFORE: until.isoformat(), DEFERRALS: deferrals + 1}}))
            return (f"todo {claimed.id}: usage limit, back in the queue until {until:%F %H:%M}Z -- {error[:160]}",
                    True)
        self._settle(claimed.model_copy(update={
            "result": report.model_dump_json(indent=2), "error": None if ok else error,
            "performer": self._catalog.me().agent}), ok=ok)
        return f"todo {claimed.id}: {'done' if ok else 'failed'} -- {(report.diagnosis or report.error)[:200]}", \
            until is not None

    def _settle(self, envelope: Envelope, ok: bool) -> None:
        done = self._boxes.settle(envelope, ok=ok)
        if self._results is not None:
            self._results.finished(done)


def ready(envelope: Envelope, now: datetime) -> bool:
    """False while a todo waits out a usage limit."""
    try:
        return datetime.fromisoformat(str(envelope.context[NOT_BEFORE])) <= now
    except (KeyError, ValueError, TypeError):
        return True


def interrupted_todos(boxes: IHandoffBoxes) -> int:
    """Todos in inbox/in_process. Read while the supervisor lock is free, each is one the worker left behind."""
    return sum(1 for envelope in boxes.box("in_process") if envelope.task_type == TASK)


def queued_todos(boxes: IHandoffBoxes, now: datetime | None = None) -> int:
    """With `now`, only the todos that may be taken now (the watch's question); without, every queued one."""
    return sum(1 for envelope in boxes.box("new") if envelope.task_type == TASK and (now is None or ready(envelope, now)))
