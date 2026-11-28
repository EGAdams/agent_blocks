#!/usr/bin/env python3
"""ADW Dad Home Activity -- read what one queued task is doing, as a Worker Q row shows it.

Run on Dad's computer, from the repository root:
    lancedb_memory/.venv/bin/python adws/adw_dad_home_activity.py --args '{"task": "<queue file name>"}'
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from dad_home.adw import main     # noqa: E402

if __name__ == "__main__":
    sys.exit(main("activity", __doc__))
