"""What one queued task is doing, line by line: the post office's live event log, read for that task only.

The same log and the same reader the Object Debugger uses (live_activity), so the same secret filter applies.
A waiting task has done nothing yet, so what it is comes along too: sender, receiver, kind and its (filtered) text.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

_MEMORY = Path(__file__).resolve().parents[2] / "lancedb_memory"
if str(_MEMORY) not in sys.path:
    sys.path.append(str(_MEMORY))

from agent_bridge_worker.redaction import SecretScanner          # noqa: E402
from agent_comms.live_output import ENV_SECRET, WITHHELD           # noqa: E402
from live_activity.agent_source import PostOfficeEventSource      # noqa: E402

TASK_ID = re.compile(r"\d{8}T\d{6}Z_[0-9a-f]{8}_from_[a-z][a-z0-9-]*")
NAME = re.compile(r"[A-Za-z0-9_-]{1,200}")
LOOK_BACK = 4_000_000          # bytes of log read when a row is first opened
MOST = 400                     # lines kept from one look
TEXT = 2000                    # characters of a task's own words
JWT = re.compile(r"eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.")


class TaskActivity:
    def __init__(self, post_office: Path, handoffs: Path) -> None:
        self._post_office, self._handoffs = Path(post_office), Path(handoffs)

    def read(self, name: str, after: int | None) -> dict:
        """`name` is a queue file's name. Raises ValueError for anything that does not name a task."""
        found = TASK_ID.search(name) if NAME.fullmatch(name or "") else None
        if not found:
            raise ValueError("that is not a task")
        task, source = found.group(0), PostOfficeEventSource(self._post_office, "DAD")
        first_look = after is None
        if first_look:
            log = self._post_office / "events.jsonl"
            after = max(0, log.stat().st_size - LOOK_BACK) if log.is_file() else 0
        cursor, lines = after, {}
        while True:
            events, moved = source.read(cursor)
            for e in events:
                if e.task_id == task:
                    lines[(e.at, e.kind, e.message)] = {"at": e.at, "text": e.message, "state": e.state}
            if moved <= cursor:
                break
            cursor = moved
        return {"task": task, "cursor": cursor, "lines": list(lines.values())[-MOST:],
                "about": self._about(name) if first_look else None}

    def _about(self, name: str) -> dict | None:
        """What the queue file asks for, and why it failed if it did. `name` has been checked: no path or pattern
        characters. A copy that carries a failure reason wins over one that does not."""
        found = None
        for root in (self._post_office / "mailboxes", self._handoffs):
            for path in sorted(root.rglob(f"{name}.json")) if root.is_dir() else []:
                try:
                    asked = json.loads(path.read_text(encoding="utf-8"))
                    about = {"from": str(asked.get("sender", ""))[:60], "to": str(asked.get("recipient", ""))[:60],
                             "kind": str(asked.get("task_type", ""))[:40], "text": _shown(asked.get("text")),
                             "error": _shown(asked.get("error"))}
                except (OSError, ValueError, AttributeError):
                    continue
                if found is None or (about["error"] and not found["error"]):
                    found = about
        return found


def _shown(value: object) -> str:
    """A task's own words, bounded; withheld whole if anything in them looks like a credential."""
    text = str(value or "")
    if SecretScanner().found(text) or ENV_SECRET.search(text) or JWT.search(text):
        return WITHHELD
    return text if len(text) <= TEXT else text[:TEXT] + f"… ({len(text) - TEXT} more characters)"
