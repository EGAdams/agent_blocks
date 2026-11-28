#!/usr/bin/env -S uv run
# /// script
# requires-python = ">=3.11"
# dependencies = ["pydantic"]
# ///
"""ADW Machine Escalations -- mail EG what has just escalated. No model decides anything here.

    adw_machine_escalations.py         one pass (the escalation-mail timer on SQMC runs this every minute)

It is separate from the follow-up so a mail never waits behind a model check. A quiet pass writes nothing.
"""
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))

from machine_supervisor.adw import finish                                # noqa: E402
from machine_supervisor.kit import Kit                                   # noqa: E402


def main() -> int:
    kit = Kit()
    kit.log.quiet()
    how = kit.escalation_mail.run()
    if not how:
        return 0
    return finish(None, how.startswith("sent"), f"escalation mail {how}")


if __name__ == "__main__":
    sys.exit(main())
