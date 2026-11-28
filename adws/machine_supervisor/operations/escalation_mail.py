"""EG is mailed when a Gateway request escalates (10 minutes without progress). The Gateway itself never mails.

One mail per pass naming everything newly escalated. A request is named again only after it has moved, stalled
again and 6 hours have passed. What was already escalated at the very first run is noted and not mailed: the
daily summary covers it. No model, and nothing is written to the Gateway.
"""
from __future__ import annotations

from datetime import timedelta

from ..interfaces import IClock, IEscalationLedger, ILock, IMailer, IRequestSummaries, IRunLog
from ..models import EscalationMailed, Mail

AGAIN_AFTER = timedelta(hours=6)
PER_DAY = 12
NAMED = 10


class EscalationMail:
    def __init__(self, source: IRequestSummaries, ledger: IEscalationLedger, mailer: IMailer, lock: ILock,
                 clock: IClock, log: IRunLog) -> None:
        self._source, self._ledger, self._mailer = source, ledger, mailer
        self._lock, self._clock, self._log = lock, clock, log

    def run(self) -> str:
        """One line saying how the mail went; empty when none was due."""
        with self._lock.hold("escalations") as mine:
            if not mine:
                return ""
            views = [v for v in self._source.summaries() if v.get("timer") == "escalated"]
            ledger, now = self._ledger.load(), self._clock.now()
            ledger.mails = [at for at in ledger.mails if now - at < timedelta(days=1)]
            fresh = []
            for view in views:
                before = ledger.mailed.get(view["request_id"])
                if before is None or (before.progress_at != view.get("last_progress_at") and now - before.at >= AGAIN_AFTER):
                    fresh.append(view)
            if ledger.started and (not fresh or len(ledger.mails) >= PER_DAY):
                return ""
            for view in fresh:
                ledger.mailed[view["request_id"]] = EscalationMailed(progress_at=int(view.get("last_progress_at") or 0), at=now)
            if not ledger.started:
                ledger.started = True
                self._ledger.save(ledger)
                self._log.line(f"escalations: {len(fresh)} already escalated, noted without mail")
                return ""
            ledger.mails.append(now)
            self._ledger.save(ledger)                   # an unsent mail is held in the outbox, never remade
            receipt = self._mailer.send(self._write(fresh))
            how = f"sent via {receipt.via}" if receipt.sent else f"held: {receipt.detail[:300]}"
            self._log.line(f"escalation mail for {', '.join(v['request_id'] for v in fresh)}: {how}")
            return how

    def _write(self, fresh: list[dict]) -> Mail:
        lines = []
        for view in fresh[:NAMED]:
            lines.append(f"* {str(view.get('title'))[:90]} ({view['request_id']})")
            lines.append(f"  {view.get('phase')}, no progress for {view.get('since_progress')}")
            lines.append(f"  Next: {str(view.get('next_action') or view.get('blocked_on') or 'none named')[:240]}")
        if len(fresh) > NAMED:
            lines.append(f"...and {len(fresh) - NAMED} more.")
        lines += ["", "Nothing was submitted, resent, printed or closed."]
        one = str(fresh[0].get("title"))[:60]
        subject = f"[Bridge ESCALATED] {one}" if len(fresh) == 1 else f"[Bridge ESCALATED] {len(fresh)} requests"
        return Mail(subject=subject, body="\n".join(lines))
