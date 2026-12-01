#!/usr/bin/python3 -I
"""Root-owned launcher installed with the dad_email package under /opt/dad-email."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dad_email.helper import main

sys.exit(main())
