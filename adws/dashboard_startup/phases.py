"""One phase per thing that happens while the dashboard starts. A phase waits for its milestone, then says so."""
from __future__ import annotations

from typing import Callable

from adw_modules.data_types import PhaseParams
from sssf_roles import IPhase, IPhaseHandle

from .interfaces import IBootLog, IClock, IHostShell, IHttpProbe, IPortProbe, IUnitProbe

#: One line per background task in the dashboard's `startup_tasks()` and `service_monitor_task()`.
BANNERS = {
    "agent-blocks-autostart":     "Ensuring the Agent Blocks",
    "letta-log-pull":             "Pulling Letta server logs",
    "agent-list-prewarm":         "Pre-warming /api/agents",
    "health-poll":                "Polling server health",
    "ssh-poll":                   "SSH connections every",
    "chatgpt-provider-poll":      "Polling chatgpt-plus-pro",
    "report-verdict-warm":        "Auditing statement reports",
    "claude-token-rate-sample":   "Sampling Claude Code SDK",
    "model-usage-sample":         "Sampling model usage",
    "service-management-monitor": "Monitoring API, watchdog",
}


class StartupWatch:
    """What the phases share for one run. `serving` gates everything that needs a live dashboard."""

    def __init__( self, clock: IClock ):
        self.clock = clock
        self.since: float | None = None
        self.serving = False
        self.blocked = ""          # why nothing on the dashboard's machine can be looked at
        self.problems: list[ str ] = []
        self.milestones: dict[ str, float ] = {}

    def wait_for( self, look: Callable[[], bool ], seconds: float ) -> bool:
        deadline = self.clock.now() + seconds
        while not look():
            if self.clock.now() >= deadline:
                return False
            self.clock.sleep( 1.0 )
        return True

    def result( self ) -> dict:
        return { "outcome": "failed" if self.problems else "started", "problems": self.problems,
                 "cause": self.problems[ 0 ] if self.problems else "",
                 "seconds_after_start": self.milestones }


class MilestoneMissed( RuntimeError ):
    """Turns the phase red. The watch already holds why."""


class MilestonePhase( IPhase ):
    name = ""
    description = ""
    needs_serving = True
    on_dashboard_host = True

    def __init__( self, watch: StartupWatch ):
        self._watch = watch

    @property
    def params( self ) -> PhaseParams:
        return PhaseParams( name=self.name, kind="code", owner="dashboard_startup", description=self.description )

    def act( self, handle: IPhaseHandle ) -> str:
        if self.on_dashboard_host and self._watch.blocked:
            self._miss( f"not observed: { self._watch.blocked }" )
        if self.needs_serving and not self._watch.serving:
            self._miss( "not observed: the dashboard never served a page" )
        found = self.observe()
        if self._watch.since is not None:
            self._watch.milestones[ self.name ] = round( self._watch.clock.now() - self._watch.since, 1 )
        handle.log( found=found, seconds_after_start=self._watch.milestones.get( self.name ))
        return found

    def observe( self ) -> str:
        raise NotImplementedError

    def _miss( self, why: str ) -> None:
        self._watch.problems.append( f"{ self.name }: { why }" )
        raise MilestoneMissed( why )


class HostPhase( MilestonePhase ):
    """A check on the machine under the dashboard. These run before anything that assumes it works."""
    needs_serving, on_dashboard_host = False, False


class HostReachablePhase( HostPhase ):
    name, description = "host_reachable", "The dashboard's computer (its Windows side) answers on the network."

    def __init__( self, watch: StartupWatch, port: IPortProbe ):
        super().__init__( watch )
        self._port = port

    def observe( self ) -> str:
        if not self._port.answers():
            self._watch.blocked = "the dashboard's computer does not answer"
            self._miss( "the dashboard's computer does not answer: it is off, asleep or off the network" )
        return "answers"


