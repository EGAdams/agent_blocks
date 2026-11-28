#!/usr/bin/env -S uv run
# /// script
# dependencies = ["pydantic", "python-dotenv", "pyyaml", "rich"]
# ///
"""ADW Supervisor Inventory -- what is actually supervising, on every machine, and what each open request is doing.

    cd ~/agent_blocks && lancedb_memory/.venv/bin/python adws/adw_supervisor_inventory.py [--machine BATI ...]

Read-only: it probes the machines over SSH and GETs the Gateway's requests. It never submits, restarts,
resends or acknowledges anything. The one thing it writes is its report in adws/adw_data/supervisor_audit/.
Exit 0: every machine answered and no request is abandoned. Exit 1 otherwise.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from contextlib import ExitStack
from pathlib import Path

_HERE = Path( __file__ ).resolve().parent
sys.path.insert( 0, str( _HERE ))
if os.getenv( "ADWS_DIR" ):                      # run from a copy against another checkout's shared modules
    sys.path.insert( 1, os.environ[ "ADWS_DIR" ])

from sssf_roles import ( ManualContextPhaseExecutor, PrintLifecycleLog, SessionRunFactory, SssfConfigLoader )

from adw_modules.debug_events import SssfDebugEvents
from adw_modules.monitored_phase import MonitoredSssfPhase
from supervisor_audit.adapters import GatewayRequestSource, JsonReportWriter, SshMachineProbe
from supervisor_audit.phases import MachinePhase, ReportPhase, RequestPhase

GATEWAY = "https://bridge.americansjewelry.com/api/agent-bridge/v1"


def main( argv: list[ str ]) -> int:
    parser = argparse.ArgumentParser( description = __doc__, formatter_class = argparse.RawDescriptionHelpFormatter )
    parser.add_argument( "--machine", action = "append", help = "only these (default: all in machines.json)" )
    parser.add_argument( "--token-file", default = "~/.config/agent_bridge/toyota_client_token" )
    parser.add_argument( "--machines-file", default = "adws/machine_supervisor/machines.json" )
    parser.add_argument( "--config", default = "adws/adw_sssf_config/sssf.config.yaml" )
    args = parser.parse_args( argv )

    log = PrintLifecycleLog()
    loader = SssfConfigLoader( log )
    cfg = loader.load( args.config )
    loader.validate( cfg, [])
    run = SessionRunFactory( log ).create( cfg, None )
    executor = ManualContextPhaseExecutor( log )
    events = SssfDebugEvents( run )

    catalog = json.loads( Path( args.machines_file ).read_text())[ "machines" ]
    names = args.machine or [ m[ "name" ] for m in catalog ]
    probe = SshMachineProbe( catalog, _HERE / "supervisor_audit" / "probe.py" )
    source = GatewayRequestSource( GATEWAY, Path( args.token_file ).expanduser())
    writer = JsonReportWriter( Path( "adws/adw_data/supervisor_audit" ))

    machines: list = []
    requests: list = []
    steps = [ MachinePhase( name, probe, events, machines ) for name in names ]
    steps += [ RequestPhase( source, events, requests ), ReportPhase( writer, machines, requests )]
    with ExitStack() as cleanup:
        phases = [ MonitoredSssfPhase( step, run.adw_id, f"step-{ i }", events ) for i, step in enumerate( steps )]
        for phase in phases:
            cleanup.callback( phase.close )
        for phase in phases:
            executor.execute( run, phase )

    down = [ m.machine for m in machines if not m.reachable ]
    abandoned = [ r for r in requests if r.actual in ( "abandoned", "never_started" )]
    reason = f"{ len( requests ) } open requests, { len( abandoned ) } with nothing happening; unreachable: { down or 'none' }"
    return run.finish( accepted = not down and not abandoned, reason = reason )


if __name__ == "__main__":
    sys.exit( main( sys.argv[ 1: ]))
