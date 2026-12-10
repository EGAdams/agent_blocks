"""Idle requests get one look. A request with nothing executing is checked once per stall by this machine's
supervisor (look-only), and once a day everything still idle goes to EG in one mail.

Nothing here writes to the Gateway, resends a task or prints. A request that moves and stalls again is a new
stall. Runs are bounded per pass and per day, so a long list cannot burn the subscription.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from supervisor_audit.classify import classify

from ..interfaces import (IClock, IFollowUpLedger, ILock, IMailer, IOpenRequests, IRequestChecker, IRunLog)
from ..models import FollowUp, FollowUpLedger, FollowUpOutcome, Mail
from .locks import request_lock

IDLE = ("abandoned", "never_started", "awaiting_read", "step_failed")
MIN_QUIET_HOURS = 0.5
PER_PASS = 3
PER_DAY = 12
ATTEMPTS = 2
MAIL_HOUR = 8                   # local time: the daily summary goes from this hour, once the checks are in
MAIL_LATEST = 12                # ...and from this hour whether or not they are
MAILED_AT_MOST = 12


class IdleFollowUp:
    def __init__(self, source: IOpenRequests, checker: IRequestChecker, ledger: IFollowUpLedger, mailer: IMailer,
                 lock: ILock, clock: IClock, log: IRunLog) -> None:
        self._source, self._checker, self._ledger, self._mailer = source, checker, ledger, mailer
        self._lock, self._clock, self._log = lock, clock, log

    def run(self) -> FollowUpOutcome:
        with self._lock.hold("followup") as mine:
            if not mine:
                return FollowUpOutcome(open=0, idle=0, mailed="another pass is running", state="busy")
            views = self._source.open_requests()
            idle = []
            for view in views:
                if view.get("phase") == "recovering":                  # being worked right now
                    continue
                finding = classify(view)
                if finding.actual in IDLE and finding.quiet_hours >= MIN_QUIET_HOURS:
                    idle.append((f"{view['request_id']}@{view.get('last_progress_at')}", view, finding))
            idle.sort(key=lambda item: item[2].quiet_hours)          # the freshest stall is the likeliest to be saved
            ledger = self._ledger.load()
            outcome = FollowUpOutcome(open=len(views), idle=len(idle))
            self._check(idle, ledger, outcome)
            self._summarise(idle, views, ledger, outcome)
            return outcome

    def _check(self, idle: list, ledger: FollowUpLedger, outcome: FollowUpOutcome) -> None:
        for key, view, finding in idle:
            now = self._clock.now()
            ledger.runs = [at for at in ledger.runs if now - at < timedelta(days=1)]
            if len(outcome.checked) >= PER_PASS or len(ledger.runs) >= PER_DAY:
                return
            earlier = ledger.records.get(key)
            if self._settled(earlier):
                continue
            with self._lock.hold(request_lock(finding.request_id)) as free:
                if not free:                         # the continuation is working this one right now
                    continue
                if not self._check_one(key, view, finding, earlier, ledger, now, outcome):
                    return                           # a usage limit or outage: stop this pass

    def _check_one(self, key: str, view: dict, finding, earlier: FollowUp | None, ledger: FollowUpLedger,
                   now: datetime, outcome: FollowUpOutcome) -> bool:
        """One check of one idle request. False when the agent did not answer."""
        ledger.runs.append(now)
        record = FollowUp(request_id=finding.request_id, title=finding.title, checked_at=now,
                          attempts=earlier.attempts + 1 if earlier else 1)
        ledger.records[key] = record
        self._ledger.save(ledger)                                # counted before the run: a crash is an attempt
        report = self._checker.check(view, finding.quiet_hours)
        record.done = report.reached and not report.error
        record.found, record.next_step, record.error = report.diagnosis, report.needs, report.error
        self._ledger.save(ledger)
        outcome.checked.append(finding.request_id)
        self._log.line(f"followup {finding.request_id}: " + (record.found[:200] if record.done else
                                                              f"no answer: {record.error[:200]}"))
        return record.done

    @staticmethod
    def _settled(record: FollowUp | None) -> bool:
        return record is not None and (record.done or record.attempts >= ATTEMPTS)

    def _summarise(self, idle: list, views: list, ledger: FollowUpLedger, outcome: FollowUpOutcome) -> None:
        local: datetime = self._clock.now().astimezone()
        today = local.date().isoformat()
        if not idle or local.hour < MAIL_HOUR or ledger.mailed_on == today:
            return
        waiting = any(not self._settled(ledger.records.get(key)) for key, _, _ in idle)
        if waiting and local.hour < MAIL_LATEST and len(ledger.runs) < PER_DAY:
            return
        blocked = sum(bool(view.get("blocked_on")) for view in views)
        lines = [f"{len(views)} requests are open: {len(idle)} idle (nothing executing), {blocked} blocked.", ""]
        for key, _, finding in idle[:MAILED_AT_MOST]:
            record = ledger.records.get(key)
            lines.append(f"* {finding.title[:90]} ({finding.request_id}, quiet {finding.quiet_hours:g} h)")
            if record and record.done:
                lines.append(f"  Found: {record.found[:300]}")
                lines.append(f"  Next: {record.next_step[:200] or 'none named'}")
            else:
                lines.append("  Not checked yet.")
        if len(idle) > MAILED_AT_MOST:
            lines.append(f"...and {len(idle) - MAILED_AT_MOST} more.")
        lines += ["", "These are read-only checks. Nothing was submitted, resent, printed or closed."]
        receipt = self._mailer.send(Mail(subject=f"[Machine Supervisor] {len(idle)} idle requests, {today}",
                                         body="\n".join(lines)))
        ledger.mailed_on = today                                     # an unsent mail is held in the outbox, not remade
        self._ledger.save(ledger)
        outcome.mailed = f"sent via {receipt.via}" if receipt.sent else f"held: {receipt.detail[:300]}"
        self._log.line(f"followup daily summary: {outcome.mailed}")
