#!/usr/bin/env -S uv run
# /// script
# dependencies = ["pydantic", "python-dotenv", "pyyaml", "rich"]
# ///
"""ADW Interface Dashboard Startup -- watch the dashboard come up, one phase per milestone.

    host_reachable -> host_linux -> host_memory -> host_tailscale
               -> service_up -> serving -> background_tasks -> agent_list -> agent_blocks
               -> server_status -> report_verdicts -> boot_errors -> reachable_from_here -> publish

The dashboard's machine comes from dashboard_startup/hosts.json (over SSH into its WSL
when it is not this one). It only looks: `systemctl show`, /proc, GET requests and the log. It never starts,
stops or restarts anything. Run it just after a start; on an already-running dashboard
it reports on the start that is running now.

    cd ~/agent_blocks && ~/agent_blocks/lancedb_memory/.venv/bin/python \\
        adws/adw_interface_dashboard_startup.py [--result-out FILE] [--adw-id ID]

Exit 0 when every milestone was seen; 1 otherwise. n8n reaches it as the bridge row
`dashboard_startup`.
"""
from __future__ import annotations

import argparse
import json
import socket
import sys
from pathlib import Path

_HERE = Path( __file__ ).resolve().parent
sys.path.insert( 0, str( _HERE ))

from sssf_roles import ( ConsoleLifecycleLog, ManualContextPhaseExecutor, PrintLifecycleLog,
                         SessionRunFactory, SssfConfigLoader )

from adw_modules.debug_events import SssfDebugEvents
from adw_modules.monitored_phase import MonitoredSssfPhase
from dashboard_startup.adapters import ( ShellBootLog, ShellHttpProbe, SystemdUnitProbe, TcpPortProbe, ThisMachine,
                                         UrlHttpProbe, WallClock, local_shell, wsl_over_ssh_shell )
from dashboard_startup.phases import ( BANNERS, BackgroundTasksPhase, BootErrorsPhase, EndpointPhase, MilestoneMissed,
                                       PublishPhase, ReportVerdictsPhase, ServiceUpPhase, ServingPhase,
                                       HostLinuxPhase, HostMemoryPhase, HostReachablePhase, HostTailscalePhase,
                                       ReachableFromHerePhase, StartupWatch )


def build_phases( watch: StartupWatch, port, shell, unit, http, log, here, base: str, blocks_url: str,
                  url_from_here: str, write ) -> list:
    return [
        HostReachablePhase( watch, port ),
        HostLinuxPhase( watch, shell ),
        HostMemoryPhase( watch, shell ),
        HostTailscalePhase( watch, shell ),
        ServiceUpPhase( watch, unit, 300 ),
        ServingPhase( watch, http, f"{ base }/dashboard.html", 120 ),
        BackgroundTasksPhase( watch, log, 60 ),
        EndpointPhase( watch, http, "agent_list", "The pre-warmed agent list answers.", f"{ base }/api/agents", 90 ),
        EndpointPhase( watch, http, "agent_blocks", "The Agent Blocks documentation server answers.", blocks_url, 60 ),
        EndpointPhase( watch, http, "server_status", "Server Management answers.", f"{ base }/api/servers", 60 ),
        ReportVerdictsPhase( watch, log, 120 ),
        BootErrorsPhase( watch, log ),
        ReachableFromHerePhase( watch, here, f"{ url_from_here }/dashboard.html" ),
        PublishPhase( watch, write ),
    ]


def main( argv: list[ str ]) -> int:
    parser = argparse.ArgumentParser( description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter )
    parser.add_argument( "prompt", nargs="?", default="watch the dashboard start" )
    parser.add_argument( "--unit", default="dashboard-server.service" )
    parser.add_argument( "--base-url", default="http://127.0.0.1:8765" )
    parser.add_argument( "--agent-blocks-url", default="http://localhost:8931/" )
    parser.add_argument( "--log", default="/tmp/dashboard_8765.log" )
    parser.add_argument( "--watching-from", default=socket.gethostname(), help="key in hosts.json; 'local' = this machine" )
    parser.add_argument( "--result-out", default="" )
    parser.add_argument( "--config", default="adws/adw_sssf_config/sssf.config.yaml" )
    parser.add_argument( "--adw-id", default=None )
    args = parser.parse_args( argv )

    def write( result: dict ) -> None:
        body = json.dumps( result )
        Path( args.result_out ).write_text( body + "\n" ) if args.result_out else print( body )

    bootstrap = PrintLifecycleLog()
    loader = SssfConfigLoader( bootstrap )
    cfg = loader.load( args.config )
    loader.validate( cfg, [] )
    run = SessionRunFactory( bootstrap ).create( cfg, args.adw_id )
    executor = ManualContextPhaseExecutor( bootstrap )
    ConsoleLifecycleLog( run )
    watch = StartupWatch( WallClock())
    host = json.loads(( _HERE / "dashboard_startup" / "hosts.json" ).read_text()).get( args.watching_from )
    shell = wsl_over_ssh_shell( host[ "windows" ], host[ "distro" ]) if host else local_shell()
    port = TcpPortProbe( host[ "windows" ].split( "@" )[ -1 ]) if host else ThisMachine()
    phases = build_phases( watch, port, shell, SystemdUnitProbe( shell, args.unit ), ShellHttpProbe( shell ),
                           ShellBootLog( shell, args.log, [ *BANNERS.values(), "[report-verdict]", "Traceback (most recent" ]),
                           UrlHttpProbe(), args.base_url, args.agent_blocks_url,
                           host[ "url_from_here" ] if host else args.base_url, write )
    events = SssfDebugEvents( run )
    monitored = [ MonitoredSssfPhase( phase, run.adw_id, phase.params.name, events ) for phase in phases ]
    try:
        for phase in monitored:
            try:
                executor.execute( run, phase )
            except MilestoneMissed:
                continue                      # later phases still say what they can; publish reports
    finally:
        for phase in monitored:
            phase.close()
    return run.finish( accepted=not watch.problems,
                       reason="; ".join( watch.problems )[ :300 ] or "the dashboard started" )


if __name__ == "__main__":
    sys.exit( main( sys.argv[ 1: ]))
