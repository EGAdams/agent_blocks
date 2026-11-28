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
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))

from machine_supervisor.adw import finish, start                         # noqa: E402


def main() -> int:
    adw_id, kit = start("continue")
    outcome = kit.continuation.run()
    line = f"{outcome.idle} idle; {outcome.request_id or '-'} {outcome.note}"
    return finish(None, True, line, outcome.model_dump(), adw_id)


if __name__ == "__main__":
    sys.exit(main())
