#!/usr/bin/env -S uv run
# /// script
# requires-python = ">=3.11"
# dependencies = ["pydantic"]
# ///
"""ADW Machine Follow-up -- check each idle Gateway request once, send a daily summary.

    adw_machine_followup.py            one pass (the request-followup timer on SQMC runs this)

A pass with nothing new to check runs no model. It never writes to the Gateway, resends or prints.
"""
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))

from machine_supervisor.adw import finish, start                         # noqa: E402


def main() -> int:
    adw_id, kit = start("followup")
    try:
        outcome = kit.followup.run()
    except HTTPError:                                                    # the Gateway answered, and refused
        raise
    except (URLError, TimeoutError, ConnectionError) as error:
        return finish(None, False, f"Bridge unavailable, retry on next pass: {getattr(error, 'reason', error)}",
                      adw_id=adw_id, state="unreachable", trace=kit.run_trace)
    line = (f"{outcome.open} open, {outcome.idle} idle; checked {len(outcome.checked)}"
            + (f"; daily summary {outcome.mailed}" if outcome.mailed else ""))
    state = outcome.state or ("completed" if outcome.checked or outcome.mailed else "no_work")
    return finish(None, True, line, outcome.model_dump(), adw_id, state=state, trace=kit.run_trace)


if __name__ == "__main__":
    sys.exit(main())
