"""A supervisor agent's steps, written while it works into the post office's event log -- the one live channel the
Object Debugger already reads (adw_live_activity.py). Same event names and the same secret filter as a post-office
worker; local only (`task.output` never leaves the machine through the Bridge)."""
from __future__ import annotations

import re
from pathlib import Path

from agent_bridge_worker.redaction import SecretScanner
from agent_comms.adapters.event_log import JsonlEventLog
from agent_comms.live_output import MAX_OUTPUT, clean, event_name
from agent_comms.models import TaskEvent

JWT = re.compile(r"eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.")


class PostOfficeSteps:
    """IStepSink. `adw_id` is set by the ADW that owns this run. Never raises: showing a step never stops work."""

    def __init__(self, log: Path, agent: str) -> None:
        self._log, self._agent, self.adw_id = JsonlEventLog(log), agent, ""
        self._shown: dict[str, int] = {}

    def step(self, task: str, phase: str, message: str) -> None:
        if not task:
            return
        count = self._shown[task] = self._shown.get(task, 0) + 1
        if count > MAX_OUTPUT and phase not in ("finished", "error"):
            return
        try:
            scanner = SecretScanner()
            said = clean(message, lambda text: scanner.found(text) or JWT.search(text))
            self._log.notify(TaskEvent(name=event_name(phase), task_id=task, agent=self._agent,
                                       details={"phase": phase, "message": said, "adw_id": self.adw_id}))
        except Exception:                                          # noqa: BLE001
            pass


class NoSteps:
    adw_id = ""

    def step(self, task: str, phase: str, message: str) -> None:
        return None
