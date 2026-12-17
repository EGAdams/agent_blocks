#!/usr/bin/env -S uv run
# /// script
# requires-python = ">=3.11"
# dependencies = ["pydantic"]
# ///
"""ADW Machine Escalations -- mail EG what has just escalated. No model decides anything here.

    adw_machine_escalations.py         one pass (the escalation-mail timer on SQMC runs this every minute)

It is separate from the follow-up so a mail never waits behind a model check. A quiet pass writes nothing, and
only a pass with something to say is recorded as a run.
"""
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))

from machine_supervisor.adw import finish, start                         # noqa: E402
from machine_supervisor.kit import Kit                                   # noqa: E402


def main() -> int:
    kit = Kit()
    kit.log.quiet()
    ok, state = False, "retryable_failure"
    try:
        how = kit.escalation_mail.run()
        ok, state = (True, "completed") if how.startswith("sent") else (ok, state)
    except Exception as error:                                           # noqa: BLE001 -- recorded, then raised
        if isinstance(error, HTTPError) or not isinstance(error, (URLError, TimeoutError, ConnectionError)):
            start("escalations", quiet=True)
            raise
        how, state = f"not checked, Bridge unavailable: {getattr(error, 'reason', error)}", "unreachable"
    if not how:
        return 0
    adw_id, run = start("escalations", quiet=True)
    return finish(None, ok, f"escalation mail {how}", adw_id=adw_id, state=state, trace=run.run_trace)


if __name__ == "__main__":
    sys.exit(main())