class HostLinuxPhase( HostPhase ):
    name, description = "host_linux", "The Linux (WSL) that runs the dashboard runs a command."

    def __init__( self, watch: StartupWatch, shell: IHostShell ):
        super().__init__( watch )
        self._shell = shell

    def observe( self ) -> str:
        if self._watch.blocked:
            self._miss( f"not observed: { self._watch.blocked }" )
        if ( self._shell.run( "echo ok\n", 90 ) or "" ).strip() != "ok":
            self._watch.blocked = "the dashboard's Linux does not run commands"
            self._miss( "the dashboard's Linux (WSL) does not run commands: stopped or hung" )
        return "runs commands"


MEMORY_SCRIPT = """cat /proc/meminfo
echo "Load: $(cut -d' ' -f1 /proc/loadavg)"
ps -eo rss=,comm= --sort=-rss | head -n 3 | awk '{printf "Big: %s %d MB\\n", $2, $1/1024}'
ps -eo comm= | sort | uniq -c | sort -rn | awk '$1>=50{printf "Many: %d %s\\n", $1, $2}'
"""


class HostMemoryPhase( HostPhase ):
    name, description = "host_memory", "That Linux has memory left: not out of RAM with swap full."

    def __init__( self, watch: StartupWatch, shell: IHostShell ):
        super().__init__( watch )
        self._shell = shell

    def observe( self ) -> str:
        if self._watch.blocked:
            self._miss( f"not observed: { self._watch.blocked }" )
        lines = [ line.split( ":", 1 ) for line in ( self._shell.run( MEMORY_SCRIPT, 90 ) or "" ).splitlines() if ":" in line ]
        values = { key: rest.strip() for key, rest in lines }
        try:
            total, free, swap, swap_free = ( int( values[ key ].split()[ 0 ]) // 1024
                                             for key in ( "MemTotal", "MemAvailable", "SwapTotal", "SwapFree" ))
        except ( KeyError, ValueError ):
            self._miss( "its memory figures could not be read" )
        state = ( f"{ free } MB of { total } MB free, swap { swap - swap_free }/{ swap } MB used, "
                  f"load { values.get( 'Load', '?' )}" )
        if free < total * 0.10 and swap_free <= swap * 0.05:
            big = ", ".join( rest.strip() for key, rest in lines if key == "Big" )
            many = ", ".join( rest.strip() for key, rest in lines if key == "Many" )
            self._watch.blocked = "that Linux is out of memory"
            self._miss( f"the dashboard's Linux (WSL) is OUT OF MEMORY: { state }. Biggest: { big }."
                        + ( f" Piled up: { many } processes." if many else "" ))
        return state


class HostTailscalePhase( HostPhase ):
    name, description = "host_tailscale", "Tailscale, the way in from other machines, is active there."

    def __init__( self, watch: StartupWatch, shell: IHostShell ):
        super().__init__( watch )
        self._shell = shell

    def observe( self ) -> str:
        state = ( self._shell.run( "systemctl is-active tailscaled || true\n", 60 ) or "" ).strip() or "no answer"
        if state != "active":
            self._miss( f"Tailscale on the dashboard's Linux is '{ state }', so other machines cannot reach it" )
        return state


class ReachableFromHerePhase( HostPhase ):
    name, description = "reachable_from_here", "The page loads from the machine doing the watching."

    def __init__( self, watch: StartupWatch, http: IHttpProbe, url: str ):
        super().__init__( watch )
        self._http, self._url = http, url

    def observe( self ) -> str:
        if self._http.status( self._url, 20 ) != 200:
            self._miss( f"the page does not load from here ({ self._url })" )
        return "HTTP 200"


class ServiceUpPhase( MilestonePhase ):
    name, description, needs_serving = "service_up", "systemd says the dashboard's unit is active.", False

    def __init__( self, watch: StartupWatch, unit: IUnitProbe, seconds: float ):
        super().__init__( watch )
        self._unit, self._seconds = unit, seconds

    def observe( self ) -> str:
        def look() -> bool:
            self._watch.since = self._unit.active_since()
            return self._watch.since is not None
        if not self._watch.wait_for( look, self._seconds ):
            self._miss( f"the unit was not active after { self._seconds:.0f}s" )
        return "active"


