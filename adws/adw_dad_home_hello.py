#!/usr/bin/env python3
"""ADW Dad Home Hello -- say hello world and be traced; {"fail": true} makes a red step.

Run on Dad's computer, from the repository root:
    lancedb_memory/.venv/bin/python adws/adw_dad_home_hello.py [--args '<json>']
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from dad_home.adw import main     # noqa: E402

if __name__ == "__main__":
    sys.exit(main("hello", __doc__))
