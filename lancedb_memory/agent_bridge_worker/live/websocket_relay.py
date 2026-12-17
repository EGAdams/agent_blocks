"""WebSocket edge for the PHP gateway's worker-scoped wake stream."""
from __future__ import annotations

import argparse
import asyncio
from contextlib import suppress

from aiohttp import ClientError, ClientResponse, ClientSession, ClientTimeout, web

from .websocket_wake import IDLE_TIMEOUT, WakeFrame, validate_url

WAKE_PATH = "/worker/task-available"


def build_app(gateway: str) -> web.Application:
    upstream = validate_url(gateway, "https", "http").rstrip("/") + "/worker/task-wakes"
    app = web.Application()

    client_key = web.AppKey("wake_client", ClientSession)

    async def session(_: web.Application):
        timeout = ClientTimeout(total=None, connect=10, sock_read=IDLE_TIMEOUT)
        async with ClientSession(timeout=timeout, read_bufsize=4096) as client:
            app[client_key] = client
            yield

    async def handle(request: web.Request) -> web.StreamResponse:
        bearer = request.headers.get("Authorization", "")
        if not bearer.startswith("Bearer "):
            return web.Response(status=401)
        socket = web.WebSocketResponse(heartbeat=25, max_msg_size=1024)
        if not socket.can_prepare(request).ok:
            return web.Response(status=400)
        try:
            client = request.app[client_key]
            async with client.get(upstream, headers={"Authorization": bearer}, allow_redirects=False) as feed:
                if feed.status in (401, 403):
                    return web.Response(status=feed.status)
                if feed.status != 200 or feed.content_type != "application/x-ndjson":
                    return web.Response(status=502)
                ready = WakeFrame.model_validate_json(await feed.content.readline())
                if ready.type != "ready":
                    return web.Response(status=502)
                await socket.prepare(request)
                await socket.send_str(ready.model_dump_json())
                await forward(feed, socket)
        except (ClientError, OSError, TimeoutError, ValueError):
            if not socket.prepared:
                return web.Response(status=502)
        finally:
            if socket.prepared:
                with suppress(ConnectionError):
                    await socket.close()
        return socket

    app.cleanup_ctx.append(session)
    app.router.add_get(WAKE_PATH, handle)
    return app


async def forward(feed: ClientResponse, socket: web.WebSocketResponse) -> None:
    async def send() -> None:
        async for line in feed.content:
            frame = WakeFrame.model_validate_json(line)
            if frame.type == "ready":
                raise ValueError("unexpected second ready frame")
            await socket.send_str(frame.model_dump_json())

    # A peer close (or unexpected application message) closes its upstream immediately.
    tasks = (asyncio.create_task(send()), asyncio.create_task(socket.receive()))
    try:
        done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for task in done:
            task.result()
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gateway", required=True, help="fixed HTTPS gateway API base")
    parser.add_argument("--port", type=int, default=8098)
    args = parser.parse_args()
    web.run_app(build_app(args.gateway), host="127.0.0.1", port=args.port, access_log=None, handler_cancellation=True)


if __name__ == "__main__":
    main()
