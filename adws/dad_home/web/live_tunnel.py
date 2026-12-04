"""The Object Debugger's live events, carried through to the inspector on this computer (Proxy).

Bytes pass both ways untouched. The browser's Host and Origin go too, so the inspector's own origin check still decides.
"""
from __future__ import annotations

import select
import socket
from collections.abc import Mapping
from urllib.parse import urlsplit

LIVE_ROUTE = "/od/api/live"
FORWARDED = ("Host", "Origin", "Upgrade", "Connection", "Sec-WebSocket-Key", "Sec-WebSocket-Version")
QUIET = 120.0           # the inspector beats well inside this; silence means one end is gone


def open_upstream(inspector: str, query: str, headers: Mapping[str, str]) -> socket.socket:
    address = urlsplit(inspector)
    upstream = socket.create_connection((address.hostname, address.port), timeout=10)
    lines = [f"GET /api/live{'?' + query if query else ''} HTTP/1.1"]
    lines += [f"{name}: {headers[name]}" for name in FORWARDED if headers.get(name)]
    try:
        upstream.sendall(("\r\n".join(lines) + "\r\n\r\n").encode("latin-1"))
    except OSError:
        upstream.close()
        raise
    return upstream


def carry(client: socket.socket, upstream: socket.socket) -> None:
    other = {client: upstream, upstream: client}
    while True:
        ready = select.select(list(other), [], [], QUIET)[0]
        if not ready:
            return
        for end in ready:
            data = end.recv(65536)
            if not data:
                return
            other[end].sendall(data)
