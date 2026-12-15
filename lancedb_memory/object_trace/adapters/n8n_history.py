"""Read n8n's lifecycle journal and saved results on their owning machine.

Only node names, timings, statuses and validated ADW IDs cross the SSH pipe.
The journal supplies live starts; saved execution data also survives log rotation.
"""
from __future__ import annotations

import json
import re
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

ALLOWED = {
    "CL9iw2NZ1ZtLzLQi": "Cashy Bank of America Login (BATI)",
    "rsiManualDemo001": "Recursive Self-Improvement / Manual Demo",
    "mazdaFinIntake01": "Mazda Finance Intake",
    "mazdaFinBatch001": "Mazda Finance Intake Batch",
    "CsBofaStmtBATI01": "Cashy Bank of America Statement (BATI)",
    "AdwObserverBATI1": "ADW Diagnostic Observer (BATI)",
}
ADW_ID = re.compile(r"[a-f0-9]{8}")
OUTCOMES = {"connected", "needs_allow", "ready", "awaiting_user_login", "awaiting_user_input", "signed_in",
            "failed", "timed_out", "login_failed", "login_not_finished", "still_signing_in", "completed"}
RUN_STATES = {
    "new": "running", "running": "running", "waiting": "waiting", "success": "succeeded",
    "error": "failed", "crashed": "failed", "canceled": "cancelled",
}
WAIT_TYPE = "n8n-nodes-base.wait"
MAX_AGE = 14 * 86400


class LogNode(BaseModel):
    at: float
    started: bool
    name: str
    node_type: str


class NodeRun(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(max_length=80)
    started: float
    ended: float | None = None
    state: Literal["running", "waiting", "succeeded", "failed", "cancelled"] = "running"
    adw_id: str | None = Field(default=None, pattern=r"^[a-f0-9]{8}$")
    outcome: str | None = None
    node_type: str = Field(default="", max_length=120)

    @field_validator("outcome")
    @classmethod
    def _known_outcome(cls, value: str | None) -> str | None:
        return _listed(value, OUTCOMES)


class Execution(BaseModel):
    model_config = ConfigDict(extra="forbid")

    execution_id: int = Field(ge=1)
    workflow_id: str
    started: float
    ended: float | None = None
    state: Literal["running", "waiting", "succeeded", "failed", "cancelled"]
    nodes: list[NodeRun]

    @field_validator("workflow_id")
    @classmethod
    def _allowed_workflow(cls, value: str) -> str:
        return _listed(value, ALLOWED)


def _listed(value: str | None, allowed) -> str | None:
    if value is not None and value not in allowed:
        raise ValueError(f"{value!r} is not in the n8n trace allowlist")
    return value


def _timestamp(value: str) -> float:
    parsed = datetime.fromisoformat(value)
    return (parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)).timestamp()


def _journal(directory: Path, by_execution: dict[int, str]) -> dict[int, list[LogNode]]:
    entries: dict[int, list[LogNode]] = {}
    seen = set()
    for path in sorted(directory.glob("n8nEventLog*.log")):
        try:
            with path.open("rb") as handle:
                for line in handle:
                    try:
                        event = json.loads(line)
                        if event.get("eventName") not in {"n8n.node.started", "n8n.node.finished"}:
                            continue
                        body = event["payload"]
                        execution = int(body["executionId"])
                        if by_execution.get(execution) != body["workflowId"] or event["id"] in seen:
                            continue
                        start = event["eventName"].endswith(".started")
                        item = LogNode(at=_timestamp(event["ts"]), started=start,
                                       name=body["nodeName"][:80], node_type=body["nodeType"][:120])
                    except (AttributeError, KeyError, TypeError, ValueError):
                        continue
                    entries.setdefault(execution, []).append(item)
                    seen.add(event["id"])
        except FileNotFoundError:  # the logger rotates files while we read
            continue
    return entries


def _logged_nodes(entries: list[LogNode]) -> list[NodeRun]:
    nodes: list[NodeRun] = []
    pending: dict[str, NodeRun] = {}
    for event in sorted(entries, key=lambda item: (item.at, not item.started)):
        if event.started:
            step = NodeRun(name=event.name, started=event.at, node_type=event.node_type)
            pending[event.name] = step
            nodes.append(step)
        elif (step := pending.pop(event.name, None)) is not None:
            step.ended = event.at
            step.state = "succeeded"
    return nodes


