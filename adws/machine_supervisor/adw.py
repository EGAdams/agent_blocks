"""What every Machine Supervisor ADW shares: an id, the kit, and one way to finish.

Each `adws/adw_machine_<op>.py` is a thin file over this. None of them takes a path or a shell line from its
caller, and none of them needs a model to start: the cron ones never reach one at all.
"""
from __future__ import annotations

import json
import sys
import uuid
from pathlib import Path

from object_trace.factory import default_tracer
from object_trace.tracer import Trace

from .kit import Kit
from .outcomes import resolve


def start(name: str, quiet: bool = False, *, task_id: str | None = None) -> tuple[str, Kit]:
    """`quiet` for the ADWs whose output is read by a program: only their answer goes to stdout."""
    adw_id = uuid.uuid4().hex[:8]
    if not quiet:
        print(f"adw_id: {adw_id}", flush=True)
    kit = Kit()
    kit.steps.adw_id = adw_id
    kit.run_trace = default_tracer().begin(
        "adw.run", f"adw.run:{adw_id}", implementation="machine_supervisor",
        label=name, run_id=adw_id, adw_id=adw_id, task_id=task_id, inputs={"machine": kit.catalog.me().name},
    )
    _record_a_crash(kit.run_trace)
    if quiet:
        kit.log.quiet()
    kit.log.line(f"[{adw_id}] {name} on {kit.catalog.me().name}")
    return adw_id, kit


def _record_a_crash(trace: Trace) -> None:
    """An exception nobody caught still ends the run in the trace, with its type and place; without this the run
    stays "running" for ever. The traceback is printed as before."""
    before = sys.excepthook

    def hook(kind, error, where) -> None:
        if not trace.done:
            trace.fail(error, outputs={"state": "permanent_failure", "verified": False, "retryable": False})
        before(kind, error, where)

    sys.excepthook = hook


def finish(json_out: str | None, ok: bool, line: str, data: dict | None = None, adw_id: str = "",
           verified: bool | None = None, as_json: bool = False, state: str | None = None,
           *, trace: Trace | None = None) -> int:
    """Print the one line (or, with `as_json`, the whole answer as the last line), write --json-out, and
    return the exit status: 0 done, 1 not done.

    `state` (or `data["state"]`) is one of `outcomes.STATES`; `retryable` follows from it, so an unreachable
    machine or a busy lock is retryable and a missing message is not."""
    data = data or {}
    state, retryable = resolve(ok, state or data.get("state"))
    answer = {"ok": ok, "verified": ok if verified is None else verified, "line": line, "data": data,
              "adw_id": adw_id, "state": state, "retryable": retryable}
    if json_out:
        path = Path(json_out)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(answer, indent=2, default=str), encoding="utf-8")
    if trace is not None:
        trace_outcome(trace, ok, line, state, answer["verified"], retryable)
    print(json.dumps(answer, default=str) if as_json else line, flush=True)
    return 0 if ok else 1



def trace_outcome(trace: Trace, ok: bool, line: str, state: str, verified: bool, retryable: bool) -> None:
    outputs = {"state": state, "verified": verified, "retryable": retryable}
    if ok:
        trace.succeed(outputs=outputs, message=line)
    else:
        trace.fail(line, outputs=outputs)
