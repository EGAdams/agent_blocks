#!/usr/bin/env python3
"""ADW Dad Home Debugger Deploy -- put the staged sequence-diagram build live on Dad's computer.

Run on Dad's computer, from the repository root, after the build is in the app's staging folder:
    lancedb_memory/.venv/bin/python adws/adw_dad_home_debugger_deploy.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from dad_home.adw import run_steps                      # noqa: E402
from dad_home.debugger_release import DebuggerRelease   # noqa: E402
from dad_home.kit import build                          # noqa: E402

if __name__ == "__main__":
    kit = build()
    release = DebuggerRelease(kit.runner, kit.settings.home / "staging" / "adw-run-sequence",
                              Path.home() / "the-factory/public/vendor/adw-run-sequence",
                              kit.settings.home / "backups" / "adw-run-sequence")
    answer = run_steps(release.steps(), {})
    print(answer.model_dump_json(), flush=True)
    sys.exit(0 if answer.ok else 1)
