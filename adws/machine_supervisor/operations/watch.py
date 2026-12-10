"""The cron watch. No model, no mail of its own: it looks, counts, and wakes the supervisor when a check has
failed enough times in a row. Everything it wants said by mail goes into the outbox for the flush ADW.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta

from ..interfaces import (IClock, IConnection, IHandoffBoxes, IIncidentStore, ILock, IMachineCatalog, INudge, IOutbox, IProbe,
                          IRunLog, IWaker, IWatchState)
from ..models import Check, CheckCounter, CheckResult, Incident, Unresolved, WatchOutcome, WatchState
from . import letters
from .todo import interrupted_todos, queued_todos

LOCK = "watch"
SUPERVISOR = "supervisor"
# A handoff is in handoffs/outbox only while the run that posted it is carrying it; the longest carry (a help
# request, twice agent_timeout plus SSH) is well under an hour. One still there after this was orphaned: the run
# carrying it was killed or timed out before it could file it as sent or undelivered, and nothing carries it again.
STRANDED_AFTER = timedelta(hours=2)
STRANDED = "never carried: the run carrying it ended first (killed or timed out); kept here, not resent"


class Watch:
    def __init__(self, catalog: IMachineCatalog, probe: IProbe, state: IWatchState, incidents: IIncidentStore,
                 lock: ILock, clock: IClock, waker: IWaker, outbox: IOutbox, flush: INudge, todo_worker: INudge,
                 boxes: IHandoffBoxes, log: IRunLog, collect: INudge | None = None,
                 connection: IConnection | None = None) -> None:
        self._catalog, self._probe, self._state, self._incidents = catalog, probe, state, incidents
        self._lock, self._clock, self._waker, self._outbox = lock, clock, waker, outbox
        self._flush, self._todo_worker, self._boxes, self._log = flush, todo_worker, boxes, log
        self._collect, self._connection = collect, connection

    def look(self) -> list[CheckResult]:
        return [self._probe.look(check) for check in self._catalog.me().checks]

    def run(self, dry_run: bool = False) -> WatchOutcome:
        if dry_run:
            return WatchOutcome(results=self.look(), lines=["dry run: nothing saved, nobody woken"])
        with self._lock.hold(LOCK) as mine:
            if not mine:
                return WatchOutcome(results=[], lines=["another watch run is still going; this one did nothing"])
            results = self.look()
            state, now = self._state.load(), self._clock.now()
            checks = {check.name: check for check in self._catalog.me().checks}
            lines, due, back = [], [], []
            for result in results:
                if result.ok:
                    state.counters.pop(result.check, None)
                    if state.unresolved.pop(result.check, None) is not None:
                        back.append(result.check)
                    continue
                counter = state.counters.setdefault(result.check, CheckCounter(since=now))
                counter.fails += 1
                held = state.unresolved.get(result.check)
                if held is not None and held.until > now:
                    lines.append(f"{result.check}: failing, left alone until {held.until:%F %H:%M}Z ({held.incident})")
                    continue
                state.unresolved.pop(result.check, None)
                if counter.fails >= checks[result.check].threshold:
                    due.append(result)
                else:
                    lines.append(f"{result.check}: failing {counter.fails}/{checks[result.check].threshold} ({result.detail})")
            for name in [n for n in (*state.counters, *state.unresolved)
                         if n not in checks and not n.startswith("cron-")]:
                state.counters.pop(name, None)           # a check taken out of the table
                state.unresolved.pop(name, None)
            if back:
                self._outbox.hold(letters.recovered(self._catalog.me(), back))
                state.outbox_tried = None
                lines.append(f"{', '.join(back)}: passing again")
            incident = None
            offline = self._connection.problem() if due and self._connection is not None else ""
            if offline:                                  # counters stand, so the first run back online wakes her
                lines.append(f"{', '.join(r.check for r in due)}: failing during a network outage ({offline}); "
                             "the supervisor is woken once it is over, if still needed")
            elif due:
                incident, said = self._wake(state, [checks[r.check] for r in due], due, now)
                lines.append(said)
            self._nudges(state, now, woke=incident is not None, lines=lines)
            self._strand(now, lines)
            self._state.save(state)
            for line in lines:
                self._log.line(line)
            return WatchOutcome(results=results, incident=incident, lines=lines)

    def report(self, check: Check, failure: CheckResult) -> WatchOutcome:
        """A failure seen by something other than the watch (a wrapped cron job). Same wake rules, same lock."""
        for _ in range(10):
            with self._lock.hold(LOCK) as mine:
                if mine:
                    state, now = self._state.load(), self._clock.now()
                    held = state.unresolved.get(check.name)
                    if held is not None and held.until > now:
                        return WatchOutcome(results=[failure], lines=[f"{check.name}: failing, left alone until "
                                                                      f"{held.until:%F %H:%M}Z"])
                    incident, said = self._wake(state, [check], [failure], now)
                    self._state.save(state)
                    self._log.line(said)
                    return WatchOutcome(results=[failure], incident=incident, lines=[said])
            self._clock.sleep(1)
        return WatchOutcome(results=[failure], lines=[f"{check.name}: failing, but the watch lock stayed busy"])

    def _wake(self, state: WatchState, checks: list[Check], failures: list[CheckResult],
              now: datetime) -> tuple[str | None, str]:
        names = ", ".join(check.name for check in checks)
        policy, me = self._catalog.policy(), self._catalog.me()
        if self._lock.busy(SUPERVISOR):
            return None, f"{names}: failing; the supervisor is already awake, so it was not woken again"
        state.wakes = [at for at in state.wakes if at > now - timedelta(hours=24)]
        if len(state.wakes) >= policy.max_wakes_per_day:
            until = now + timedelta(minutes=policy.cooldown_minutes)
            for check in checks:
                state.unresolved[check.name] = Unresolved(incident="wake-limit", until=until)
            self._outbox.hold(letters.wake_limit(me, [c.name for c in checks], policy.max_wakes_per_day,
                                                 policy.cooldown_minutes / 60))
            state.outbox_tried = None
            return None, f"{names}: failing; wake limit of {policy.max_wakes_per_day} a day reached, mail held instead"
        incident = Incident(id=f"{now:%Y%m%dT%H%M%SZ}-{me.name.lower()}-{uuid.uuid4().hex[:6]}", machine=me.name,
                            opened_at=now, checks=checks, failures=failures)
        self._incidents.save(incident)
        state.wakes.append(now)
        self._waker.wake(incident.id)
        return incident.id, f"{names}: failing; supervisor woken for incident {incident.id}"

    def _strand(self, now: datetime, lines: list[str]) -> None:
        """An orphaned handoff is filed as undelivered, with why: a record, never resent (its asker is gone), and no
        longer shown as a message waiting on another machine's supervisor."""
        stranded = [e for e in self._boxes.box("outbox") if now - e.created_at > STRANDED_AFTER]
        for envelope in stranded:
            self._boxes.undelivered(envelope, STRANDED)
        if stranded:
            lines.append(f"{len(stranded)} handoff(s) left in the outbox by a run that ended filed as undelivered "
                         f"(not resent): {', '.join(e.id for e in stranded)}")

    def _nudges(self, state: WatchState, now: datetime, woke: bool, lines: list[str]) -> None:
        if self._collect is not None and self._catalog.collected():
            self._collect.nudge()                         # quiet: it logs only what it finds
        retry = timedelta(minutes=self._catalog.policy().mail_retry_minutes)
        if self._outbox.pending() and (state.outbox_tried is None or state.outbox_tried + retry <= now):
            state.outbox_tried = now
            self._flush.nudge()
            lines.append("held mail: trying to send it")
        # Not in a run that woke the supervisor: the todo worker could take the lock she needs first.
        if not woke and not self._lock.busy(SUPERVISOR):
            if queued_todos(self._boxes, now):
                self._todo_worker.nudge()
                lines.append("queued todos: worker started")
            elif interrupted_todos(self._boxes):          # its worker died holding it: resume it now, not next todo
                self._todo_worker.nudge()
                lines.append("interrupted todo: worker started to resume it")
