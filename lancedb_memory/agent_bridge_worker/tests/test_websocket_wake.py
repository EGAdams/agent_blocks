"""Loopback acceptance with the real gateway, relay, wake watcher and HTTP claim adapter."""
from __future__ import annotations

import asyncio
import json
import os
import shutil
import signal
import socket
import subprocess
import time
from collections import Counter
from contextlib import asynccontextmanager
from pathlib import Path
from threading import Event, Thread

import pytest
from aiohttp import ClientSession, WSServerHandshakeError, web

from agent_bridge_worker.adapters.http_gateway import HttpTaskGateway
from agent_bridge_worker.adapters.poll_state_file import JsonPollStateFile
from agent_bridge_worker.live.wake_watch import WakeWatch
from agent_bridge_worker.live.websocket_relay import WAKE_PATH, build_app
from agent_bridge_worker.live.websocket_wake import WebSocketWake

ROOT = Path(__file__).resolve().parents[3]
GATEWAY = ROOT / "agent_bridge/gateway"


class Waiter:
    def __init__(self):
        self.stopping = False
        self.event = Event()

    def wake(self):
        self.event.set()

    def wait(self, timeout):
        self.event.wait(timeout)
        self.event.clear()
        return self.stopping

    def stop(self):
        self.stopping = True
        self.wake()


def port():
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


async def until(test, timeout=5):
    async with asyncio.timeout(timeout):
        while not test():
            await asyncio.sleep(0.005)


@asynccontextmanager
async def relay(url, listen_port):
    runner = web.AppRunner(build_app(url), handler_cancellation=True, shutdown_timeout=0.1)
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", listen_port).start()
    try:
        yield
    finally:
        await runner.cleanup()


def test_gateway_websocket_wakes_drains_and_reconnects(tmp_path):
    php = os.environ.get("BRIDGE_TEST_PHP") or shutil.which("php")
    if not php:
        pytest.skip("set BRIDGE_TEST_PHP to PHP CLI with PDO SQLite")
    caller, dad, other = json.loads(subprocess.check_output(
        [php, str(GATEWAY / "tests/dad_wake_fixture.php"), str(tmp_path)], text=True,
    ))
    php_port = port()
    gateway = f"http://127.0.0.1:{php_port}/api/agent-bridge/v1"
    env = dict(os.environ, BRIDGE_CONFIG=str(tmp_path / "bridge.php"), PHP_CLI_SERVER_WORKERS="4")
    with (tmp_path / "php.log").open("w") as log:
        process = subprocess.Popen([php, "-S", f"127.0.0.1:{php_port}", str(GATEWAY / "public/index.php")],
                                   cwd=GATEWAY, env=env, stdout=log, stderr=log, start_new_session=True)
        try:
            asyncio.run(exercise(gateway, caller, dad, other, tmp_path))
        finally:
            os.killpg(process.pid, signal.SIGTERM)
            process.wait(timeout=5)


