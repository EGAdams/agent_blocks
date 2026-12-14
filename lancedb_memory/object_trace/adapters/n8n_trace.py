"""Project n8n lifecycle records into the existing Object Debugger store and sequence feed."""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
from hashlib import blake2s
from typing import Protocol

from ..interfaces import ITraceReader, ITraceSink
from ..models import TERMINAL, TraceEvent, TraceObject
from .n8n_history import ALLOWED, Execution

SOURCE = "n8n"
STATUS = {"succeeded": "success", "failed": "fail", "cancelled": "interrupted"}


class TraceStore(ITraceReader, ITraceSink, Protocol):
    """The projection reads the previous record and writes its new state."""


def _record(store: TraceStore, obj: TraceObject, started: str, result: str) -> None:
    existing = store.object(obj.object_id)
    if existing:
        # A rotated journal may later leave only the saved execution summary.
        obj.outputs = {**(existing.outputs or {}), **(obj.outputs or {})}
        obj.created_at = existing.created_at
        if existing.state in TERMINAL:
            obj.last_event_at = existing.last_event_at
            if obj.state != "failed":
                obj.state = existing.state
    if existing and (existing.state, existing.outputs, existing.last_event_at) == (
        obj.state, obj.outputs, obj.last_event_at
    ):
        return
    store.put_object(obj)
    events = [("created", obj.created_at, "running", started)]
    if obj.state in TERMINAL or obj.state == "waiting":
        events.append((obj.state, obj.last_event_at or obj.created_at, obj.state, result))
    elif existing and existing.state == "waiting":
        events.append(("state", obj.last_event_at or obj.created_at, "running", result))
    for kind, at, state, message in events:
        store.put_event(TraceEvent(event_id=f"{obj.object_id}.{kind}.{at:.3f}", object_id=obj.object_id,
                                   at=at, kind=kind, state=state, message=message, run_id=obj.run_id))
    if existing and existing.outputs != obj.outputs:
        key = blake2s(result.encode(), digest_size=8).hexdigest()
        store.put_event(TraceEvent(event_id=f"{obj.object_id}.result.{key}", object_id=obj.object_id,
                                   at=obj.last_event_at or obj.created_at, kind="output",
                                   message=result, run_id=obj.run_id))


def record_execution(store: TraceStore, machine: str, execution: Execution) -> None:
    run_id = f"n8n:{machine.lower()}:{execution.execution_id}"
    root = f"adw.run:{run_id}"
    label = f"{ALLOWED[execution.workflow_id]} · {machine} n8n #{execution.execution_id}"
    run = TraceObject(object_id=root, kind="adw.run", implementation=SOURCE, label=label,
                      host=machine, created_at=execution.started, adw_id=run_id, run_id=run_id,
                      state=execution.state, last_event_at=execution.ended or max(
                          (node.ended or node.started for node in execution.nodes), default=execution.started),
                      outputs={"n8n_execution_id": execution.execution_id, "workflow_id": execution.workflow_id})
    _record(store, run, "n8n execution started", f"n8n execution {execution.state}")
    occurrences: Counter[str] = Counter()
    for node in execution.nodes:
        occurrences[node.name] += 1
        key = blake2s(node.name.encode(), digest_size=8).hexdigest()
        step = TraceObject(object_id=f"adw.phase:{run_id}:{key}:{occurrences[node.name]}",
                           kind="adw.phase", implementation=SOURCE,
                           label=node.name, phase=node.name, created_at=node.started, host=machine,
                           run_id=run_id, adw_id=run_id, parent_id=root, state=node.state,
                           last_event_at=node.ended or node.started,
                           outputs={k: v for k, v in {"adw_id": node.adw_id, "outcome": node.outcome}.items() if v})
        detail = f"{node.name} {node.state}"
        if node.outcome:
            detail += f" · {node.outcome}"
        if node.adw_id:
            detail += f" · ADW {node.adw_id}"
        _record(store, step, f"{node.name} started", detail)


def _iso(at: float) -> str:
    return datetime.fromtimestamp(at, timezone.utc).isoformat(timespec="milliseconds")


def sequence_page(store: ITraceReader, run_id: str, after: int | None, now: float) -> dict | None:
    run = store.object(f"adw.run:{run_id}")
    if run is None or run.implementation != SOURCE:
        return None
    events = []
    for event in store.events(run_id=run_id, after_seq=after or 0, limit=500):
        if event.object_id == run.object_id:
            kind = {"created": "run_start", "waiting": "run_waiting", "state": "run_resumed"}.get(
                event.kind, "run_end")
            name, phase, status = "", "", None
        else:
            obj = store.object(event.object_id)
            if obj is None:
                continue
            name, phase = obj.label, obj.object_id
            kind = {"created": "phase_start", "waiting": "waiting", "state": "phase_start",
                    "output": "log"}.get(event.kind, "phase_end")
            status = "running" if kind != "phase_end" else ("pass" if event.state == "succeeded" else "fail")
        events.append({"cursor": event.seq, "event_id": event.event_id, "recorded_at": _iso(event.at),
                       "kind": kind, "message": event.message, "machine": run.host, "execution_host": run.host,
                       "adw_name": run.label, "run_id": run_id, "phase_id": phase, "phase_name": name,
                       "instance_id": phase, "status": status})
    # The store's cursor follows arrivals, so send chronological order within each page.
    events.sort(key=lambda event: (event["recorded_at"], event["cursor"]))
    ended = _iso(run.last_event_at) if run.state in TERMINAL and run.last_event_at else None
    return {"ok": True, "error": "", "machine": run.host, "server_now": _iso(now),
            "stall_timeout_seconds": 660, "adw_names": [run.label], "bootstrap": after is None,
            "cursor": max((event["cursor"] for event in events), default=after or 0), "events": events,
            "runs": [{"run_id": run_id, "adw_name": run.label, "status": STATUS.get(run.state, "running"),
                      "started_at": _iso(run.created_at), "ended_at": ended, "process_alive": None,
                      "execution_host": run.host}]}
