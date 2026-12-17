"""One pass of the mirror: what ended since the last pass, and what stopped without ending.

Every failure gets an n8n execution of its own, which ends failed. The same failure again within the hour is
counted and shown with the next one, so a check that fails every two minutes for a day is 24 red executions and
not 720. A success that did something gets its own; one that only looked is counted into a half-hourly execution.

The place in the trace moves only after n8n has taken the run, and it is saved after every post. So an n8n that is
down costs a delay and never a run.
"""
from __future__ import annotations

from .interfaces import IClock, IIncidentReader, IN8n, IProcessTable, IRunSource, IStateStore, N8nUnavailable
from .lanes import is_routine
from .models import Beat, MirrorState, OpenFailure, PassReport, TracedRun
from .present import beat, safe, signature, stamp

FIRST_LOOK = 3600                       # the first pass on a machine goes back one hour
REPEAT_EVERY = 3600                     # an unchanged failure is shown again this often
ROUTINE_EVERY = 1800
PER_PASS = 40                           # executions one pass may start
SCAN = 400                              # endings one pass reads
GRACE = 120                             # a run this young may simply not have recorded itself yet
FORGET = 86400                          # a failure not seen for a day is over
KEEP = 300                              # unfinished runs and failure ids remembered


class Mirror:
    def __init__(self, machine: str, root: str, source: IRunSource, incidents: IIncidentReader,
                 processes: IProcessTable, n8n: IN8n, store: IStateStore, clock: IClock) -> None:
        self._machine, self._root, self._source, self._incidents = machine, root, source, incidents
        self._processes, self._n8n, self._store, self._clock = processes, n8n, store, clock

    def run(self) -> PassReport | None:
        """None when another pass is at work."""
        with self._store.only_one() as mine:
            if not mine:
                return None
            state, report, now = self._store.load(), PassReport(), self._clock.now()
            if state.seq is None:
                state = MirrorState(seq=0, since=now - FIRST_LOOK, routine_since=now)
            state.last_pass = now
            self._settle(state, now)
            try:
                self._n8n.alive()
                self._endings(state, report)
                self._never_finished(state, report)
                self._routine(state, report)
                state.last_ok, state.last_error = self._clock.now(), ""
            except N8nUnavailable as error:
                report.error = state.last_error = safe(str(error))
            self._store.save(state)
            return report

    def _settle(self, state: MirrorState, now: float) -> None:
        if self._source.newest_seq() < (state.seq or 0):         # the trace file was started again
            state.seq = 0
        # An incident's run never comes back to recover, so an old failure is not open for ever.
        state.failures = {label: f for label, f in state.failures.items() if now - f.posted_at < FORGET}

    # -- what ended ----------------------------------------------------------------------------------------

    def _endings(self, state: MirrorState, report: PassReport) -> None:
        runs = self._source.ended_after(state.seq or 0, state.since, SCAN)
        report.backlog = len(runs) == SCAN
        for run in runs:
            if report.posted >= PER_PASS:
                report.backlog = True
                return
            before = report.posted
            if run.state == "succeeded":
                self._succeeded(run, state, report)
            else:
                self._failed(run, state, report)
            state.seq = run.seq
            if report.posted > before:
                self._store.save(state)

    def _succeeded(self, run: TracedRun, state: MirrorState, report: PassReport) -> None:
        failure = state.failures.get(run.label)
        if failure is not None:
            shown = self._beat(run, "succeeded")
            shown.recovered_after = failure.count
            shown.repeats, shown.repeat_adw_ids = len(failure.unposted), failure.unposted[-20:]
            self._post(shown, state, report)
            del state.failures[run.label]
        elif is_routine(run.label, str(run.outputs.get("state") or "")):
            self._count(run, state, "ok")
            report.routine += 1
        else:
            self._post(self._beat(run, "succeeded"), state, report)

    def _failed(self, run: TracedRun, state: MirrorState, report: PassReport) -> None:
        sign, now, known = signature(run), self._clock.now(), state.failures.get(run.label)
        same = known is not None and known.signature == sign
        if same and now - known.posted_at < REPEAT_EVERY:
            known.count += 1
            known.unposted = [*known.unposted, run.adw_id][-KEEP:]
            self._count(run, state, "failed")
            report.repeats += 1
            return
        shown = self._beat(run, "failed")
        if known is not None:
            shown.repeats, shown.repeat_adw_ids = len(known.unposted), known.unposted[-20:]
        self._post(shown, state, report)
        state.failures[run.label] = OpenFailure(adw=run.adw, signature=sign, posted_at=now,
                                                count=known.count + 1 if known else 1)
        while len(state.failures) > KEEP:
            del state.failures[next(iter(state.failures))]

    # -- what never ended -----------------------------------------------------------------------------------

    def _never_finished(self, state: MirrorState, report: PassReport) -> None:
        for run in self._source.running(state.since, self._clock.now() - GRACE):
            if report.posted >= PER_PASS:
                return
            if run.object_id in state.unfinished or (run.pid and self._processes.running(run.pid)):
                continue
            self._post(self._beat(run, "unfinished"), state, report, unfinished=run.object_id)

    # -- the rest ------------------------------------------------------------------------------------------

    def _routine(self, state: MirrorState, report: PassReport) -> None:
        now = self._clock.now()
        if now - state.routine_since < ROUTINE_EVERY:
            return
        runs = sum(row.get("ok", 0) + row.get("failed", 0) for row in state.routine.values())
        shown = Beat(machine=self._machine, lane="routine", outcome="succeeded", adw="routine",
                     title=f"{self._machine} routine: {runs} quiet runs", started=stamp(state.routine_since),
                     ended=stamp(now), seconds=round(now - state.routine_since, 1), routine=state.routine,
                     line=f"{runs} runs had nothing to show; {len(state.failures)} failure(s) still open")
        self._n8n.post(shown)
        state.routine, state.routine_since = {}, now
        state.posted += 1
        self._store.save(state)

    def _count(self, run: TracedRun, state: MirrorState, how: str) -> None:
        row = state.routine.setdefault(run.adw, {"ok": 0, "failed": 0})
        row[how] += 1
        row["last_adw_id"], row["last_at"] = run.adw_id, stamp(run.ended_at)

    def _beat(self, run: TracedRun, outcome: str) -> Beat:
        incident = None
        if run.adw == "supervise":
            found = run.line.split(":")[0].removeprefix("incident ").strip()       # a drill names its own
            incident = self._incidents.view(run.label.split(" ")[-1]) or self._incidents.view(found)
        return beat(self._machine, run, outcome, incident, self._root)

    def _post(self, shown: Beat, state: MirrorState, report: PassReport, unfinished: str = "") -> None:
        self._n8n.post(shown)
        report.posted += 1
        state.posted += 1
        if unfinished:
            state.unfinished = [*state.unfinished, unfinished][-KEEP:]
