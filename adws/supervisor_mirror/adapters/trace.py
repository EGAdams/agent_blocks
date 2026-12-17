"""IRunSource over the Object Trace's SQLite file, opened read-only: the mirror can never change what it copies."""
from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from pathlib import Path

from ..models import TracedRun

_OURS = "o.kind = 'adw.run' AND o.implementation = 'machine_supervisor'"
_OBJECT = "o.object_id, o.adw_id, o.label, o.task_id, o.created_at, o.pid, o.state, o.outputs, o.error"


class TraceRunSource:
    def __init__(self, path: Path) -> None:
        self._path = Path(path)

    def newest_seq(self) -> int:
        row = self._rows("SELECT MAX(seq) AS seq FROM trace_events", ())
        return int(row[0]["seq"] or 0) if row else 0

    def ended_after(self, seq: int, since: float, limit: int) -> list[TracedRun]:
        rows = self._rows(
            f"SELECT {_OBJECT}, e.seq, e.at AS ended_at, e.kind AS ending, e.message FROM trace_events e "
            f"JOIN trace_objects o ON o.object_id = e.object_id WHERE e.seq > ? AND e.at >= ? "
            f"AND e.kind IN ('succeeded', 'failed', 'cancelled') AND {_OURS} ORDER BY e.seq LIMIT ?",
            (seq, since, limit))
        return [self._run(row, row["ending"], row["message"], row["ended_at"], row["seq"]) for row in rows]

    def running(self, since: float, before: float) -> list[TracedRun]:
        rows = self._rows(f"SELECT {_OBJECT} FROM trace_objects o WHERE {_OURS} AND o.state = 'running' "
                          "AND o.created_at >= ? AND o.created_at < ? ORDER BY o.created_at LIMIT 500",
                          (since, before))
        return [self._run(row, "running", "", None, 0) for row in rows]

    def _rows(self, sql: str, args: tuple) -> list[sqlite3.Row]:
        if not self._path.exists():                              # no supervisor ADW has run here yet
            return []
        with closing(sqlite3.connect(f"file:{self._path}?mode=ro", uri=True, timeout=10)) as db:
            db.row_factory = sqlite3.Row
            return db.execute(sql, args).fetchall()

    @staticmethod
    def _run(row: sqlite3.Row, state: str, message: str, ended_at: float | None, seq: int) -> TracedRun:
        error, outputs = (_object(row[name]) for name in ("error", "outputs"))
        where = error.get("where") or []
        return TracedRun(object_id=row["object_id"], adw_id=row["adw_id"] or row["object_id"].split(":")[-1],
                         label=row["label"] or "unknown", task_id=row["task_id"], created_at=row["created_at"],
                         ended_at=ended_at, pid=row["pid"], state=state, line=message or "",
                         error_type=str(error.get("type") or ""),
                         where=[str(step) for step in (where if isinstance(where, list) else [where])],
                         outputs=outputs, seq=seq)


def _object(text: str | None) -> dict:
    try:
        value = json.loads(text) if text else {}
    except ValueError:
        return {}
    return value if isinstance(value, dict) else {}
