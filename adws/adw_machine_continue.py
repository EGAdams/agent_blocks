#!/usr/bin/env -S uv run
# /// script
# requires-python = ">=3.11"
# dependencies = ["pydantic"]
# ///
"""ADW Machine Continue -- take up one idle Gateway request and do its next safe step.

    adw_machine_continue.py            one pass (the request-continue timer on SQMC runs this)

A pass with nothing to take up runs no model. The agent works in a boxed clone; nothing is printed, mailed,
resent, deployed or closed.
"""
import argparse
import json
import re
import sys
from functools import partial
from time import monotonic, sleep
from pathlib import Path
from urllib.error import HTTPError, URLError

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))

from machine_supervisor.adw import finish, start                         # noqa: E402
from machine_supervisor.adapters.stores import write_atomic             # noqa: E402
from machine_supervisor.adapters.workspace_archive import REQUEST_ID      # noqa: E402
from machine_supervisor.operations.locks import request_lock           # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    operation = parser.add_mutually_exclusive_group()
    operation.add_argument("--sheila-key", help="stable assignment key for an explicit read-only Sheila dispatch")
    parser.add_argument("--title")
    parser.add_argument("--prompt-file", type=Path)
    parser.add_argument("--json-out")
    parser.add_argument("--retry-refused", action="store_true", help="retry once after a pre-execution refusal was corrected")
    operation.add_argument("--reviews", action="store_true", help="list pending code reviews and their patch checks")
    operation.add_argument("--sweep-workspaces", action="store_true", help="archive eligible workspaces now")
    operation.add_argument("--restore-workspace", metavar="REQUEST_ID", help="restore one archived workspace")
    operation.add_argument("--provider", choices=["codex", "claude", "default", "status"],
                           help="select or show the local supervisor's model provider")
    args = parser.parse_args()
    if args.restore_workspace and not REQUEST_ID.fullmatch(args.restore_workspace):
        parser.error("--restore-workspace needs a Bridge request ID")
    if args.provider:
        adw_id, kit = start("continue provider", quiet=True)
        machine = kit.catalog.me()
        provider = kit.agent_provider if args.provider == "status" else args.provider
        if provider == "claude" and not machine.claude:
            return finish(args.json_out, False, "Claude is not configured on this machine", adw_id=adw_id,
                          trace=kit.run_trace)
        if args.provider != "status":
            write_atomic(kit.provider_file, provider + "\n")
        effective = machine.cli if provider == "default" else provider
        return finish(args.json_out, True, f"{machine.name} supervisor provider: {effective}", {"provider": effective},
                      adw_id, trace=kit.run_trace)
    if args.sheila_key is not None:
        if not re.fullmatch(r"[a-z0-9-]{1,60}", args.sheila_key) or not args.title or args.prompt_file is None:
            parser.error("--sheila-key requires a lowercase key, --title, and --prompt-file")
        try:
            prompt = args.prompt_file.read_text(encoding="utf-8").strip()
        except (OSError, UnicodeError) as error:
            parser.error(str(error))
        if not prompt or len(prompt) > 7800:
            parser.error("prompt must be 1 to 7800 characters")
        return dispatch_sheila(args.sheila_key, args.title, prompt, args.json_out, args.retry_refused)
    activity = ("reviews" if args.reviews else "sweep workspaces" if args.sweep_workspaces else
                "restore workspace" if args.restore_workspace else "")
    adw_id, kit = start(f"continue {activity}".rstrip(), quiet=args.reviews)
    try:
        if args.reviews:
            reviews = kit.continuation.pending_reviews()
            rows = []
            for item in reviews:
                row = item.model_dump(mode="json")
                archive = kit.workspace_archive.location(item.request_id)
                if archive and not (kit.workspace_archive.work / item.request_id).exists():
                    row["workspace_archive"] = str(archive)
                rows.append(row)
            return finish(args.json_out, True, f"{len(reviews)} requests waiting for code review",
                          {"reviews": rows}, adw_id,
                          as_json=True, trace=kit.run_trace)
        if args.restore_workspace:
            with kit.lock.hold(request_lock(args.restore_workspace)) as free:
                if not free:
                    return finish(args.json_out, False, "Request workspace is busy", adw_id=adw_id,
                                  state="busy", trace=kit.run_trace)
                try:
                    folder = kit.workspace_archive.restore(args.restore_workspace)
                except (OSError, RuntimeError) as error:
                    return finish(args.json_out, False, str(error), adw_id=adw_id, trace=kit.run_trace)
            return finish(args.json_out, folder is not None,
                          f"Workspace ready at {folder}" if folder else "No archive for this request",
                          adw_id=adw_id, trace=kit.run_trace)
        if args.sweep_workspaces:
            archived, errors = kit.workspace_retention.run(manual=True)
            return finish(args.json_out, not errors, f"Archived {len(archived)} request workspaces",
                          {"archived": archived, "errors": errors}, adw_id, trace=kit.run_trace)
        if kit.catalog.me().name == "SQMC" and not kit.workspace_retention_paused.exists():
            try:
                kit.workspace_retention.run()
            except (OSError, ValueError, RuntimeError) as error:
                kit.log.line(f"workspace retention: sweep could not run: {error}")
        outcome = kit.continuation.run()
    except (URLError, TimeoutError) as error:
        if isinstance(error, HTTPError) and error.code not in (408, 429) and error.code < 500:
            raise
        return finish(args.json_out, False, f"Bridge unavailable, retry on next pass: {error}", adw_id=adw_id,
                      as_json=args.reviews, state="unreachable", trace=kit.run_trace)
    line = f"{outcome.idle} idle, {outcome.blocked} blocked; {outcome.request_id or '-'} {outcome.note}"
    state = outcome.state or ("completed" if outcome.request_id else "no_work")
    return finish(None, True, line, outcome.model_dump(), adw_id, state=state, trace=kit.run_trace)


