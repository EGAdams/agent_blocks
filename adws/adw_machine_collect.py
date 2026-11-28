#!/usr/bin/env -S uv run
# /// script
# requires-python = ">=3.11"
# dependencies = ["pydantic"]
# ///
"""ADW Machine Collect -- take what a collected machine has waiting, and hand it its answers.

    adw_machine_collect.py

Run on the collecting machine (the one named in another's `collected_by`); its watch starts this every pass.
Over SSH only from here to there. Takes replies to handoffs we sent, and `echo` requests; refuses the rest.
No model runs.
"""
import argparse
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))

from machine_supervisor.adw import finish, start                         # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Collect from machines that cannot reach this one.")
    parser.add_argument("--json-out")
    args = parser.parse_args()
    adw_id, kit = start("collect", quiet=True)      # quiet: it runs every two minutes and usually finds nothing
    lines = kit.collector.run(adw_id)
    return finish(args.json_out, True, "; ".join(lines) or "nothing to collect", {"lines": lines}, adw_id)


if __name__ == "__main__":
    sys.exit(main())
