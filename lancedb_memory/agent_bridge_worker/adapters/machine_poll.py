"""Mutual exclusion between Dad's task drain and the local watchdog.

The worker never claims work without the lock. The watchdog cannot interrupt
a drain even if the last published state is stale. No task data is persisted.
"""
from __future__ import annotations

import fcntl
import re
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

from pydantic import Field

from ..watch import PollOutcome, PollState
from .poll_state_file import JsonPollStateFile


class MachinePoll( PollState ):
    guarded: bool = False
    errors: int = Field( default=0, ge=0 )
    component: str = ""


@contextmanager
def claim_gate( path: Path ) -> Iterator[ bool ]:
    path.parent.mkdir( parents=True, exist_ok=True )
    with path.with_suffix( ".lock" ).open( "a" ) as gate:
        try:
            fcntl.flock( gate, fcntl.LOCK_EX | fcntl.LOCK_NB )
        except BlockingIOError:
            yield False
        else:
            yield True


class GuardedMachinePoll( JsonPollStateFile ):
    _errors = 0
    _component = ""

    def protect( self, drain: Callable[[], int ] ) -> Callable[[], int ]:
        def guarded() -> int:
            with claim_gate( self._path ) as mine:
                if not mine:
                    raise RuntimeError( "machine recovery in progress" )
                try:
                    return drain()
                except Exception as exc:
                    # Allowlist the component, never copy a task, URL or credential.
                    match = re.fullmatch( r"machine lane: ([a-z0-9-]+) is not a post-office agent that takes Bridge work",
                                          str( exc ))
                    self._component = f"registration/{ match[1] }" if match else f"dispatch/{ type( exc ).__name__ }"
                    raise
        return guarded

    def changed( self, state: PollState ) -> None:
        if state.phase == "waiting":
            self._errors = self._errors + 1 if state.outcome == PollOutcome.ERROR else 0
            if not self._errors:
                self._component = ""
        super().changed( MachinePoll( **state.model_dump( include=set( PollState.model_fields )), guarded=True, errors=self._errors,
                                     component=self._component or ("gateway" if self._errors else "") ))
        self._component = ""
