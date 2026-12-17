"""WebSocket wake transport. The HTTP ledger still owns authorization and leases."""
from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import Literal
from urllib.parse import urlsplit

from aiohttp import ClientError, ClientSession, ClientTimeout, ClientWSTimeout, TraceConfig, WSMessage, WSMsgType, WSServerHandshakeError
from pydantic import BaseModel, ConfigDict, ValidationError

from ..polling import WorkerNotAuthorised

MIN_RETRY = 0.25
MAX_RETRY = 30.0
IDLE_TIMEOUT = 55.0
LOOPBACK = {"127.0.0.1", "::1", "localhost"}


class WakeFrame(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    type: Literal["ready", "task_available", "beat"]


def validate_url(url: str, secure: str, local: str) -> str:
    parts = urlsplit(url)
    if (not parts.hostname or parts.username is not None or parts.query or parts.fragment
            or (parts.scheme != secure and not (parts.scheme == local and parts.hostname in LOOPBACK))):
        raise ValueError(f"task wake URL must use {secure}; {local} is allowed on loopback")
    return url


def no_redirects() -> TraceConfig:
    async def reject(*_: object) -> None:
        raise ClientError("task wake redirects are disabled")

    trace = TraceConfig()
    trace.on_request_redirect.append(reject)
    return trace


class WebSocketWake:
    def __init__(self, url: str, token: str, say: Callable[[str], None]) -> None:
        self._url = validate_url(url, "wss", "ws")
        self._token = token
        self._say = say

    async def listen(self, wake: Callable[[], None]) -> None:
        delay = MIN_RETRY
        timeout = ClientTimeout(total=None, connect=10, sock_read=None)
        async with ClientSession(timeout=timeout, trace_configs=[no_redirects()]) as client:
            while True:
                try:
                    async with asyncio.timeout(15):
                        socket = await client.ws_connect(
                            self._url, headers={"Authorization": f"Bearer {self._token}"},
                            timeout=ClientWSTimeout(ws_receive=IDLE_TIMEOUT, ws_close=2),
                            heartbeat=25, max_msg_size=1024,
                        )
                    async with socket:
                        message = await socket.receive()
                        if self._frame(message).type != "ready":
                            raise ValueError("wake stream did not start with ready")
                        self._say("task WebSocket connected")
                        wake()
                        async for message in socket:
                            frame = self._frame(message)
                            # Reset only after a live connection has survived long enough to speak again.
                            if frame.type == "beat":
                                delay = MIN_RETRY
                            elif frame.type == "task_available":
                                wake()
                except WSServerHandshakeError as error:
                    if error.status in (401, 403):
                        raise WorkerNotAuthorised(f"task WebSocket rejected the worker ({error.status})") from None
                except (ClientError, OSError, TimeoutError, ValueError):
                    pass
                self._say(f"task WebSocket disconnected; reconnecting in {delay:g}s")
                await asyncio.sleep(delay)
                delay = min(2 * delay, MAX_RETRY)

    @staticmethod
    def _frame(message: WSMessage) -> WakeFrame:
        if message.type != WSMsgType.TEXT:
            raise ValueError("non-text task wake frame")
        try:
            return WakeFrame.model_validate_json(message.data)
        except ValidationError:
            raise ValueError("invalid task wake frame") from None
