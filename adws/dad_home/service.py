"""The long-running service's entry point: `python -m dad_home.service`. Not an ADW run itself, so the Terminal
page is never held by a run that does not end."""
from __future__ import annotations

import json
import subprocess
from collections.abc import Callable, Container

from .web.server import serve


def tailnet_name() -> str:
    try:
        out = subprocess.run(["tailscale", "status", "--json"], capture_output=True, text=True, timeout=10).stdout
        return str(json.loads(out)["Self"]["DNSName"]).rstrip(".")
    except (OSError, subprocess.TimeoutExpired, ValueError, KeyError):
        return ""


class AllowedHosts(Container):
    """The Host names this app answers to. After a reboot the service starts before Tailscale is up, so a name not
    known yet is asked for again when a request arrives (2026-11-28: the page answered 421 after a restart)."""

    def __init__(self, name: Callable[[], str]) -> None:
        self._lookup, self._name = name, name()

    def __contains__(self, host: object) -> bool:
        if host in ("127.0.0.1", "localhost"):
            return True
        if not self._name:
            self._name = self._lookup()
        return bool(self._name) and host == self._name


if __name__ == "__main__":
    serve(AllowedHosts(tailnet_name))
