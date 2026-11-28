#!/usr/bin/env python3
"""ADW Dad Home Publish -- give the home page its https address, tailnet only.

Run on Dad's computer, from the repository root:
    lancedb_memory/.venv/bin/python adws/adw_dad_home_publish.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from dad_home.adw import run_steps                  # noqa: E402
from dad_home.deploy import publish_steps                # noqa: E402
from dad_home.kit import build                      # noqa: E402

if __name__ == "__main__":
    kit = build()
    answer = run_steps(publish_steps(kit.runner, kit.settings), {})
    print(answer.model_dump_json(), flush=True)
    sys.exit(0 if answer.ok else 1)
