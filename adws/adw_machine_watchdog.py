#!/usr/bin/env -S uv run
# /// script
# requires-python = ">=3.11"
# dependencies = ["pydantic"]
# ///
"""ADW Machine Watchdog -- the Level-3 watchdog, once. No model anywhere in it; a systemd user timer runs it.

    adw_machine_watchdog.py              look at the cron watch, the supervisor locks and the worker units; fix
                                         what code may fix, within its budget, and hold a mail for the rest
    adw_machine_watchdog.py --status     only read what the last run found (nothing is touched)
    adw_machine_watchdog.py --install    write machine-watchdog.{service,timer} into ~/.config/systemd/user,
                                         reload, and enable the timer (every 5 minutes, and 3 minutes after boot)
    adw_machine_watchdog.py --json       the answer as one JSON line

What it may do is fixed in code (machine_supervisor/operations/watchdog.py) and in this machine's `watchdog`
entry in machines.json. Exit status: 0 nothing left failing, 1 something needs a person.
"""
import argparse
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))

from machine_supervisor.adw import finish, start                         # noqa: E402
from machine_supervisor.adapters.runtime import run                      # noqa: E402

SERVICE = """[Unit]
Description=Machine Supervisor Level-3 watchdog (code only: the cron watch, hung supervisor locks, failed worker units)

[Service]
Type=oneshot
WorkingDirectory={repo}
ExecStart={python} {script}
Environment=PYTHONUNBUFFERED=1
TimeoutStartSec=1800
StandardOutput=append:{log}
StandardError=append:{log}
"""
TIMER = """[Unit]
Description=Machine Supervisor Level-3 watchdog every 5 minutes

[Timer]
OnBootSec=3min
OnUnitActiveSec=5min

[Install]
WantedBy=timers.target
"""


def install(kit) -> tuple[bool, str]:
    machine = kit.catalog.me()
    folder = Path.home() / ".config/systemd/user"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "machine-watchdog.service").write_text(SERVICE.format(
        repo=machine.repo, python=machine.python, script=_HERE / "adw_machine_watchdog.py",
        log=kit.root / "watchdog.log"), encoding="utf-8")
    (folder / "machine-watchdog.timer").write_text(TIMER, encoding="utf-8")
    for argv in (["systemctl", "--user", "daemon-reload"],
                 ["systemctl", "--user", "enable", "--now", "machine-watchdog.timer"]):
        ran = run(argv, 60)
        if not ran.ok:
            return False, f"{' '.join(argv[2:])} failed: {ran.said}"
    ran = run(["systemctl", "--user", "is-active", "machine-watchdog.timer"], 20)
    return ran.out.strip() == "active", f"machine-watchdog.timer is {ran.out.strip() or ran.said}"


def main() -> int:
    parser = argparse.ArgumentParser(description="The Level-3 watchdog, once.")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--status", action="store_true")
    group.add_argument("--install", action="store_true")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--json-out")
    args = parser.parse_args()
    name = "watchdog" + (" --status" if args.status else " --install" if args.install else "")
    adw_id, kit = start(name, quiet=args.json)
    if args.install:
        ok, line = install(kit)
        return finish(args.json_out, ok, line, adw_id=adw_id, as_json=args.json, trace=kit.run_trace)
    if args.status:
        state = kit.watchdog.status()
    else:
        state = kit.watchdog.run()
        if state is None:
            return finish(args.json_out, True, "another watchdog run holds the lock", adw_id=adw_id,
                          as_json=args.json, state="busy", trace=kit.run_trace)
    if state.last_run is None:
        return finish(args.json_out, False, "the watchdog has never run here", adw_id=adw_id, as_json=args.json,
                      state="not_found", trace=kit.run_trace)
    trouble = [f for f in state.findings if f.state != "healthy"]
    failing = [f for f in trouble if f.state == "failed"]
    if not args.json:
        for finding in state.findings:
            print(f"  {finding.state:<10} {finding.target}: {finding.detail}")
    line = (f"{kit.catalog.me().name} watchdog ({state.last_run:%Y-%m-%d %H:%M}Z): "
            f"{len(state.findings) - len(trouble)}/{len(state.findings)} healthy"
            + (f"; {', '.join(f'{f.target} {f.state}' for f in trouble)}" if trouble else ""))
    outcome = "permanent_failure" if failing else ("completed" if trouble else "no_work")
    return finish(args.json_out, not failing, line, state.model_dump(mode="json"), adw_id, as_json=args.json,
                  state=outcome, trace=kit.run_trace)


if __name__ == "__main__":
    sys.exit(main())
