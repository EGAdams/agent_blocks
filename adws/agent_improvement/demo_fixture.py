"""Synthetic Sydney worker and prompt shared by the offline tests and the n8n demo."""
from __future__ import annotations

import json

from . import rsi
from .patching import sha256


PROMPT = """You are Sydney.
{{roster}}

THE STAR TREK BRIDGE
star_trek_bridge: read-only questions ("hello-world: hi", "machine-ops@machine_ops: ..."), {{allowed_agents}}.
ROUTE: star_trek_bridge | <agent>@<workspace>: <request>

LIMITS
Never claim work that did not run.
"""
FIND    = '"machine-ops@machine_ops: ...")'
FIXED   = '"machine-ops@machine_ops: {\\"operation\\":\\"status\\",\\"unit\\":\\"x.service\\"}" -- STRICT_JSON)'
UNITS   = { "machine-ops-status": "adw-supervisor.service", "machine-ops-health-variation": "dashboard-server.service" }


class FakeSydney( rsi.IAgentRunner ):
    """Prose to machine-ops until the prompt says STRICT_JSON; then the schema's JSON. Records every run."""

    def __init__( self, store, broken_held_out: bool = False, broken_regression: bool = False ):
        self._store, self._broken, self._broken_regression, self.runs = store, broken_held_out, broken_regression, []

    @property
    def runtime_kind( self ):
        return rsi.AgentRuntimeKind.GENERIC

    def run( self, request ):
        wrapper = self._store.revisions.get_revision( "sydney", request.wrapper_revision )
        body    = self._store.body( "sydney", wrapper.system_message_revision )
        strict  = "STRICT_JSON" in body
        self.runs.append(( request.task_name, request.wrapper_revision ))
        task_id = f"t_{ len( self.runs ):04d}"
        calls: list = []
        if request.task_name == "no-bridge-needed":
            return rsi.RunResult( run_id=request.run_id, agent_name="sydney", task_name=request.task_name,
                                  output_text="I handle code, agents and the Bridge.",
                                  tool_calls=[ _call( 0, "usage.estimate", { "source": "prompt_chars/4" }, "100" )],
                                  token_usage=rsi.TokenUsage( prompt_tokens=100, total_tokens=100 ))
        if request.task_name == "hello-world":
            agent, extra, ok = "hello-world", "hello-world: hi", not ( self._broken_regression and strict )
        else:
            unit = UNITS[ request.task_name ]
            agent = "machine-ops"
            held_out_broken = self._broken and request.task_name.endswith( "variation" ) and strict
            if held_out_broken:                                    # the candidate sends the variation to the wrong agent
                agent, extra, ok = "printer", "printer@machine_ops: " + json.dumps({ "operation": "status" }), False
            elif strict:
                extra, ok = 'machine-ops@machine_ops: ' + json.dumps({ "operation": "status", "unit": unit }), True
            else:
                extra, ok = f"machine-ops@machine_ops: check status of { unit }", False
        calls.append( _call( 0, "route.star_trek_bridge", { "extra": extra }, "ran" ))
        calls.append( _call( 1, "bridge.validate", {}, json.dumps({ "status": "success", "agent": agent,
                                                                     "workspace": "machine_ops" if agent == "machine-ops" else None })))
        calls.append( _call( 2, "bridge.submit", {}, json.dumps({ "status": "success", "task_id": task_id })))
        calls.append( _call( 3, "bridge.retrieve", {}, json.dumps({ "status": "success", "ok": ok })))
        calls.append( _call( 4, "usage.estimate", { "source": "prompt_chars/4", "task_id": task_id }, "120" ))
        reply = f"Submitted { task_id }. " + ( "It came back active." if ok else "Machine Ops refused the request." )
        return rsi.RunResult( run_id=request.run_id, agent_name="sydney", task_name=request.task_name, output_text=reply,
                              tool_calls=calls, token_usage=rsi.TokenUsage( prompt_tokens=120, total_tokens=120 ))


def _call( i, name, args, summary ):
    return rsi.ToolCallRecord( order_index=i, tool_name=name, arguments_json=json.dumps( args ), result_summary=summary )


class MemoryEnvironment:
    """IArtifactEnvironment in memory. `loaded` reports what is held now, as the real check does."""

    def __init__( self, name: str, body: str, requires_person: bool ):
        self.name, self.body, self.requires_person, self.writes = name, body, requires_person, 0

    def read( self ):
        return self.body

    def write( self, body ):
        self.body, self.writes = body, self.writes + 1

    def loaded( self, expected ):
        return sha256( self.body ), sha256( self.body ) == sha256( expected )

    def describe( self ):
        return f"{ self.name }: memory"
