"""IIncidentReader over the supervisor's own incident files."""
from __future__ import annotations

import json
import re
from pathlib import Path

from ..models import IncidentView, Rung
from ..present import PROSE, safe

_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9-]{5,80}$")


class FileIncidentReader:
    def __init__(self, folder: Path) -> None:
        self._folder = folder

    def view(self, incident_id: str) -> IncidentView | None:
        path = self._folder / f"{incident_id}.json"
        if not _ID.match(incident_id) or not path.is_file():
            return None
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        rungs = [self._rung(attempt) for attempt in data.get("attempts") or []]
        for here, after in zip(rungs, rungs[1:]):
            here.next = "fixed" if here.fixed else _STEP.get(after.rung, "end")
        status = str(data.get("status") or "open")
        if rungs:
            rungs[-1].next = "fixed" if rungs[-1].fixed else ("mail" if status == "unresolved" else "end")
        first = _STEP.get(rungs[0].rung, "end") if rungs else {"fixed": "fixed", "unresolved": "mail"}.get(status, "end")
        return IncidentView(id=incident_id, status=status, drill=bool(data.get("drill")),
                            failing=[safe(f"{f.get('check')}: {f.get('detail')}") for f in data.get("failures") or []],
                            rungs=rungs, next=first)

    @staticmethod
    def _rung(attempt: dict) -> Rung:
        report = attempt.get("report") or {}
        told = report.get("diagnosis") or report.get("error") or ""
        return Rung(rung=int(attempt.get("rung") or 0), machine=str(attempt.get("machine") or ""),
                    fixed=bool(attempt.get("fixed")), diagnosis=safe(told, PROSE),
                    needs=safe(report.get("needs") or "", LIMIT_NEEDS), actions=len(report.get("actions") or []),
                    still_failing=[safe(f"{r.get('check')}: {r.get('detail')}") for r in attempt.get("recheck") or []
                                   if not r.get("ok")], next="end")


LIMIT_NEEDS = 300
_STEP = {1: "rung 1", 2: "rung 2", 3: "rung 3"}
