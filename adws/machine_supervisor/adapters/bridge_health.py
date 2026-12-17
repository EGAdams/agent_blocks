"""Read Dad's PID-bound poll record and the worker's successful lease renewals."""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from agent_bridge_worker.adapters.machine_poll import MachinePoll, claim_gate
from agent_bridge_worker.lanes import WorkerLane
from agent_bridge_worker.supervisor import HOLD_FILE, Limits


@dataclass(frozen=True)
class Health:
    detail: str
    restart: bool = False
    failed: bool = False
    pending: bool = False
    retrying: bool = False


class BridgeHealth:
    lane = WorkerLane(name="machine")

    def __init__(self, trace: Path, poll: Path = lane.poll_state_path, hold: Path = HOLD_FILE):
        self.trace, self.poll, self.hold = trace, poll, hold

    def gate(self):
        return claim_gate(self.poll)

    def _lease(self, pid: int, since: float) -> float:
        try:
            db = sqlite3.connect(f"file:{self.trace}?mode=ro", uri=True, timeout=2)
            try:
                row = db.execute("""SELECT max(e.at) FROM trace_objects o JOIN trace_events e USING(object_id)
                    WHERE o.kind='bridge.task_run' AND o.pid=? AND o.created_at>=? AND e.kind='heartbeat'""",
                                 (pid, since)).fetchone()
                return row[0] or since
            finally:
                db.close()
        except sqlite3.Error:
            return since

    def check(self, pid: int, now: datetime) -> Health:
        try:
            state = MachinePoll.model_validate_json(self.poll.read_bytes())
        except (ValueError, OSError):
            return Health("EG: inspect missing or invalid machine poll file and cache permissions", failed=True)
        if not pid or state.pid != pid or not state.checked_at or not state.checked_at.tzinfo:
            return Health(f"EG: verify worker startup, no matching heartbeat for PID {pid}", failed=True)
        start = state.checked_at.timestamp()
        prefix = f"PID {pid}, poll {state.checks}, {state.checked_at.isoformat()}"
        if state.phase == "working":
            beat = self._lease(pid, start)
            age = int(now.timestamp() - beat)
            if age > 180:
                return Health(f"{prefix}, no lease heartbeat for {age}s. EG: check running task and lease before intervention",
                              failed=True)
            return Health(f"{prefix}, working, lease heartbeat {age}s ago" if beat > start else
                          f"{prefix}, awaiting first lease heartbeat", pending=beat == start)
        if state.phase != "waiting" or not state.next_check_at or not state.next_check_at.tzinfo:
            return Health(f"{prefix}, no poll deadline. EG: inspect the worker mode", failed=True)
        late = (now - state.next_check_at).total_seconds()
        if late > Limits().waiting_grace_seconds:
            reason = f"poll overdue by {int(late)}s"
        elif state.outcome in ("offline", "slow_down"):
            return Health(f"{prefix}, gateway {state.outcome.value}. EG: check connectivity or gateway limits, respect backoff",
                          failed=True)
        elif state.outcome == "error":
            reason = f"{state.component} failed {state.errors} consecutive checks"
            if state.errors < 2:
                return Health(f"{prefix}, {reason}, retry scheduled", retrying=True)
        elif state.outcome in ("idle", "worked"):
            return Health(f"{prefix}, {state.outcome.value}")
        else:
            return Health(f"{prefix}, EG: inspect missing poll outcome", failed=True)
        if not state.guarded:
            return Health(f"{prefix}, {reason}. EG: verify idle and load guarded worker", failed=True)
        return Health(f"{prefix}, {reason}", restart=True)


class MonitoredUnitProbe:
    """Add poll and lease evidence to cron checks and Dad Computer status."""

    def __init__(self, base, units, monitor: BridgeHealth, clock):
        self.base, self.units, self.monitor, self.clock = base, units, monitor, clock

    def look(self, check):
        if check.scope != "user" or check.target != self.monitor.lane.unit:
            return self.base.look(check)
        from ..models import CheckResult
        unit = self.units.look(check.target)
        if unit.active != "active":
            return CheckResult(check=check.name, ok=False, detail=f"{unit.active}, exit {unit.exit_status}")
        health = self.monitor.check(unit.pid, self.clock.now())
        return CheckResult(check=check.name, ok=not (health.failed or health.restart or health.retrying),
                           detail=health.detail)
