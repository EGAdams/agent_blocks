"""Coalesce wake hints while the worker drains tasks serially on its main thread."""
from __future__ import annotations

import asyncio
from collections.abc import Callable, Coroutine
from datetime import datetime
from threading import Event, Thread
from typing import Any, Literal, Protocol

from ..polling import PollOutcome, classify
from ..watch import IPollObserver, IWaiter, PollState
from .websocket_wake import MAX_RETRY, MIN_RETRY


class WakeWaiter(IWaiter, Protocol):
    def wake(self) -> None: ...


class WakeWatch:
    def __init__(self, listen: Callable[[Callable[[], None]], Coroutine[Any, Any, None]],
                 drain: Callable[[], int], waiter: WakeWaiter, observer: IPollObserver,
                 say: Callable[[str], None]) -> None:
        self._listen, self._drain = listen, drain
        self._waiter, self._observer, self._say = waiter, observer, say
        self._checks = 0
        self._outcome: PollOutcome | None = None

    def run(self) -> None:
        loop = asyncio.new_event_loop()
        pending = Event()

        def wake() -> None:
            pending.set()
            self._waiter.wake()

        receiver = loop.create_task(self._listen(wake))

        def receive() -> None:
            try:
                loop.run_until_complete(receiver)
            except asyncio.CancelledError:
                pass
            except Exception:
                self._waiter.wake()  # Re-raise on the main thread, after the current drain.

        thread = Thread(target=receive, name="task-websocket", daemon=True)
        thread.start()
        delay = MIN_RETRY
        try:
            while not self._waiter.stopping:
                if receiver.done():
                    receiver.result()
                    raise RuntimeError("task WebSocket receiver exited")
                self._state("waiting")
                if not pending.is_set():
                    self._waiter.wait(None)
                    continue
                pending.clear()
                self._checks += 1
                self._state("working")
                try:
                    self._outcome = PollOutcome.WORKED if self._drain() else PollOutcome.IDLE
                    delay = MIN_RETRY
                except Exception as error:
                    self._outcome = classify(error)
                    self._say(f"task drain failed ({type(error).__name__}); retrying in {delay:g}s")
                    self._state("waiting")
                    self._waiter.wait(delay)
                    delay = min(2 * delay, MAX_RETRY)
                    pending.set()
        finally:
            loop.call_soon_threadsafe(receiver.cancel)
            thread.join()
            loop.close()
            self._state("stopped")

    def _state(self, phase: Literal["waiting", "working", "stopped"]) -> None:
        try:
            self._observer.changed(PollState(phase=phase, outcome=self._outcome,
                                             checked_at=datetime.now().astimezone(), checks=self._checks))
        except OSError as error:
            self._say(f"worker state update failed ({type(error).__name__})")
