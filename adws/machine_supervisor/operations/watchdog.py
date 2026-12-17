"""The Level-3 watchdog: code that watches the supervisor's own machinery, run by a systemd user timer.

Level 1 is the cron watch (adw_machine_watch.py), Level 2 the supervisor agents it wakes. Neither can notice that
the cron watch itself stopped, that a supervisor ADW is hung holding a lock every later run needs, or that the
Bridge worker unit died -- and the supervisor agent may not run `systemctl restart` (its Bash guard forbids it). So
this is code with no model, on a different scheduler (a systemd timer, not cron), with its own lock.

Each run does three things, in this order, and keeps what it did in watchdog_state.json:

  locks   a lock held longer than its limit by a supervisor ADW (`adw_machine_` in its command line) is that
          ADW hung: SIGTERM, and SIGKILL on the next run if the same pid still holds it. A holder that is not a
          supervisor ADW is never touched. The hung ADW is stopped with the processes it started (its claude or
          codex run): its process group when it leads one, as a detached spawn does, otherwise it and its
          descendants. No other lock, request or task is touched.
  units   a unit in `watchdog.units` that systemd reports *failed* is reset and restarted, then looked at again
          after `settle_seconds`. Exit status 78 is a worker refusing its configuration: restarting cannot fix
          it, so it is left alone and reported. Dad also checks poll and task heartbeats.
          A unit stopped cleanly (inactive) is somebody's choice: left alone and reported once.
  watch   the cron watch finished longer ago than `watch_minutes`: run it once here and look again. A crontab
          without its line is reported with the exact line; the watchdog never edits a crontab.

Every restart and every stop counts against one budget per target -- `max_restarts` per `window_minutes` -- so a
unit that keeps dying is reported, not restarted forever. The budget is saved the moment it is spent, before the
action, so a run killed half way (its systemd timeout, a crash) still counted it. EG is mailed only for exceptions:
a failure or a recovery at most once per target per state per day, and something left alone (stopped on purpose,
not installed, exit 78) once until that target is healthy again -- each under a persistent notification id,
through the outbox and the usual flush. So one target can mail a "recovered", then a "failed", on the same day;
never the same news twice.
"""
from __future__ import annotations

import hashlib
import os
from datetime import timedelta
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..adapters.bridge_health import BridgeHealth

from ..interfaces import (IClock, ILock, ILockHolders, INudge, IOutbox, IProcesses, IRunLog, IUnitControl,
                          IWatchdogState, IWatchFreshness)
from ..models import LockHolder, Machine, Mail, WatchdogFinding, WatchdogState

RUNNING = {"active", "activating", "reloading", "deactivating"}
CONFIG_REFUSED = 78                     # EX_CONFIG: the worker's own "do not restart me" (RestartPreventExitStatus)


