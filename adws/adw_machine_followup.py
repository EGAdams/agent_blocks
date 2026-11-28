#!/usr/bin/env -S uv run
# /// script
# requires-python = ">=3.11"
# dependencies = ["pydantic"]
# ///
"""ADW Machine Follow-up -- one look-only check per idle Gateway request, and one daily summary mail to EG.

    adw_machine_followup.py            one pass (the request-followup timer on SQMC runs this)

A pass with nothing new to check runs no model. It never writes to the Gateway, resends or prints.
"""
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))

from machine_supervisor.adw import finish, start                         # noqa: E402


def main() -> int:
    adw_id, kit = start("followup")
    outcome = kit.followup.run()
    line = (f"{outcome.open} open, {outcome.idle} idle; checked {len(outcome.checked)}"
            + (f"; daily summary {outcome.mailed}" if outcome.mailed else ""))
    return finish(None, True, line, outcome.model_dump(), adw_id)


if __name__ == "__main__":
    sys.exit(main())
