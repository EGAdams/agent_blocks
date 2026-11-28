"""ComputerStatusAgent: the IAgentAdapter for a machine that offers the Bridge one thing, how it is doing (Dad's
computer, agent `dad-computer`). Read only, no model, no sudo, nothing written.

The prompt is JSON, and it must name the machine:

    {"computer": "status", "machine": "DAD"}        inspect    read_only

The answer is one run of `adws/adw_machine_mailbox.py status` on this machine: its supervisor checks right now,
todos queued and mail held. A request names an operation and a machine and nothing else, so no value from it
reaches a command line.
"""
from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Protocol

from .cashy_agent import Machine
from .deploy_agent import DeployCommandFailed, IRunningDeployCommand
from .models import AgentOutcome, ClaimedTask, OutcomeKind
from .ports import IClock, Signal

PERFORMER = "machine_mailbox_adw"
EXAMPLE   = '{"computer": "status", "machine": "%s"}'


class IStatusCommands( Protocol ):
    def start( self, machine: str ) -> IRunningDeployCommand: ...


class ComputerStatusAgent:
    def __init__( self, commands: IStatusCommands, clock: IClock, machine: Machine, poll_seconds: float = 1.0,
                  deadline_seconds: float = 180.0 ) -> None:
        self._commands, self._clock, self._machine = commands, clock, machine
        self._poll, self._deadline = poll_seconds, deadline_seconds

    def run( self, task: ClaimedTask, workdir: Path, keep_alive: Callable[[], Signal ]) -> AgentOutcome:
        refusal = self._refusal( task )
        if refusal:
            return AgentOutcome( kind=OutcomeKind.REFUSED, performer=PERFORMER,
                                 summary=f"refused by the worker: { refusal }"[ :300 ])
        try:
            running, deadline = self._commands.start( self._machine.alias ), self._clock.monotonic() + self._deadline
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
                                 summary=f"the status ADW gave no outcome ({ exc })"[ :300 ])
        return self._outcome( answer )

    def _refusal( self, task: ClaimedTask ) -> str:
        alias = self._machine.alias
        try:
            request = json.loads( task.prompt )
        except ValueError:
            request = None
        if not isinstance( request, dict ) or request.get( "computer" ) != "status":
            return "the only operation is status, as JSON: " + EXAMPLE % alias
        if task.operation != "inspect":
            return f"status runs as inspect, not { task.operation }"
        unknown = set( request ) - { "computer", "machine" }
        if unknown:
            return "unknown field(s): " + ", ".join( sorted( str( k )[ :20 ] for k in unknown ))
        machine = request.get( "machine" )
        if not isinstance( machine, str ) or not self._machine.named( machine ):
            return f"name this machine: { EXAMPLE % alias } (this worker is { alias }, { self._machine.hostname })"
        return ""

    def _outcome( self, answer: dict ) -> AgentOutcome:
        data = answer.get( "data" ) if isinstance( answer.get( "data" ), dict ) else {}
        line = str( answer.get( "line" ) or "" )[ :1000 ]
        ok   = bool( answer.get( "ok" ))
        details = { "computer": "status", "ok": ok, "verified": ok, "adw_id": answer.get( "adw_id" ),
                    "machine": { "alias": self._machine.alias, "hostname": self._machine.hostname,
                                 "agent": self._machine.agent },
                    "failing": [ str( name )[ :60 ] for name in data.get( "failing" ) or []][ :40 ]}
        body = line + ( "\n\n" + json.dumps( data, indent=1, default=str )[ :12000 ] if data else "" )
        return AgentOutcome( kind=OutcomeKind.SUCCEEDED if ok else OutcomeKind.FAILED, performer=PERFORMER,
                             summary=( line or "the status could not be read" )[ :300 ], body=body, details=details )