async def exercise(gateway, caller, dad, other, tmp_path):
    relay_port = port()
    wake_url = f"ws://127.0.0.1:{relay_port}{WAKE_PATH}"
    worker = HttpTaskGateway(gateway, dad, timeout_seconds=3, pinned=True)
    waiter = Waiter()
    observer = JsonPollStateFile(tmp_path / "poll_state.json")
    executions, claims, starts, logs = Counter(), {}, {}, []
    calls = []

    def drain():
        count = 0
        while True:
            calls.append(time.monotonic())
            task = worker.claim_next("fixture")
            if task is None:
                return count
            claims[task.task_id] = time.monotonic()
            assert not worker.heartbeat(task).cancel_requested
            executions[task.task_id] += 1
            assert worker.complete(task, True, "fixture", "fixture", "test") == "succeeded"
            count += 1

    source = WebSocketWake(wake_url, dad, logs.append)

    async def duplicate(wake):
        def wake_twice():
            wake()
            wake()
        await source.listen(wake_twice)

    watcher = WakeWatch(duplicate, drain, waiter, observer, logs.append)
    thread = Thread(target=watcher.run, daemon=True)

    async with ClientSession() as client:
        async def submit(agent):
            before = time.monotonic()
            data = {"schema_version": "1.0", "task_type": "agent_task", "agent": agent, "workspace": agent,
                    "operation": "inspect", "approval_mode": "read_only", "prompt": "Synthetic fixture"}
            async with client.post(gateway + "/tasks", json=data,
                                   headers={"Authorization": f"Bearer {caller}"}) as response:
                result = await response.json()
                assert response.status == 201, result
                task_id = result["task_id"]
            starts[task_id] = before
            return task_id

        for attempt in range(100):
            try:
                async with client.get(gateway + "/health") as response:
                    assert response.status == 200
                    break
            except OSError:
                if attempt == 99:
                    raise
                await asyncio.sleep(0.02)

        queued_before_start = await submit("dad-saver")
        try:
            async with relay(gateway, relay_port):
                for token, status in ((None, 401), (caller, 403), (other, 403)):
                    headers = {"Authorization": f"Bearer {token}"} if token else {}
                    with pytest.raises(WSServerHandshakeError) as error:
                        await client.ws_connect(wake_url, headers=headers)
                    assert error.value.status == status

                thread.start()
                await until(lambda: executions[queued_before_start] == 1 and
                            (observer.read() or {}).get("phase") == "waiting")
                before = len(calls)
                await asyncio.sleep(0.15)
                assert len(calls) == before

                idle = await submit("dad-codex")
                await until(lambda: executions[idle] == 1)
                rapid = await asyncio.gather(*(submit("dad-codex") for _ in range(12)))
                await until(lambda: all(executions[task] == 1 for task in rapid))
                samples = [claims[task] - starts[task] for task in [idle, *rapid]]
                print(f"Loopback submit-start to claim response, {len(samples)} tasks: "
                      f"idle {samples[0]*1000:.1f} ms, max {max(samples)*1000:.1f} ms")
                assert max(samples) < 1

            await until(lambda: any("disconnected" in line for line in logs))
            offline = await submit("dad-codex")
            assert offline not in claims
            async with relay(gateway, relay_port):
                await until(lambda: executions[offline] == 1)
                await until(lambda: (observer.read() or {}).get("phase") == "waiting")
                assert set(executions.values()) == {1}
                assert set(executions) == set(starts)
                assert sum("connected" in line and "disconnected" not in line for line in logs) >= 2
        finally:
            if thread.ident is not None:
                waiter.stop()
                await asyncio.to_thread(thread.join, 5)
                assert not thread.is_alive()


def test_liveness_frames_do_not_trigger_claims():
    async def check():
        received = asyncio.Event()
        wakes = []

        async def stream(request):
            assert request.headers["Authorization"] == "Bearer fixture-token"
            feed = web.StreamResponse(headers={"Content-Type": "application/x-ndjson"})
            await feed.prepare(request)
            await feed.write(b'{"type":"ready"}\n')
            for _ in range(4):
                await feed.write(b'{"type":"beat"}\n')
                await asyncio.sleep(0.01)
            received.set()
            await asyncio.sleep(0.1)
            return feed

        upstream = web.Application()
        upstream.router.add_get("/worker/task-wakes", stream)
        runner = web.AppRunner(upstream, handler_cancellation=True, shutdown_timeout=0.1)
        await runner.setup()
        upstream_port, relay_port = port(), port()
        await web.TCPSite(runner, "127.0.0.1", upstream_port).start()
        try:
            async with relay(f"http://127.0.0.1:{upstream_port}", relay_port):
                source = WebSocketWake(f"ws://127.0.0.1:{relay_port}{WAKE_PATH}", "fixture-token", lambda line: None)
                listener = asyncio.create_task(source.listen(lambda: wakes.append("wake")))
                try:
                    await asyncio.wait_for(received.wait(), 2)
                    await asyncio.sleep(0.03)
                    assert wakes == ["wake"]
                finally:
                    listener.cancel()
                    await asyncio.gather(listener, return_exceptions=True)
        finally:
            await runner.cleanup()

    asyncio.run(check())
