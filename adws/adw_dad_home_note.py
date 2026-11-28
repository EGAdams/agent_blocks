#!/usr/bin/env python3
"""ADW Dad Home Note -- create or save one note.

Run on Dad's computer, from the repository root:
    lancedb_memory/.venv/bin/python adws/adw_dad_home_note.py [--args '<json>']
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from dad_home.adw import main     # noqa: E402

if __name__ == "__main__":
    sys.exit(main("note", __doc__))
