"""Turning a traced run into what n8n shows: bounded, without money, and without anybody's message."""
from __future__ import annotations

import re
from datetime import datetime, timezone

from .lanes import WORDS, lane_of
from .models import Beat, IncidentView, Outcome, TracedRun

MONEY = re.compile(r"(?:[$£€]\s?\d[\d,]*(?:\.\d+)?|\b\d{1,3}(?:,\d{3})+\.\d{2}\b|\b\d+\.\d{2}\s?(?:USD|dollars)\b)", re.I)
ACCOUNT = re.compile(r"(?<![\d.:/-])\d{9,19}(?![\d.:/-])")
LINE, PROSE = 300, 600


def safe(text: str, limit: int = LINE) -> str:
    """One bounded line. The trace has already masked anything shaped like a secret."""
    flat = " ".join(str(text or "").split())
    flat = ACCOUNT.sub("[number]", MONEY.sub("[amount]", flat))
    return flat if len(flat) <= limit else flat[:limit - 1] + "…"


def stamp(at: float | None) -> str:
    return "" if at is None else datetime.fromtimestamp(at, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def signature(run: TracedRun) -> str:
    """The same failure reads the same with its ids, counts and times taken out."""
    text = re.sub(r"\b[0-9a-f]{8,}\b|\d+", "#", f"{run.error_type} {run.line}".lower())
    return safe(text, 200)


def beat(machine: str, run: TracedRun, outcome: Outcome, incident: IncidentView | None, root: str) -> Beat:
    ended = run.ended_at if outcome != "unfinished" else None
    spoken = outcome == "succeeded" and run.adw in WORDS
    line = safe(run.line) if not spoken else "done; what was said stays on this machine"
    if outcome == "unfinished":
        line = "its process is gone and it recorded no ending (killed, or the machine stopped)"
    look = [f"grep -n '{run.adw_id}' {root}/run.log {root}/background.log {root}/cron.log",
            f"Object Debugger: adw.run:{run.adw_id}"]
    if incident:
        look.insert(0, f"{root}/incidents/{incident.id}.json")
    title = {"succeeded": "done", "failed": "FAILED", "unfinished": "NEVER FINISHED"}[outcome]
    return Beat(machine=machine, lane=lane_of(run.adw), title=f"{machine} {safe(run.label, 120)}: {title}",
                outcome=outcome, adw=run.adw, adw_id=run.adw_id, task_id=run.task_id, started=stamp(run.created_at),
                ended=stamp(ended), seconds=round(ended - run.created_at, 1) if ended else None,
                state=str(run.outputs.get("state") or ("" if outcome == "succeeded" else "permanent_failure")),
                retryable=run.outputs.get("retryable"), line=line, error_type=run.error_type,
                where=run.where[:3], incident=incident, look=look)