def _saved_nodes(flat_json: str) -> list[NodeRun]:
    """Follow the specific Flatted references that carry timing and safe output fields."""
    flat = json.loads(flat_json)

    def deref(value):
        return flat[int(value)] if isinstance(value, str) and value.isascii() and value.isdecimal() else value

    result = deref(flat[0].get("resultData")) or {}
    nodes = []
    for name, attempts in (deref(result.get("runData")) or {}).items():
        for entry in deref(attempts):
            attempt = deref(entry)
            if "startTime" not in attempt:
                continue
            started = attempt["startTime"] / 1000
            status = deref(attempt.get("executionStatus"))
            state = "failed" if attempt.get("error") else RUN_STATES.get(status, "succeeded")
            ended = started + attempt.get("executionTime", 0) / 1000
            step = NodeRun(name=name[:80], started=started, ended=ended, state=state)
            data = deref(attempt.get("data")) or {}
            for output in deref(data.get("main")) or []:
                for item in deref(output) or []:
                    reply = deref(deref(item).get("json")) or {}
                    if not isinstance(reply, dict):
                        continue
                    detail = deref(reply.get("body"))
                    if isinstance(detail, dict):
                        reply = detail
                    adw_id = deref(reply.get("adw_id"))
                    if isinstance(adw_id, str) and ADW_ID.fullmatch(adw_id):
                        step.adw_id = adw_id
                    for key in ("state", "status", "task_status"):   # a download's own word wins last
                        outcome = deref(reply.get(key))
                        if isinstance(outcome, str) and outcome in OUTCOMES:
                            step.outcome = outcome
            nodes.append(step)
    return nodes


def _merge(logged: list[NodeRun], saved: list[NodeRun], run_state: str) -> list[NodeRun]:
    original = list(logged)
    for step in saved:
        matches = [node for node in original if node.name == step.name and abs(node.started - step.started) < .2]
        if not matches:
            logged.append(step)
            continue
        node = min(matches, key=lambda item: abs(item.started - step.started))
        original.remove(node)
        node.adw_id = step.adw_id
        node.outcome = step.outcome
        if step.state == "failed" or node.ended is None:
            node.state, node.ended = step.state, step.ended

    nodes: list[NodeRun] = []
    for step in sorted(logged, key=lambda item: item.started):
        if nodes and step.node_type == WAIT_TYPE and nodes[-1].name == step.name:
            # n8n dispatches the Wait node twice, when suspending and resuming.
            previous = nodes.pop()
            step.started = previous.started
        nodes.append(step)
    if nodes and run_state == "waiting" and nodes[-1].node_type == WAIT_TYPE:
        nodes[-1].state, nodes[-1].ended = "waiting", None
    return nodes


def read_executions(directory: Path, workflow_ids: list[str], since: float) -> list[Execution]:
    marks = ",".join("?" for _ in workflow_ids)
    with closing(sqlite3.connect(f"{(directory / 'database.sqlite').as_uri()}?mode=ro", uri=True)) as db:
        rows = db.execute(f"""
            SELECT id, workflowId, startedAt, stoppedAt, status
              FROM execution_entity
             WHERE workflowId IN ({marks}) AND deletedAt IS NULL AND startedAt >= ?
               ORDER BY (status IN ('new', 'running', 'waiting')) DESC, id DESC LIMIT 100
        """, (*workflow_ids, datetime.fromtimestamp(since, timezone.utc).strftime("%Y-%m-%d %H:%M:%S"))).fetchall()
        logged = _journal(directory, {row[0]: row[1] for row in rows})
        executions = []
        for execution_id, workflow, start, stop, status in reversed(rows):
            state = RUN_STATES.get(status)
            if state is None:
                continue
            saved = db.execute("SELECT data FROM execution_data WHERE executionId = ?", (execution_id,)).fetchone()
            try:
                steps = _saved_nodes(saved[0]) if saved else []
            except (AttributeError, IndexError, KeyError, TypeError, ValueError):
                steps = []   # the lifecycle journal is still usable
            nodes = _merge(_logged_nodes(logged.get(execution_id, [])), steps, state)
            if nodes and nodes[-1].state == "running" and state in {"failed", "cancelled"}:
                nodes[-1].state, nodes[-1].ended = state, _timestamp(stop) if stop else None
            executions.append(Execution(execution_id=execution_id, workflow_id=workflow, started=_timestamp(start),
                                        ended=_timestamp(stop) if stop else None, state=state, nodes=nodes))
    return executions
