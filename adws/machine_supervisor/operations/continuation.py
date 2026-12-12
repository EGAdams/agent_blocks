"""Idle requests get worked. One request a pass: claim it on the Gateway, let the supervisor do the next safe step
in a boxed copy of the code, then report what it found and what it needs from whom.

A request is never left claimed and silent: a run that did not answer releases the claim, so the stall alert comes
back. Nothing here closes a request, and nothing the agent does leaves its box.
"""
from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta

from ..interfaces import (IClock, IContinuationAgent, IFollowUpLedger, IIdleRequests, ILock, IRequestDesk, IRunLog,
                          IWorkspace)
from ..models import ContinuationOutcome, FollowUp, FollowUpLedger
from .locks import request_lock

IDLE_PHASES = ("idle", "queued")
MIN_QUIET_SECONDS = 60          # the Gateway refuses a claim younger than this too
PER_DAY = 12                    # agent runs, all requests
PER_REQUEST = 2                 # ...and per request, so one that keeps coming back cannot burn the day
LEASE_SPARE = 180               # claim this much longer than the agent may run


class Continuation:
    def __init__(self, source: IIdleRequests, desk: IRequestDesk, workspace: IWorkspace, agent: IContinuationAgent,
                 ledger: IFollowUpLedger, lock: ILock, clock: IClock, log: IRunLog, timeout: int,
                 paused: Callable[[], bool] = lambda: False) -> None:
        self._source, self._desk, self._workspace, self._agent = source, desk, workspace, agent
        self._ledger, self._lock, self._clock, self._log, self._timeout = ledger, lock, clock, log, timeout
        self._paused = paused

    def run(self) -> ContinuationOutcome:
        if self._paused():
            return ContinuationOutcome(note="paused", state="waiting")
        with self._lock.hold("continuation") as mine:
            if not mine:
                return ContinuationOutcome(note="another pass is running", state="busy")
            idle = [r for r in self._source.summaries()
                    if r.get("phase") in IDLE_PHASES and (r.get("since_progress_seconds") or 0) >= MIN_QUIET_SECONDS]
            idle.sort(key=lambda r: r["since_progress_seconds"])      # the freshest stall is the likeliest to be saved
            ledger = self._ledger.load()
            now = self._clock.now()
            ledger.records = {k: r for k, r in ledger.records.items() if now - r.checked_at < timedelta(days=30)}
            ledger.runs = [at for at in ledger.runs if now - at < timedelta(days=1)]
            if len(ledger.runs) >= PER_DAY:
                return ContinuationOutcome(idle=len(idle), note="the day's runs are used up")
            for summary in idle:
                if not self._allowed(summary, ledger):
                    continue
                with self._lock.hold(request_lock(summary["request_id"])) as free:
                    if not free:                     # the follow-up is looking at this one right now
                        continue
                    return self._work(summary, ledger, len(idle))
            return ContinuationOutcome(idle=len(idle), note="nothing to take up")

    def _allowed(self, summary: dict, ledger: FollowUpLedger) -> bool:
        record = ledger.records.get(self._key(summary))
        if record and (record.done or record.attempts >= PER_REQUEST):
            return False
        today = [r for r in ledger.records.values()
                 if r.request_id == summary["request_id"] and self._clock.now() - r.checked_at < timedelta(days=1)]
        return sum(r.attempts for r in today) < PER_REQUEST

    @staticmethod
    def _key(summary: dict) -> str:
        return f"{summary['request_id']}@{summary.get('last_progress_at')}"

    def _work(self, summary: dict, ledger: FollowUpLedger, idle: int) -> ContinuationOutcome:
        request_id = summary["request_id"]
        if not self._desk.claim(request_id, self._timeout + LEASE_SPARE):
            return ContinuationOutcome(idle=idle, note=f"{request_id} moved before it could be claimed")
        earlier = ledger.records.get(self._key(summary))
        record = FollowUp(request_id=request_id, title=summary.get("title", ""), checked_at=self._clock.now(),
                          attempts=earlier.attempts + 1 if earlier else 1)
        ledger.records[self._key(summary)] = record
        ledger.runs.append(record.checked_at)
        self._ledger.save(ledger)                                  # counted before the run: a crash is an attempt
        try:
            view = self._source.request(request_id)
            folder = self._workspace.prepare(request_id)
            report = self._agent.work(view, (summary.get("since_progress_seconds") or 0) / 3600, folder)
            changed = self._workspace.keep(request_id)
        except Exception as error:                                  # whatever broke, give the request back
            self._desk.release(request_id, f"{type(error).__name__}: {error}"[:600])
            raise
        if not report.reached or report.error:
            record.error = report.error or "the agent did not answer"
            self._ledger.save(ledger)
            self._desk.release(request_id, record.error[:600])
            self._log.line(f"continue {request_id}: no answer: {record.error[:200]}")
            return ContinuationOutcome(idle=idle, request_id=request_id, note=f"released: {record.error[:200]}")
        finding = report.diagnosis.strip() or "The supervisor gave no finding."
        needs = report.needs.strip()
        record.done = report.believes_fixed and not changed and not needs
        if changed:
            needs = f"Review and release {'; '.join(changed)}. {needs}".strip()
        elif record.done:
            needs = "Independently verify the result and attach the evidence."
        record.found, record.next_step = finding, needs
        self._ledger.save(ledger)
        if not needs:
            self._desk.release(request_id, finding[:600])
            return ContinuationOutcome(idle=idle, request_id=request_id, note="released for bounded retry")
        owner = self._blocker_owner(view, report.needs_owner)
        taken = self._desk.report(request_id, finding[:590], needs[:600], owner)
        self._log.line(f"continue {request_id}: {finding[:200]}" + ("" if taken else " (its owner took it back)"))
        return ContinuationOutcome(idle=idle, request_id=request_id,
                                   note="reported" if taken else "its owner took it back")

    @staticmethod
    def _blocker_owner(view: dict, named: str) -> str:
        candidates = {item.get("agent") for item in [*view.get("deliverables", []), *view.get("child_tasks", [])]}
        owner = named.strip()
        if owner == "EG" or (owner and owner in candidates):
            return owner
        return str(view.get("client") or "request owner")[:80]
