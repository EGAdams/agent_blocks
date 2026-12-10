"""The states a supervisor operation can end in, so a caller never has to read success into a busy lock.

Defect F of the 2026-12-10 reliability repair: every cron ADW answered `ok` whether it did the work, found
nothing, or found another run holding the lock, and an unreachable machine read the same as a message that
does not exist. Each answer now carries one of these, and `retryable` follows from it -- never hard-coded.
"""
from __future__ import annotations

COMPLETED = "completed"            # the work was done and checked
RUNNING = "running"                # started; still going
QUEUED = "queued"                  # accepted and waiting its turn
BUSY = "busy"                      # another run holds the lock; nothing was done, try again later
WAITING = "waiting"                # waiting on a person or another agent
NO_WORK = "no_work"                # looked, and there was nothing to do
NOT_FOUND = "not_found"            # asked for something that is not there; asking again will not change it
UNREACHABLE = "unreachable"        # the machine did not answer; asking again later may
RETRYABLE_FAILURE = "retryable_failure"
PERMANENT_FAILURE = "permanent_failure"

STATES = frozenset({COMPLETED, RUNNING, QUEUED, BUSY, WAITING, NO_WORK, NOT_FOUND, UNREACHABLE,
                    RETRYABLE_FAILURE, PERMANENT_FAILURE})
RETRYABLE = frozenset({BUSY, UNREACHABLE, RETRYABLE_FAILURE})


def resolve(ok: bool, state: str | None) -> tuple[str, bool]:
    """The state an answer ends in and whether trying again could change it. An unknown or missing state
    falls back to completed / permanent failure, the meanings answers had before states existed."""
    if state not in STATES:
        state = COMPLETED if ok else PERMANENT_FAILURE
    return state, state in RETRYABLE
