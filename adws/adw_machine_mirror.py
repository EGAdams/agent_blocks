#!/usr/bin/env -S uv run
# /// script
# requires-python = ">=3.11"
# dependencies = ["pydantic"]
# ///
"""ADW Machine Mirror -- show every Machine Supervisor ADW run of this machine in its own n8n. No model, one way.

    adw_machine_mirror.py              one pass (the machine-mirror timer runs this every minute)
    adw_machine_mirror.py --status     where it is, and which failures are still open; posts nothing
    adw_machine_mirror.py --check      exit 1 when the mirror has stopped (the watch's `n8n-mirror` check)
    adw_machine_mirror.py --publish    back up this machine's n8n, import and publish the workflow, restart n8n
    adw_machine_mirror.py --install    write machine-mirror.{service,timer}, and start the timer

It is the one supervisor ADW that does not record itself in the trace it reads; a mirror of the mirror would never
end. Read supervisor_mirror/DESIGN.md.
"""
import argparse
import sys
import time
from datetime import datetime
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))

from supervisor_mirror.kit import MirrorKit                              # noqa: E402
from machine_supervisor.adapters.runtime import run                      # noqa: E402

STOPPED_AFTER = 600
UNIT = "machine-mirror"
SERVICE = """[Unit]
Description=Show the Machine Supervisor's ADW runs in this machine's n8n (code only, one way)

[Service]
Type=oneshot
WorkingDirectory={repo}
ExecStart={python} {script}
Environment=PYTHONUNBUFFERED=1
TimeoutStartSec=900
StandardOutput=append:{log}
StandardError=append:{log}
"""
TIMER = """[Unit]
Description=Machine Supervisor mirror to n8n, every minute

[Timer]
OnBootSec=2min
OnUnitActiveSec=1min
AccuracySec=10s

[Install]
WantedBy=timers.target
"""


def install(kit: MirrorKit) -> tuple[bool, str]:
    folder = Path.home() / ".config/systemd/user"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{UNIT}.service").write_text(SERVICE.format(
        repo=kit.machine.repo, python=kit.machine.python, script=_HERE / "adw_machine_mirror.py",
        log=kit.root / "mirror.log"), encoding="utf-8")
    (folder / f"{UNIT}.timer").write_text(TIMER, encoding="utf-8")
    for argv in (["systemctl", "--user", "daemon-reload"],
                 ["systemctl", "--user", "enable", "--now", f"{UNIT}.timer"],
                 ["systemctl", "--user", "start", f"{UNIT}.service"]):      # the first run also arms the timer
        ran = run(argv, 900)
        if not ran.ok:
            return False, f"{' '.join(argv[2:])} failed: {ran.said}"
    ran = run(["systemctl", "--user", "is-active", f"{UNIT}.timer"], 20)
    return ran.out.strip() == "active", f"{UNIT}.timer is {ran.out.strip() or ran.said}"


def check(kit: MirrorKit) -> tuple[bool, str]:
    state, now = kit.store.load(), time.time()
    if not state.last_pass:
        return False, "the mirror has never run here"
    if now - state.last_pass > STOPPED_AFTER:
        return False, f"the mirror last ran {int(now - state.last_pass) // 60} min ago; is {UNIT}.timer active?"
    if now - state.last_ok > STOPPED_AFTER:
        since = f"for {int(now - state.last_ok) // 60} min" if state.last_ok else "yet"
        return False, f"{kit.instance.unit} has taken nothing {since}: {state.last_error}"
    return True, f"mirroring; {state.posted} runs shown, {len(state.failures)} failure(s) open"


def main() -> int:
    parser = argparse.ArgumentParser(description="The Machine Supervisor's runs, in n8n.")
    group = parser.add_mutually_exclusive_group()
    for flag in ("--status", "--check", "--publish", "--install"):
        group.add_argument(flag, action="store_true")
    args = parser.parse_args()
    kit = MirrorKit()
    if args.status or args.check:
        ok, line = check(kit)
        if args.status:
            for label, failure in kit.store.load().failures.items():
                print(f"  open: {label} x{failure.count}: {failure.signature}")
    elif args.publish:
        ok, line = kit.publisher.publish()
    elif args.install:
        ok, line = install(kit)
    else:
        report = kit.mirror.run()
        if report is None or (not report.posted and not report.error):      # a quiet pass writes nothing
            return 0
        ok = not report.error
        line = f"{datetime.now():%Y-%m-%d %H:%M:%S} {report.posted} shown, {report.repeats} repeats, " \
               f"{report.routine} routine" + (f"; {report.error}" if report.error else "")
    print(f"{kit.machine.name} {line}", flush=True)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
