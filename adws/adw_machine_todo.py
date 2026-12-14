#!/usr/bin/env -S uv run
# /// script
# requires-python = ">=3.11"
# dependencies = ["pydantic"]
# ///
"""ADW Machine Todo -- give a machine's supervisor a todo, or work the todos in this machine's mailbox.

    adw_machine_todo.py --machine SQMC --text "Find out why scala-scanner restarted twice last night."
    adw_machine_todo.py --work                 take the queued todos, one agent run each (the watch starts this)
    adw_machine_todo.py --work --id <id>       only that one

Posting only files the todo in that supervisor's inbox and returns its id; nothing waits for an agent. The
result is read later with `adw_machine_mailbox.py read --machine M --id ID` (box `completed` or `failed`).
`--client` is who is asking: the Bridge worker passes the Bridge sender, and a machine accepts todos only from
the senders in its policy. The agent doing a todo works under the same rules and guard as in an incident.
"""
import argparse
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))

from machine_supervisor.adw import finish, start                         # noqa: E402
from agent_bridge_worker.supervisor_profiles import SUPERVISOR_PROFILES   # noqa: E402
import re                                                                # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Post a todo, or work this machine's queued todos.")
    parser.add_argument("--work", action="store_true")
    parser.add_argument("--id")
    target = parser.add_mutually_exclusive_group()
    target.add_argument("--machine")
    target.add_argument("--profile", choices=SUPERVISOR_PROFILES)
    parser.add_argument("--text")
    parser.add_argument("--client", default="operator")
    parser.add_argument("--task-id", default="")
    parser.add_argument("--resume-safe", choices=("true",), help="allow one retry after interruption")
    parser.add_argument("--acceptance-check", default="", help="configured machine check required for completion")
    parser.add_argument("--json-out")
    args = parser.parse_args()
    machine = SUPERVISOR_PROFILES[args.profile].machine if args.profile else args.machine
    if args.work and args.profile:
        parser.error("--profile selects the recipient of a new todo")
    if not args.work and not (machine and args.text and args.text.strip()):
        parser.error("give --work, or select a machine/profile and provide --text")
    if not re.match(r"^[a-z][a-z0-9-]{0,60}$", args.client) or len(args.text or "") > 4000:
        parser.error("--client must be a sender name, and --text at most 4000 characters")
    adw_id, kit = start("todo --work" if args.work else f"todo for {machine}", task_id=args.task_id)
    if args.work:
        lines = kit.todo_worker.work(args.id)
        state = kit.todo_worker.state
        said = "the supervisor is busy; todos stay queued" if state == "busy" else f"{len(lines)} todo(s) touched"
        return finish(args.json_out, True, said, {"lines": lines}, adw_id, state=state, trace=kit.run_trace)
    ok, line, data = kit.todo_poster.post(machine, args.text.strip(), args.client, args.task_id,
                                          resume_safe=args.resume_safe == "true",
                                          acceptance_check=args.acceptance_check)
    kit.log.line(f"todo: {line}")
    return finish(args.json_out, ok, line, data, adw_id, trace=kit.run_trace)


if __name__ == "__main__":
    sys.exit(main())
