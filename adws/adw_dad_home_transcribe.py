#!/usr/bin/env python3
"""ADW Dad Home Transcribe -- turn one uploaded recording into text.

Run on Dad's computer, from the repository root:
    lancedb_memory/.venv/bin/python adws/adw_dad_home_transcribe.py [--args '<json>']
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from dad_home.adw import main     # noqa: E402

if __name__ == "__main__":
    sys.exit(main("transcribe", __doc__))
