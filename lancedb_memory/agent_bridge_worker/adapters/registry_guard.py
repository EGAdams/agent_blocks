"""IWriteGuard: a write task may not make an agent disappear from the post office's registry.

A coding agent once saved an `agents.json` that still parsed but listed 7 of its 21 agents, and nothing noticed.
The names are compared before and after the one task, never against the live checkout, so an agent added there
and not yet copied into this workspace fails nobody. Runs outside the jail: it only reads, and follows no symlink.
"""
from __future__ import annotations

import json
from pathlib import Path

from ..models import CheckRun

REGISTRY = "lancedb_memory/agent_comms/agents.json"


class AgentRegistryGuard:
    def __init__( self, registry: str = REGISTRY ) -> None:
        self._registry = registry

    def record( self, workdir: Path ) -> list[ str ] | None:
        """The agents listed now; None when this workspace has no readable registry to protect."""
        return self._names( Path( workdir ))

    def check( self, workdir: Path, recorded: list[ str ]) -> CheckRun:
        now = self._names( Path( workdir ))
        if now is None:
            problem = f"{ self._registry } is missing or can no longer be read as the agent list"
        elif gone := sorted( set( recorded ) - set( now )):
            problem = f"{ len( gone )} agent(s) disappeared from { self._registry }: { ', '.join( gone )}"
        else:
            problem = ""
        return CheckRun( command=[ "agent-registry-guard", self._registry ], exit_code=1 if problem else 0,
                         passed=not problem, seconds=0.0,
                         output_tail=problem or f"all { len( set( recorded ))} agents are still listed" )

    def _names( self, workdir: Path ) -> list[ str ] | None:
        try:
            root = workdir.resolve()
            path = root / self._registry
            if path.resolve() != path or not path.is_file():
                return None
            return [ str( card[ "name" ]) for card in json.loads( path.read_text( encoding="utf-8" ))[ "agents" ]]
        except ( OSError, ValueError, KeyError, TypeError, RecursionError ):
            return None
