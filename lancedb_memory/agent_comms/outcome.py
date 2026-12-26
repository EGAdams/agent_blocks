"""A process that exited 0 has not thereby done what it was asked. Pure.

`JudgedExecutor` (GoF Decorator over ITaskExecutor) reads a write task's final
answer and turns "I stopped" into a failed task with a `verdict`. It can only
take success away, never grant it. The bridge's write session adds the other
half of the evidence: what actually changed, and whether the checks passed.
"""
from __future__ import annotations

import re

from .models import Envelope, TaskResult
from .ports import ITaskExecutor

WRITE_TASKS = frozenset({ "implement", "build", "repair" })

OUTCOME_RULE = """
Make the very last line of your answer exactly one of:
OUTCOME: IMPLEMENTED
OUTCOME: NO_CHANGES - <why nothing needed changing>
OUTCOME: ANSWERED - <the answer in a few words>
OUTCOME: BLOCKED - <what stopped you, and who can clear it>
Use BLOCKED whenever you stopped before meeting the request, for example because of
uncommitted changes you must not overwrite. Use ANSWERED only when the request told you to change
nothing and you have answered it in full.
"""

BLOCKED   = "blocked"
UNCHANGED = "completed_without_changes"
DONE      = "implemented"
ANSWERED  = "answered"

_MARKER = re.compile( r"^\W*OUTCOME:\s*(IMPLEMENTED|NO_CHANGES|ANSWERED|BLOCKED)\b[\s:—-]*(.*?)\W*$", re.IGNORECASE )
_OPENS_BLOCKED = re.compile( r"^\W*(?:i(?:'m| am| was)\s+)?blocked\b", re.IGNORECASE )

# The requester's own words, so an agent cannot excuse unfinished work by calling it a question.
_CHANGE_NOTHING = re.compile(
    r"\b(?:read|discovery|inspection)[- ]only\b|\bmake no changes\b|\bno (?:repo|file|code) (?:edits|changes)\b"
    r"|\b(?:do not|don't) (?:modify|change|edit) any(?:thing| files)\b"
    r"|\b(?:modify|change|edit) (?:nothing|no files)\b(?! (?:else|other|outside|except|besides|beyond|but|in)\b)",
    re.IGNORECASE )

# Stricter: the whole request is a look, so "no changes" is its right ending and not a job left undone.
# "Implement a read-only endpoint" or "check first, then fix" must not match.
_LOOK_ONLY = re.compile(
    r"\b(?:read|discovery|inspection|diagnostic)[- ]only\s+(?:(?:inspection|diagnostics?|diagnosis|discovery|inventory"
    r"|verification|audit|review|request)\b(?!\s+first\b)|on\s+\w+)|\bno changes whatsoever\b", re.IGNORECASE )


def asked_for_no_changes( request: str ) -> bool:
    return _CHANGE_NOTHING.search( request ) is not None


def settled( request: str, verdict: str ) -> str:
    """The agent's verdict, held against what was asked.

    A look-only request that ends NO_CHANGES was answered. ANSWERED on a request for work is not an answer."""
    if verdict == UNCHANGED and _LOOK_ONLY.search( request ):
        return ANSWERED
    if verdict == ANSWERED and not asked_for_no_changes( request ):
        return UNCHANGED
    return verdict


def answered( request: str, answer: str ) -> bool:
    """A read-only request, answered: the one case where a write task may succeed with nothing changed."""
    return settled( request, judge( answer )[ 0 ]) == ANSWERED


def judge( answer: str ) -> tuple[ str, str ]:
    """( verdict, reason ). The last OUTCOME line decides; without one, an answer that opens "Blocked" is blocked."""
    lines = [ line.strip() for line in answer.splitlines() if line.strip()]
    for line in reversed( lines ):
        found = _MARKER.match( line )
        if found:
            word = found.group( 1 ).upper()
            verdict = { "IMPLEMENTED": DONE, "NO_CHANGES": UNCHANGED, "ANSWERED": ANSWERED, "BLOCKED": BLOCKED }[ word ]
            return verdict, found.group( 2 ).strip()
    if lines and _OPENS_BLOCKED.match( lines[ 0 ]):
        return BLOCKED, lines[ 0 ]
    return DONE, ""


class JudgedExecutor:

    def __init__( self, inner: ITaskExecutor ) -> None:
        self._inner = inner

    @property
    def performer( self ) -> str:
        return self._inner.performer

    async def execute( self, envelope: Envelope ) -> TaskResult:
        result = await self._inner.execute( envelope )
        if not result.ok or envelope.task_type not in WRITE_TASKS:
            return result
        verdict, reason = judge( result.text )
        verdict = settled( envelope.text, verdict )
        details = { **result.details, "verdict": verdict }
        if verdict in ( DONE, ANSWERED ):
            return result.model_copy( update={ "details": details })
        label = "BLOCKED" if verdict == BLOCKED else "COMPLETED WITHOUT CHANGES"
        head  = f"{ label }: { reason }" if reason else label
        return result.model_copy( update={ "ok": False, "text": f"{ head }\n\n{ result.text }",
                                            "details": { **details, "retryable": False }})
