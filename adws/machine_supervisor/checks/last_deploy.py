"""Command check: did the newest deployment of every project here succeed? Exit 0 = yes.

Run by `adw_machine_watch.py` as a `command` check (cron, no model, stdlib only).

It reads the Deployment ADW's own ledger and changes nothing. A deployment that
failed within the last `GRACE` is left alone, because whoever ran it is most
likely still working on it. A refused one never started, so it is not a failure.
"""
from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

LEDGER = Path.home() / ".local/share/adw_deploy/ledger.jsonl"
CHANGES = ("deploy", "restart", "rollback")
GRACE = dt.timedelta(minutes=30)
FORGET = dt.timedelta(days=2)                         # older than this has long been reported


def unfinished(lines: list[str], now: dt.datetime) -> list[str]:
    """One sentence per project whose newest change failed and was left that way."""
    newest: dict[str, dict] = {}
    for line in lines:
        try:
            row = json.loads(line)
        except ValueError:                              # a line being written right now
            continue
        if row.get("operation") in CHANGES and not str(row.get("line", "")).startswith("refused"):
            newest[str(row.get("project"))] = row
    found = []
    for project, row in sorted(newest.items()):
        age = now - dt.datetime.fromisoformat(row["at"])
        if not row.get("ok") and GRACE <= age <= FORGET:
            found.append(f"{project}: {row['operation']} {row.get('adw_id')} failed at {row['at']}: "
                         f"{str(row.get('line', ''))[:200]}")
    return found


def main() -> int:
    if not LEDGER.exists():
        print("OK: nothing has been deployed from this machine")
        return 0
    found = unfinished(LEDGER.read_text(encoding="utf-8").splitlines(), dt.datetime.now(dt.timezone.utc))
    print("FAIL: " + " | ".join(found) if found else "OK: the newest deployment of every project succeeded")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
