"""Idle requests get worked. One request a pass: claim it on the Gateway, let the supervisor do the next safe step
in a boxed copy of the code, then report what it found and what it needs from whom.

A request is never left claimed and silent: a run that did not answer releases the claim, so the stall alert comes
back. Nothing here closes a request, and nothing the agent does leaves its box.
"""
from __future__ import annotations

import re
from collections.abc import Callable
from datetime import datetime, timedelta

from ..interfaces import (IClock, IContinuationAgent, IFollowUpLedger, IIdleRequests, ILock, IRequestDesk, IRunLog,
                          IUsageLimit, IWorkspace)
from ..models import ContinuationOutcome, FollowUp, FollowUpLedger, SavedPatch
from .locks import request_lock

IDLE_PHASES = ("idle", "queued")
MIN_QUIET_SECONDS = 60          # the Gateway refuses a claim younger than this too
PER_DAY = 12                    # agent runs, all requests
PER_REQUEST = 2                 # ...and per request, so one that keeps coming back cannot burn the day
ATTEMPT_WINDOW = timedelta(days=1)
LEASE_SPARE = 180               # claim this much longer than the agent may run
OLD_PATCH = re.compile(r"commit ([0-9a-f]{7,40}) on branch (supervisor/rq_[0-9a-f]{24}) in (\S+?)/(agent_blocks|letta-code)(?=[\s;.]|$)")
LEGACY_CLAUDE_QUOTA = re.compile(r"hit your\b[^\n]{0,40}\blimit[^\n]*\bresets\b", re.IGNORECASE)


