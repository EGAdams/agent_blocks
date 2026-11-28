"""One phase per machine, one for the requests, one for the report. Each says what it found as tool results."""
from __future__ import annotations

from collections import Counter

from adw_modules.data_types import PhaseParams
from adw_modules.debug_events import IDebugEvents
from sssf_roles import IPhase, IPhaseHandle

from .classify import classify
from .interfaces import IMachineProbe, IReportWriter, IRequestSource


def _params( name: str, description: str ) -> PhaseParams:
    return PhaseParams( name = name, kind = "code", owner = "supervisor-audit", description = description )


class MachinePhase( IPhase ):
    def __init__( self, machine: str, probe: IMachineProbe, events: IDebugEvents, found: list ):
        self._machine, self._probe, self._events, self._found = machine, probe, events, found

    @property
    def params( self ) -> PhaseParams:
        return _params( f"inventory-{ self._machine.lower() }",
                        f"Read { self._machine }'s services, watch cron, heartbeats, mailboxes and code version, changing nothing." )

    def act( self, handle: IPhaseHandle ) -> str:
        facts = self._probe.look( self._machine )
        self._found.append( facts )
        phase_id = handle.phase.phase_id
        if not facts.reachable:
            self._events.emit( "tool_result", phase_id, phase_name = self.params.name, text = f"unreachable: { facts.error }" )
            return f"{ self._machine }: unreachable"
        for unit in facts.facts[ "units" ]:
            self._events.emit( "tool_result", phase_id, phase_name = self.params.name,
                               text = f"{ unit[ 'unit' ] } { unit[ 'state' ] } pid={ unit.get( 'MainPID', '' ) }" )
        ms = facts.facts[ "machine_supervisor" ] or {}
        line = ( f"{ self._machine }: { len( facts.facts[ 'units' ]) } units, watch heartbeat { ms.get( 'watch_age_s' ) }s old, "
                 f"{ ms.get( 'last_watch' ) }" )
        self._events.emit( "tool_result", phase_id, phase_name = self.params.name, text = line )
        return line


class RequestPhase( IPhase ):
    def __init__( self, source: IRequestSource, events: IDebugEvents, found: list ):
        self._source, self._events, self._found = source, events, found

    @property
    def params( self ) -> PhaseParams:
        return _params( "trace-requests", "Read every open Gateway request and compare its stated phase with what is executing." )

    def act( self, handle: IPhaseHandle ) -> str:
        for view in self._source.open_requests():
            finding = classify( view )
            self._found.append( finding )
            self._events.emit( "tool_result", handle.phase.phase_id, phase_name = self.params.name,
                               text = f"{ finding.request_id } says { finding.gateway_phase }, is { finding.actual }; "
                                      f"owner { finding.owner }; quiet { finding.quiet_hours }h" )
        counts = Counter( f.actual for f in self._found )
        stuck = sum( not f.can_close_itself for f in self._found )
        return f"{ len( self._found ) } open: { dict( counts ) }; { stuck } have no deliverables and cannot close themselves"


class ReportPhase( IPhase ):
    def __init__( self, writer: IReportWriter, machines: list, requests: list ):
        self._writer, self._machines, self._requests = writer, machines, requests

    @property
    def params( self ) -> PhaseParams:
        return _params( "write-report", "Write the findings to one JSON file so the report quotes evidence, not memory." )

    def act( self, handle: IPhaseHandle ) -> str:
        return self._writer.write( self._machines, self._requests )