def dispatch_sheila(key: str, title: str, prompt: str, json_out: str | None, retry_refused: bool = False) -> int:
    adw_id, kit = start("continue Sheila")
    call = partial(kit.request_desk.call, retries=2)
    match = f"supervisor assignment {key}"
    request_id = task_id = ""
    try:
        if prompt.startswith("{"):
            operation = json.loads(prompt)
            match = f"sheila:{operation['sheila']}"
            if operation["sheila"] == "run_adw":
                match += f":{operation['adw']}"
        else:
            prompt = f"{match}\n\n{prompt}"
        view = call("/requests", {
            "title": title, "agents": ["sheila"], "idempotency_key": f"sheila-{key}",
            "deliverables": [{"label": title, "agent": "sheila", "operation": "inspect", "match": match,
                              "post_office_reply": True}],
        })
        request_id = view["request_id"]
        children = view.get("child_tasks", [])
        existing = view["deliverables"][0]["task_id"]
        attempt = f"supervisor-sheila-{key}"
        if existing and retry_refused and len(children) == 1:
            prior = call(f"/tasks/{existing}")
            if prior["state"] == "failed" and (prior.get("last_error") or "").startswith("refused by the worker:"):
                existing = None
                attempt += "-retry"
        if existing:
            task_id = existing
        else:
            task = call("/tasks", {
                "schema_version": "1.0", "task_type": "agent_task", "agent": "sheila", "workspace": "sheila",
                "operation": "inspect", "approval_mode": "read_only", "request_id": request_id,
                "idempotency_key": attempt, "prompt": prompt,
            })
            task_id = task["task_id"]
        last_phase = None
        until = monotonic() + 1200
        while monotonic() < until:
            task = call(f"/tasks/{task_id}")
            state = task["state"]
            view = call(f"/requests/{request_id}")
            phase = "stalled" if view.get("timer") in {"warning", "escalated"} and state != "succeeded" else state
            if phase != last_phase:
                kit.log.line(f"[{adw_id}] Sheila {request_id} {task_id}: {phase}")
                last_phase = phase
            if state in {"failed", "cancelled"}:
                raise ValueError(task.get("last_error") or state)
            if state == "succeeded":
                if any(item["status"] == "unconfirmed" for item in view["deliverables"]):
                    raise ValueError("completion lacked a correlated Post Office reply")
                if view["state"] == "completed":
                    result = call(f"/tasks/{task_id}/result")
                    correlation = (result.get("details") or {}).get("post_office_correlation_id")
                    if not result.get("ok") or not correlation or not view.get("completion_evidence"):
                        raise ValueError("completion lacked a correlated Post Office reply or request evidence")
                    line = f"Sheila {request_id} {task_id} completed; Post Office {correlation}"
                    kit.log.line(f"[{adw_id}] {line}")
                    return finish(json_out, True, line, {"request": view, "result": result}, adw_id, trace=kit.run_trace)
            sleep(5)
        raise ValueError("timed out awaiting completion; the existing task can still be checked by its id")
    except (OSError, URLError, ValueError, TypeError, KeyError) as error:
        line = f"Sheila {request_id or '-'} {task_id or '-'}: {error}"
        kit.log.line(f"[{adw_id}] {line}")
        return finish(json_out, False, line, {"request_id": request_id, "task_id": task_id}, adw_id, trace=kit.run_trace)


if __name__ == "__main__":
    sys.exit(main())