class Watchdog:
    def __init__(self, machine: Machine, units: IUnitControl, holders: ILockHolders, processes: IProcesses,
                 state: IWatchdogState, watch: IWatchFreshness, outbox: IOutbox, flush: INudge, lock: ILock,
                 clock: IClock, log: IRunLog, cron_line: str = "", bridge: BridgeHealth | None = None) -> None:
        self._bridge = bridge
        self._machine, self._spec = machine, machine.watchdog
        self._units, self._holders, self._processes = units, holders, processes
        self._state, self._watch, self._outbox, self._flush = state, watch, outbox, flush
        self._lock, self._clock, self._log, self._cron_line = lock, clock, log, cron_line

    def status(self) -> WatchdogState:
        """What the last run found; nothing is touched."""
        return self._state.load()

    def run(self) -> WatchdogState | None:
        """The state it saved, or None when another watchdog run holds the lock."""
        with self._lock.hold("watchdog") as mine:
            if not mine:
                return None
            state, now = self._state.load(), self._clock.now()
            window = timedelta(minutes=self._spec.window_minutes)
            state.restarts = {t: kept for t, at in state.restarts.items() if (kept := [a for a in at if now - a < window])}
            findings: list[WatchdogFinding] = []
            held = False
            for holder in self._holders.held():
                if holder.name == "watchdog" or holder.pid == os.getpid():
                    continue
                findings.append(self._lock_finding(holder, state))
            still = {f.target for f in findings if f.state == "recovering"}
            state.stopping = {t: pid for t, pid in state.stopping.items() if t in still}
            for unit in self._spec.units:
                findings.append(self._unit_finding(unit, state))
            findings.append(self._watch_finding(state))
            for finding in findings:
                if finding.state == "healthy":
                    state.notified.pop(finding.target, None)        # its next trouble is news again
                if finding.state in ("failed", "left_alone", "recovered"):
                    held = self._notify(finding, state) or held
            if held:
                self._flush.nudge()
            state.findings, state.last_run = findings, self._clock.now()
            self._state.save(state)
            for finding in findings:
                if finding.state != "healthy":
                    self._log.line(f"watchdog: {finding.target} {finding.state}: {finding.detail}")
            return state

    # -- locks ---------------------------------------------------------------------------------------------------
    def _limit(self, name: str) -> int | None:
        limits = self._spec.lock_minutes
        if name in limits:
            return limits[name]
        prefixes = [p for p in limits if p.endswith("-") and name.startswith(p)]
        return limits[max(prefixes, key=len)] if prefixes else None

    def _lock_finding(self, holder: LockHolder, state: WatchdogState) -> WatchdogFinding:
        target = f"lock:{holder.name}"
        held_for = self._clock.now() - holder.since
        minutes = int(held_for.total_seconds() // 60)
        limit = self._limit(holder.name)
        if limit is None or held_for <= timedelta(minutes=limit):
            return WatchdogFinding(target=target, state="healthy", detail=f"pid {holder.pid}, {minutes} min")
        if not self._processes.alive(holder.pid):
            return WatchdogFinding(target=target, state="healthy", detail=f"pid {holder.pid} has just ended")
        if "adw_machine_" not in holder.command:
            return WatchdogFinding(target=target, state="left_alone",
                                   detail=f"held {minutes} min by pid {holder.pid}, which is not a supervisor ADW "
                                          f"({holder.command[:80] or 'command unknown'}); not touched")
        force = state.stopping.get(target) == holder.pid
        if not force and not self._spend(target, state):
            return self._exhausted(target, state, f"pid {holder.pid} holds it {minutes} min")
        state.stopping[target] = holder.pid
        self._state.save(state)
        self._processes.stop(holder.pid, force)
        self._clock.sleep(min(self._spec.settle_seconds, 5))
        signal = "SIGKILL" if force else "SIGTERM"
        if not self._processes.alive(holder.pid):
            state.stopping.pop(target, None)
            return WatchdogFinding(target=target, state="recovered",
                                   detail=f"{signal} to hung pid {holder.pid} after {minutes} min (limit {limit}); "
                                          f"it ended: {holder.command[:120]}")
        return WatchdogFinding(target=target, state="recovering" if not force else "failed",
                               detail=f"{signal} to hung pid {holder.pid} after {minutes} min; still alive"
                                      + ("" if force else ", SIGKILL next run"))

    # -- units ---------------------------------------------------------------------------------------------------
    def _unit_finding(self, unit: str, state: WatchdogState) -> WatchdogFinding:
        target = f"unit:{unit}"
        status = self._units.look(unit)
        if status.loaded == "not-found":
            return WatchdogFinding(target=target, state="left_alone",
                                   detail="no such user unit is installed here; install it, or take it out of this "
                                          "machine's watchdog.units in machines.json")
        monitored = self._bridge is not None and unit == self._bridge.lane.unit
        if monitored and self._bridge.hold.exists():
            return WatchdogFinding(target=target, state="left_alone", detail="supervisor_hold set")
        if monitored and status.active == "active":
            return self._bridge_finding(unit, status.pid, state)
        if monitored and status.active in RUNNING:
            return WatchdogFinding(target=target, state="recovering", detail=status.active)
        if status.active in RUNNING:
            return WatchdogFinding(target=target, state="healthy", detail=status.active)
        if status.active == "inactive":
            return WatchdogFinding(target=target, state="left_alone",
                                   detail="stopped cleanly (inactive): somebody's choice, not restarted")
        if status.active != "failed":
            return WatchdogFinding(target=target, state="failed", detail=f"systemd says {status.active!r}")
        if status.exit_status == CONFIG_REFUSED:
            return WatchdogFinding(target=target, state="left_alone",
                                   detail="exited 78: EG must verify the configured worker token and gateway pin before restart")
        if monitored:
            if status.result == "start-limit-hit":
                return WatchdogFinding(target=target, state="failed",
                                       detail="EG: inspect machine worker crash loop before resetting systemd start limit")
            return self._bridge_finding(unit, status.pid, state, crashed=True)
        if not self._spend(target, state):
            return self._exhausted(target, state, f"failed ({status.result}, exit {status.exit_status})")
        ran = self._units.restart(unit)
        self._clock.sleep(self._spec.settle_seconds)
        after = self._units.look(unit)
        if after.active in ("active", "activating", "reloading"):
            return WatchdogFinding(target=target, state="recovered",
                                   detail=f"was failed ({status.result}, exit {status.exit_status}); restarted, now "
                                          f"{after.active}")
        return WatchdogFinding(target=target, state="failed",
                               detail=f"failed ({status.result}, exit {status.exit_status}); restart "
                                      f"{'ran' if ran.ok else 'refused: ' + ran.said[:120]}, still {after.active}")

    def _bridge_finding(self, unit: str, pid: int, state: WatchdogState, crashed: bool = False) -> WatchdogFinding:
        monitor = self._bridge
        target = f"unit:{unit}"

        def finding(status, detail):
            return WatchdogFinding(target=target, state=status, detail=detail)

        if not crashed:
            first = monitor.check(pid, self._clock.now())
            if not first.restart:
                return finding("failed" if first.failed else "recovering" if first.pending or first.retrying else "healthy", first.detail)
        # Serialize with the entire claim-through-publish interval and recheck
        # both PID and evidence before charging the persistent restart budget.
        try:
            with monitor.gate() as mine:
                if not mine:
                    return finding("recovering", "task drain holds the claim lock, retry next pass")
                current = self._units.look(unit)
                if (current.pid != pid or current.active != ("failed" if crashed else "active")
                        or current.exit_status == CONFIG_REFUSED or monitor.hold.exists()):
                    return finding("recovering", "worker changed or held, restart deferred")
                reason = f"worker failed ({current.result}, exit {current.exit_status})"
                if not crashed:
                    check = monitor.check(pid, self._clock.now())
                    if not check.restart:
                        return finding("recovering", f"poll changed, restart deferred: {check.detail}")
                    reason = check.detail
                if not self._spend(target, state):
                    return self._exhausted(target, state, reason + ". EG: inspect worker journal and registration")
                self._log.line(f"watchdog: {target} restarting: {reason}")
                ran = self._units.restart(unit)
        except OSError as exc:
            return finding("failed", f"EG: verify machine claim lock and cache permissions ({type(exc).__name__})")
        self._clock.sleep(self._spec.settle_seconds)
        after = self._units.look(unit)
        if not ran.ok or after.active != "active" or not after.pid or after.pid == pid:
            return finding("failed", f"{reason}. Restart unverified ({after.active}, exit {after.exit_status}). "
                           "EG: inspect journalctl --user -u agent-bridge-worker-machine")
        proof = monitor.check(after.pid, self._clock.now())
        if proof.restart or proof.failed or proof.pending or proof.retrying:
            return finding("recovering" if proof.pending else "failed",
                           f"{reason}. Restart awaiting proof: {proof.detail}. EG: check worker journal if persistent")
        return finding("recovered", f"{reason}. New heartbeat: {proof.detail}")

    # -- the cron watch ------------------------------------------------------------------------------------------
    def _watch_finding(self, state: WatchdogState) -> WatchdogFinding:
        limit = self._spec.watch_minutes * 60
        age = self._watch.age()
        if age is not None and age <= limit:
            return WatchdogFinding(target="watch", state="healthy", detail=f"last finished {int(age // 60)} min ago")
        missing = "" if self._watch.scheduled() else (
            f" and crontab has no line for it; add: {self._cron_line or 'the adw_machine_watch.py line'}")
        if not self._spend("watch", state):
            return self._exhausted("watch", state, f"stale{missing}")
        ran = self._watch.run_once()
        after = self._watch.age()
        before = "never" if age is None else f"{int(age // 60)} min ago"
        if after is not None and after <= limit and not missing:
            return WatchdogFinding(target="watch", state="recovered",
                                   detail=f"last finished {before}; ran it once here, it finished")
        return WatchdogFinding(target="watch", state="failed",
                               detail=f"last finished {before}; one run here "
                                      f"exited {ran.code} but it is still stale{missing}")

    # -- budget and mail -----------------------------------------------------------------------------------------
    def _spend(self, target: str, state: WatchdogState) -> bool:
        spent = state.restarts.setdefault(target, [])
        if len(spent) >= self._spec.max_restarts:
            return False
        spent.append(self._clock.now())
        self._state.save(state)             # before acting: a run killed mid-way still counted this one
        return True

    def _exhausted(self, target: str, state: WatchdogState, what: str) -> WatchdogFinding:
        return WatchdogFinding(target=target, state="failed",
                               detail=f"{what}; already acted {len(state.restarts.get(target, []))} times in "
                                      f"{self._spec.window_minutes} min, so it is left for a person (no restart storm)")

    def _notify(self, finding: WatchdogFinding, state: WatchdogState) -> bool:
        # A failure or a recovery is news once a day; something left alone (stopped on purpose, not installed,
        # refusing its configuration) is news once, until the target is healthy again.
        digest = hashlib.sha256(f"{finding.target}|{finding.state}".encode()).hexdigest()[:10]
        prefix = f"wd-{self._machine.name.lower()}-{digest}-"
        before = state.notified.get(finding.target, "")
        if finding.state == "left_alone":
            if before.startswith(prefix):
                return False                                    # this episode was already told
            notification = prefix + self._clock.now().strftime("%Y%m%d-%H%M")    # the episode's own id
        else:
            notification = prefix + self._clock.now().strftime("%Y%m%d")
            if before == notification:
                return False
        word = {"failed": "NEEDS A PERSON", "left_alone": "left alone", "recovered": "recovered"}[finding.state]
        self._outbox.hold(Mail(
            subject=f"[{self._machine.name} watchdog] {finding.target}: {word}",
            body=(f"The Level-3 watchdog on {self._machine.name} ({self._machine.hostname}) found:\n\n"
                  f"  {finding.target}: {finding.state}\n  {finding.detail}\n\n"
                  "No model ran. Its record: ~/.local/share/machine_supervisor/watchdog_state.json.\n"
                  "Read it: adws/adw_machine_watchdog.py --status"),
            notification_id=notification))
        state.notified[finding.target] = notification
        self._state.save(state)
        return True
