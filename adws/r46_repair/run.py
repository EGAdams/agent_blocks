"""One repair operation as one ADW run: post-office event lines and an Object Debugger trace, then a JSON outcome."""
from __future__ import annotations

import json
import os
import sys
import uuid
from collections.abc import Callable
from pathlib import Path

ADWS = Path( __file__ ).resolve().parents[ 1 ]


def run_traced( name: str, agent: str, task_id: str, json_out: str, inputs: dict, work: Callable[[], dict ]) -> int:
    sys.path.insert( 0, str( ADWS.parent / "lancedb_memory" ))
    from machine_supervisor.adapters.live import PostOfficeSteps
    from object_trace.adw_hooks import AdwRunTrace
    from object_trace.factory import default_tracer
    from object_trace.tracer import trace_scope

    adw_id = uuid.uuid4().hex[ :8 ]
    task_id = task_id or f"local_{ adw_id }"
    root = Path( os.environ.get( "AGENT_POST_OFFICE_ROOT" ) or ADWS / "adw_data/post_office" )
    steps = PostOfficeSteps( root / "events.jsonl", agent )
    steps.adw_id = adw_id
    steps.step( task_id, "command", name )
    reply: dict = { "adw_id": adw_id }
    tracer = default_tracer()
    with trace_scope( task_id=task_id ), AdwRunTrace( tracer, name, adw_id, inputs=inputs,
                                                       task_id_of=lambda: task_id ) as hooks:
        def operate() -> None:
            try:
                reply.update( work(), ok=True )
            except ( OSError, ValueError, RuntimeError ) as exc:
                reply.update( ok=False, error=str( exc )[ :400 ])
        hooks.phase( name, operate, name )()
    steps.step( task_id, "finished" if reply[ "ok" ] else "error", f"{ name }: { reply.get( 'error', 'done' )}" )
    text = json.dumps( reply, indent=1 )
    if json_out:
        Path( json_out ).write_text( text, encoding="utf-8" )
    print( text )
    return 0 if reply[ "ok" ] else 1