class ServingPhase( MilestonePhase ):
    name, description, needs_serving = "serving", "The port answers with the dashboard page.", False

    def __init__( self, watch: StartupWatch, http: IHttpProbe, url: str, seconds: float ):
        super().__init__( watch )
        self._http, self._url, self._seconds = http, url, seconds

    def observe( self ) -> str:
        if self._watch.since is None:
            self._miss( "not observed: the unit is not active" )
        if not self._watch.wait_for( lambda: self._http.status( self._url, 10 ) == 200, self._seconds ):
            self._miss( f"no page after { self._seconds:.0f}s" )
        self._watch.serving = True
        return "HTTP 200"


class BackgroundTasksPhase( MilestonePhase ):
    name, description = "background_tasks", "Every boot thread printed its banner in this start's log."

    def __init__( self, watch: StartupWatch, log: IBootLog, seconds: float ):
        super().__init__( watch )
        self._log, self._seconds = log, seconds

    def observe( self ) -> str:
        missing = list( BANNERS )

        def look() -> bool:
            text = self._log.current_boot( self._watch.since )
            if text is not None:
                missing[ : ] = [ label for label in missing if BANNERS[ label ] not in text ]
            return not missing

        if not self._watch.wait_for( look, self._seconds ):
            self._miss( f"no banner from: { ', '.join( missing )}" )
        return f"{ len( BANNERS )} banners"


class EndpointPhase( MilestonePhase ):
    """A thing that starts after the page does, seen by the URL that shows it."""

    def __init__( self, watch: StartupWatch, http: IHttpProbe, name: str, description: str, url: str, seconds: float ):
        super().__init__( watch )
        self.name, self.description = name, description
        self._http, self._url, self._seconds = http, url, seconds

    def observe( self ) -> str:
        if not self._watch.wait_for( lambda: self._http.status( self._url, 45 ) == 200, self._seconds ):
            self._miss( f"no HTTP 200 after { self._seconds:.0f}s" )
        return "HTTP 200"


class ReportVerdictsPhase( MilestonePhase ):
    name, description = "report_verdicts", "The one-shot audit of statement reports finished."

    def __init__( self, watch: StartupWatch, log: IBootLog, seconds: float ):
        super().__init__( watch )
        self._log, self._seconds = log, seconds

    def observe( self ) -> str:
        def look() -> bool:
            text = self._log.current_boot( self._watch.since ) or ""
            return "[report-verdict] warmed" in text or "[report-verdict] warm-up skipped" in text

        if not self._watch.wait_for( look, self._seconds ):
            self._miss( f"not finished after { self._seconds:.0f}s" )
        if "[report-verdict] warm-up skipped" in self._log.current_boot( self._watch.since ):
            self._miss( "the warm-up gave up" )
        return "warmed"


class BootErrorsPhase( MilestonePhase ):
    name, description, needs_serving = "boot_errors", "No Python traceback in this start's log.", False

    def __init__( self, watch: StartupWatch, log: IBootLog ):
        super().__init__( watch )
        self._log = log

    def observe( self ) -> str:
        text = None if self._watch.since is None else self._log.current_boot( self._watch.since )
        if text is None:
            self._miss( "this start's log could not be read" )
        count = text.count( "Traceback (most recent call last)" )
        if count:
            self._miss( f"{ count } traceback(s)" )
        return "none"


class PublishPhase( IPhase ):
    """Always runs, so a bad start still leaves a result file saying what was missed."""

    def __init__( self, watch: StartupWatch, write: Callable[[ dict ], None ]):
        self._watch, self._write = watch, write

    @property
    def params( self ) -> PhaseParams:
        return PhaseParams( name="publish", kind="code", owner="dashboard_startup",
                            description="Write the result: started, or what was missed." )

    def act( self, handle: IPhaseHandle ) -> str:
        result = self._watch.result()
        self._write( result )
        handle.log( outcome=result[ "outcome" ], problems=len( result[ "problems" ]))
        return result[ "outcome" ]