class Continuation:
    def __init__(self, source: IIdleRequests, desk: IRequestDesk, workspace: IWorkspace, agent: IContinuationAgent,
                 ledger: IFollowUpLedger, lock: ILock, clock: IClock, log: IRunLog, timeout: int,
                 paused: Callable[[], bool] = lambda: False, usage_limit: IUsageLimit | None = None,
                 usage_provider: str = "") -> None:
        self._source, self._desk, self._workspace, self._agent = source, desk, workspace, agent
        self._ledger, self._lock, self._clock, self._log, self._timeout = ledger, lock, clock, log, timeout
        self._paused, self._usage_limit = paused, usage_limit
        self._usage_provider = usage_provider

    def run(self) -> ContinuationOutcome:
        if self._paused():
            return ContinuationOutcome(note="paused", state="waiting")
        with self._lock.hold("continuation") as mine:
            if not mine:
                return ContinuationOutcome(note="another pass is running", state="busy")
            ledger = self._ledger.load()
            now = self._clock.now()
            if (ledger.model_provider == self._usage_provider and ledger.model_available_at
                    and ledger.model_available_at > now):
                return ContinuationOutcome(note=f"model usage limit until {ledger.model_available_at.isoformat()}",
                                           state="waiting")
            summaries = self._source.summaries()
            open_rows = [r for r in summaries if r.get("state", "open") == "open"]
            blocked = sum(r.get("phase") == "blocked" for r in open_rows)
            idle = [r for r in open_rows if r.get("phase") in IDLE_PHASES
                    and (r.get("since_progress_seconds") or 0) >= MIN_QUIET_SECONDS]
            idle.sort(key=lambda r: r["since_progress_seconds"], reverse=True)
            open_ids = {r["request_id"] for r in open_rows}
            ledger.records = {k: r for k, r in ledger.records.items() if now - r.checked_at < timedelta(days=30)
                              or (r.patches and r.request_id in open_ids)}
            rejected = {record.checked_at for record in ledger.records.values() if self._legacy_quota(record)}
            ledger.runs = [at for at in ledger.runs if now - at < ATTEMPT_WINDOW and at not in rejected]
            if len(ledger.runs) >= PER_DAY:
                retry_at = min(ledger.runs) + ATTEMPT_WINDOW
                return ContinuationOutcome(idle=len(idle), blocked=blocked,
                    note=f"daily run budget replenishes at {retry_at.isoformat()}", state="waiting")
            budget, settled, busy = 0, 0, 0
            for summary in idle:
                record = ledger.records.get(self._key(summary))
                if record and record.done:
                    settled += 1
                    continue
                if self._recent_attempts(summary, ledger, now) >= PER_REQUEST:
                    budget += 1
                    continue
                with self._lock.hold(request_lock(summary["request_id"])) as free:
                    if free and self._desk.claim(summary["request_id"], self._timeout + LEASE_SPARE):
                        outcome = self._work(summary, ledger, len(idle))
                        outcome.blocked = blocked
                        return outcome
                    busy += 1
            if idle:
                return ContinuationOutcome(idle=len(idle), blocked=blocked, state="waiting",
                                           note=f"{budget} waiting for retry budget, {settled} checked, {busy} busy or moved")
            return ContinuationOutcome(idle=len(idle), blocked=blocked, note="no idle requests eligible for pickup")

    def pending_reviews(self) -> list[FollowUp]:
        """Review assignments remain visible while their requests are blocked."""
        open_ids = {row["request_id"] for row in self._source.summaries() if row.get("state", "open") == "open"}
        latest = {}
        for record in sorted(self._ledger.load().records.values(), key=lambda row: row.checked_at):
            if record.request_id not in open_ids:
                continue
            # Earlier runs stored the same references in the blocker text.
            patches = record.patches or [
                SavedPatch(repository=repo, revision=revision, branch=branch, workspace=f"{root}/{repo}")
                for revision, branch, root, repo in OLD_PATCH.findall(record.next_step)
                if branch == f"supervisor/{record.request_id}"
            ]
            if patches:
                latest[record.request_id] = record.model_copy(update={
                    "patches": patches, "review_owner": record.review_owner or "request owner"})
        return [record for record in latest.values()
                if any(patch.check != "already present" for patch in record.patches)]

    def _recent_attempts(self, summary: dict, ledger: FollowUpLedger, now: datetime) -> int:
        return sum(self._attempts(record, now) for record in ledger.records.values()
                   if record.request_id == summary["request_id"])

    def _attempts(self, record: FollowUp, now: datetime) -> int:
        if now - record.checked_at >= ATTEMPT_WINDOW:
            return 0
        return 0 if self._legacy_quota(record) else record.attempts

    def _legacy_quota(self, record: FollowUp) -> bool:
        # Older ledgers did not record the provider. Claude's reset wording distinguishes those quota refusals.
        return self._usage_provider == "codex" and not record.provider and bool(LEGACY_CLAUDE_QUOTA.search(record.error))

    @staticmethod
    def _key(summary: dict) -> str:
        return f"{summary['request_id']}@{summary.get('last_progress_at')}"

    def _work(self, summary: dict, ledger: FollowUpLedger, idle: int) -> ContinuationOutcome:
        request_id = summary["request_id"]
        earlier = ledger.records.get(self._key(summary))
        now = self._clock.now()
        record = FollowUp(request_id=request_id, title=summary.get("title", ""), checked_at=now,
                          attempts=1 + (self._attempts(earlier, now) if earlier else 0),
                          provider=self._usage_provider, patches=earlier.patches if earlier else [])
        ledger.records[self._key(summary)] = record
        ledger.runs.append(record.checked_at)
        self._ledger.save(ledger)                                  # counted before the run: a crash is an attempt
        try:
            view = self._source.request(request_id)
            folder = self._workspace.prepare(request_id)
            report = self._agent.work(view, (summary.get("since_progress_seconds") or 0) / 3600, folder)
            changed = self._workspace.keep(request_id)
        except Exception as error:                                  # whatever broke, give the request back
            record.error = f"{type(error).__name__}: {error}"[:600]
            self._ledger.save(ledger)
            self._desk.release(request_id, record.error)
            raise
        record.patches = changed
        record.error = report.error or ("the agent did not answer" if not report.reached else "")
        if record.error and self._usage_limit:
            ledger.model_available_at = self._usage_limit.until(record.error, self._clock.now())
            ledger.model_provider = self._usage_provider
            if ledger.model_available_at and not changed:
                ledger.runs.pop()
                record.attempts -= 1
        awaiting_review = [patch for patch in changed if patch.check != "already present"]
        if record.error and not awaiting_review:
            self._ledger.save(ledger)
            self._desk.release(request_id, record.error[:600])
            self._log.line(f"continue {request_id}: no answer: {record.error[:200]}")
            return ContinuationOutcome(idle=idle, request_id=request_id, note=f"released: {record.error[:200]}")
        finding = report.diagnosis.strip() or "The supervisor gave no finding."
        needs = report.needs.strip()
        record.done = report.believes_fixed and not awaiting_review and not needs
        owner = self._blocker_owner(view, report.needs_owner)
        if awaiting_review:
            record.review_owner = owner
            checks = ", ".join(
                f"{patch.repository} {patch.revision[:12]} ({patch.check}"
                f"{' on main ' + patch.main[:12] if patch.main else ''})" for patch in awaiting_review)
            needs = (f"Review assignment for {owner}: {checks}. Run the affected tests and record the result before release. "
                     f"See adw_machine_continue.py --reviews for branches and workspaces. {needs}").strip()
        elif record.done:
            needs = "Independently verify the result and attach the evidence."
        record.found, record.next_step = finding, needs
        self._ledger.save(ledger)
        if not needs:
            self._desk.release(request_id, finding[:600])
            return ContinuationOutcome(idle=idle, request_id=request_id, note="released for bounded retry")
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
