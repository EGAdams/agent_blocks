"""IConnection over plain sockets: is this machine's way out to the internet working, and if not, what is broken?"""
from __future__ import annotations

import socket

OUTSIDE = ("1.1.1.1", 443)             # by address, so a dead name server is told apart from a dead line
NAMES = ("api.anthropic.com", "api.openai.com", "bridge.americansjewelry.com")


class SocketConnection:
    def __init__(self, timeout: int = 5) -> None:
        self._timeout = timeout

    def problem(self) -> str:
        for name in NAMES:
            try:
                with socket.create_connection((name, 443), timeout=self._timeout):
                    return ""                          # one way out is enough: the others may be down themselves
            except OSError:
                continue
        try:
            with socket.create_connection(OUTSIDE, timeout=self._timeout):
                return "the internet answers but names cannot be looked up"
        except OSError:
            return "no internet connection"
