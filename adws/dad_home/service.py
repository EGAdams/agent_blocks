"""The long-running service's entry point: `python -m dad_home.service`. Not an ADW run itself, so the Terminal
page is never held by a run that does not end."""
from __future__ import annotations

import json
import subprocess

from .web.server import serve


def tailnet_name() -> str:
    try:
        out = subprocess.run(["tailscale", "status", "--json"], capture_output=True, text=True, timeout=10).stdout
        return str(json.loads(out)["Self"]["DNSName"]).rstrip(".")
    except (OSError, subprocess.TimeoutExpired, ValueError, KeyError):
        return ""


if __name__ == "__main__":
    serve({"127.0.0.1", "localhost", tailnet_name()} - {""})
