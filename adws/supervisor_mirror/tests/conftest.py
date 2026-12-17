import sys
from pathlib import Path

ADWS = Path(__file__).resolve().parents[2]
for folder in (ADWS, ADWS.parent / "lancedb_memory"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))
