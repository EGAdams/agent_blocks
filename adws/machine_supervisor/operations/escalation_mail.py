"""EG is mailed when a Gateway request escalates (3 minutes without progress). The Gateway itself never mails.

One mail per pass naming everything newly escalated. A request is named again only after it has moved, stalled
again and 6 hours have passed. What was already escalated at the very first run is noted and not mailed: the
daily summary covers it. No model, and nothing is written to the Gateway.

The mail is held in the outbox under a persistent notification id BEFORE the ledger records it as mailed, and
taken out of the outbox only once it was sent (defect I of the 2026-12-10 reliability repair: the ledger used to
say "mailed" before anything durable held the mail, so a crash in between lost it for good). It is sent only
under the "mail" lock and only while still held, the same rule as the flush, so it is never sent twice by two
senders at once. A crash between a send and its drop can still repeat it once on the next flush: at least once,
never lost.
"""
from __future__ import annotations

import hashlib
from datetime import timedelta

from ..interfaces import IClock, IEscalationLedger, ILock, IMailer, IOutbox, IRequestSummaries, IRunLog
from ..models import EscalationMailed, Mail

AGAIN_AFTER = timedelta(hours=6)
PER_DAY = 12
NAMED = 10
MAIL_LOCK = "mail"                                    # the lock adw_machine_mail.py --flush holds while it sends


class EscalationMail:
    def __init__(self, source: IRequestSummaries, ledger: IEscalationLedger, mailer: IMailer, lock: ILock,
                 clock: IClock, log: IRunLog, outbox: IOutbox | None = None) -> None:
        self._source, self._ledger, self._mailer = source, ledger, mailer
        self._lock, self._clock, self._log, self._outbox = lock, clock, log, outbox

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
            mail = self._write(fresh)
            key = self._outbox.hold(mail) if self._outbox is not None else None     # durable before "mailed"
            ledger.mails.append(now)
            self._ledger.save(ledger)
            how = self._send(mail, key)
            self._log.line(f"escalation mail for {', '.join(v['request_id'] for v in fresh)}: {how}")
            return how

    def _send(self, mail: Mail, key: str | None) -> str:
        """Send a held mail under the same "mail" lock the flush takes, and only while it is still held, so this
        pass and a flush (from the watch or the watchdog) can never both send it."""
        if key is None:
            receipt = self._mailer.send(mail)
            return f"sent via {receipt.via}" if receipt.sent else f"held: {receipt.detail[:300]}"
        with self._lock.hold(MAIL_LOCK) as mine:
            if not mine:
                return "held: a flush is sending held mail now and will send this one"
            if all(held != key for held, _ in self._outbox.pending()):
                return "already sent by a flush"
            receipt = self._mailer.send(mail)
            if receipt.sent:
                self._outbox.drop(key)
            return f"sent via {receipt.via}" if receipt.sent else f"held: {receipt.detail[:300]}"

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
        named = ",".join(sorted(f"{v['request_id']}@{v.get('last_progress_at')}" for v in fresh))
        return Mail(subject=subject, body="\n".join(lines),
                    notification_id="esc-" + hashlib.sha256(named.encode()).hexdigest()[:32])
