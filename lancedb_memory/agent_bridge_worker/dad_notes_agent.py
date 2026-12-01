"""DadNotesAgent: the IAgentAdapter for reading Dad's own notes on his own computer (agent `dad-notes`). Read only,
no model, no sudo, nothing written.

The prompt is JSON, one of two requests:

    {"notes": "list"}                                   inspect    read_only
    {"notes": "read", "note_id": "20261130-173744-2938"}

The answer is one run of the existing Dad Home Notes ADW (`adws/adw_dad_home_note.py`) with action `list` or `read`,
against the same local store the Notes page uses. Nothing here can save, trash or restore: those stay with
`dad-codex`. A list carries titles and dates only; a read carries the one note asked for. A request names an action
and a note id and nothing else, and both are checked here before any process starts.

Read-only work used to go through `dad-codex implement`, where a correct read was judged a write that changed
nothing and marked failed. An `inspect` task never reaches that judgement (see `service.judged_write`).
"""
from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .deploy_agent import DeployCommandFailed, IRunningDeployCommand
from .models import AgentOutcome, ClaimedTask, OutcomeKind
from .ports import IClock, Signal

PERFORMER = "dad_home_note_adw"
NOTE_ID   = r"^[0-9]{8}-[0-9]{6}-[0-9a-f]{4}$"
EXAMPLES  = '{"notes": "list"} or {"notes": "read", "note_id": "<id from the list>"}'
MAX_TEXT  = 60_000      # characters of one note's text carried back; a longer note says it was shortened


class NotesReadRequest( BaseModel ):
    """The whole request. Unknown fields are refused, so a write action cannot ride along."""
    model_config = ConfigDict( extra="forbid", frozen=True )

    notes:   Literal[ "list", "read" ]
    note_id: str | None = Field( default=None, pattern=NOTE_ID )

    def adw_args( self ) -> dict[ str, str ]:
        """The Notes ADW's own arguments: an action it already has, and never a write action."""
        return { "action": "list" } if self.notes == "list" else { "action": "read", "note_id": str( self.note_id )}


class INoteReads( Protocol ):
    def start( self, args: dict[ str, str ]) -> IRunningDeployCommand: ...


class DadNotesAgent:
    def __init__( self, reads: INoteReads, clock: IClock, poll_seconds: float = 0.5,
                  deadline_seconds: float = 120.0 ) -> None:
        self._reads, self._clock = reads, clock
        self._poll, self._deadline = poll_seconds, deadline_seconds

    def run( self, task: ClaimedTask, workdir: Path, keep_alive: Callable[[], Signal ]) -> AgentOutcome:
        request, refusal = self._request( task )
        if request is None:
            return AgentOutcome( kind=OutcomeKind.REFUSED, performer=PERFORMER,
                                 summary=f"refused by the worker: { refusal }"[ :300 ])
        try:
            running, deadline = self._reads.start( request.adw_args()), self._clock.monotonic() + self._deadline
            while ( answer := running.poll()) is None:
                signal = keep_alive()
                if signal != "continue" or self._clock.monotonic() >= deadline:
                    running.stop()
                    if signal == "lost":
                        return AgentOutcome( kind=OutcomeKind.LEASE_LOST, performer=PERFORMER )
                    if signal == "cancel":
                        return AgentOutcome( kind=OutcomeKind.CANCELLED, performer=PERFORMER,
                                             summary="cancelled before it finished" )
                    raise DeployCommandFailed( "timed out" )
                self._clock.sleep( self._poll )
        except DeployCommandFailed as exc:
            return AgentOutcome( kind=OutcomeKind.FAILED, performer=PERFORMER, retryable=True,
                                 summary=f"the Notes ADW gave no outcome ({ exc })"[ :300 ])
        return self._outcome( request, answer )

    @staticmethod
    def _request( task: ClaimedTask ) -> tuple[ NotesReadRequest | None, str ]:
        if task.operation != "inspect":
            return None, f"reading notes runs as inspect, not { task.operation }"
        try:
            raw = json.loads( task.prompt )
        except ValueError:
            return None, "the request is JSON: " + EXAMPLES
        if not isinstance( raw, dict ):
            return None, "the request is JSON: " + EXAMPLES
        try:
            request = NotesReadRequest.model_validate( raw )
        except ValidationError as exc:
            fields = ", ".join( sorted({ str( e[ "loc" ][ 0 ])[ :20 ] for e in exc.errors() if e.get( "loc" )}))
            return None, f"not a notes read ({ fields or 'shape' }); use " + EXAMPLES
        if request.notes == "read" and not request.note_id:
            return None, "a read names note_id; list first to find it"
        if request.notes == "list" and request.note_id:
            return None, "a list takes no note_id"
        return request, ""

    def _outcome( self, request: NotesReadRequest, answer: dict ) -> AgentOutcome:
        ok, line = bool( answer.get( "ok" )), str( answer.get( "line" ) or "" )[ :800 ]
        data = answer.get( "data" ) if isinstance( answer.get( "data" ), dict ) else {}
        details = { "notes": request.notes, "ok": ok, "verified": ok, "adw_id": answer.get( "adw_id" ),
                    "machine": "dadscomputer", "writes": False }
        if not ok:
            return AgentOutcome( kind=OutcomeKind.FAILED, performer=PERFORMER, details=details,
                                 summary=( line or "the note could not be read" )[ :300 ])
        if request.notes == "list":
            rows = [ self._row( n ) for n in data.get( "notes" ) or [] if isinstance( n, dict )]
            details[ "count" ] = len( rows )
            listing = "\n".join( f"- { r[ 'title' ]} (note_id { r[ 'note_id' ]}, updated { r[ 'updated_at' ] or 'unknown' })"
                                 for r in rows )
            summary = f"{ len( rows )} note(s) on Dad's computer"
            body = summary + ( ":\n" + listing if rows else "." ) + "\n\n" + json.dumps({ "notes": rows }, indent=1 )
            return AgentOutcome( kind=OutcomeKind.SUCCEEDED, performer=PERFORMER, summary=summary[ :300 ],
                                 body=body, details=details )
        note = data.get( "note" ) if isinstance( data.get( "note" ), dict ) else {}
        text = str( note.get( "text" ) or "" )
        cut  = len( text ) > MAX_TEXT
        details.update( self._row( note ), revision=str( note.get( "revision" ) or "" )[ :64 ], shortened=cut )
        title = details[ "title" ]
        summary = f"read \"{ title }\" ({ len( text )} characters)"
        body = f"Title: { title }\nNote id: { details[ 'note_id' ]}\nUpdated: { details[ 'updated_at' ] or 'unknown' }\n\n" \
               + text[ :MAX_TEXT ] + ( "\n\n[shortened: the note is longer than this answer can carry]" if cut else "" )
        return AgentOutcome( kind=OutcomeKind.SUCCEEDED, performer=PERFORMER, summary=summary[ :300 ],
                             body=body, details=details )

    @staticmethod
    def _row( note: dict ) -> dict:
        return { "note_id": str( note.get( "note_id" ) or "" )[ :40 ], "title": str( note.get( "title" ) or "Untitled" )[ :200 ],
                 "updated_at": str( note.get( "updated_at" ) or "" )[ :40 ], "characters": len( str( note.get( "text" ) or "" ))}
