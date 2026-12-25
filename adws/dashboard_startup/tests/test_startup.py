import json
import os
import time

from adw_interface_dashboard_startup import build_phases
from dashboard_startup.adapters import ShellBootLog, local_shell
from dashboard_startup.phases import BANNERS, MilestoneMissed, StartupWatch
from n8n_bridge.table import load_table

GOOD_LOG = "Dashboard server on x\n" + "\n".join( BANNERS.values()) + "\n[report-verdict] warmed 3 report verdicts\n"


class Clock:
    t = 1000.0

    def now( self ):
        return self.t

    def sleep( self, seconds ):
        self.t += seconds


class Unit:
    def __init__( self, since ):
        self.since = since

    def active_since( self ):
        return self.since


class Http:
    def __init__( self, down=()):
        self.down = down

    def status( self, url, timeout ):
        return 0 if any( part in url for part in self.down ) else 200


class Log:
    def __init__( self, text ):
        self.text = text

    def current_boot( self, since ):
        return self.text


class Port:
    def answers( self ):
        return True


class Shell:
    def __init__( self, free_kb=3_000_000, swap_free_kb=2_000_000, tailscale="active" ):
        self.memory = ( f"MemTotal: 6000000 kB\nMemAvailable: { free_kb } kB\nSwapTotal: 2000000 kB\n"
                        f"SwapFree: { swap_free_kb } kB\nLoad: 77\nBig: python 729 MB\nMany: 195 cron\n" )
        self.tailscale = tailscale

    def run( self, script, timeout ):
        if script == "echo ok\n":
            return "ok\n"
        return self.tailscale if "tailscaled" in script else self.memory


class Handle:
    def log( self, **values ):
        pass


def watch_start( since=999.0, down=(), text=GOOD_LOG, shell=None ):
    watch, results = StartupWatch( Clock()), []
    for phase in build_phases( watch, Port(), shell or Shell(), Unit( since ), Http( down ), Log( text ), Http( down ),
                               "http://d", "http://blocks", "http://here", results.append ):
        try:
            phase.act( Handle())
        except MilestoneMissed:
            pass
    return results[ 0 ]


def test_a_good_start_is_started_with_no_problems():
    result = watch_start()
    assert result[ "outcome" ] == "started" and result[ "problems" ] == []


def test_a_dashboard_that_never_serves_reports_the_rest_as_not_observed():
    result = watch_start( down=( "http://d/dashboard.html", ))
    assert result[ "outcome" ] == "failed"
    assert sum( "never served" in problem for problem in result[ "problems" ]) == 5


def test_a_missing_thread_and_a_traceback_are_each_named():
    text = GOOD_LOG.replace( BANNERS[ "ssh-poll" ], "" ) + "Traceback (most recent call last):\n"
    problems = watch_start( text=text )[ "problems" ]
    assert problems == [ "background_tasks: no banner from: ssh-poll", "boot_errors: 1 traceback(s)" ]


def test_only_the_latest_start_is_read_and_a_stale_log_is_not_believed( tmp_path ):
    path = tmp_path / "log"
    path.write_text( "Dashboard server on a\nTraceback\nDashboard server on b\nfine\nnoise\n" )
    log = ShellBootLog( local_shell(), str( path ), [ "fine", "Traceback" ])
    assert log.current_boot( 0 ) == "Dashboard server on b\nfine\n"
    os.utime( path, ( 10, 10 ))
    assert log.current_boot( time.time()) is None


def test_a_host_out_of_memory_is_the_cause_and_nothing_on_it_is_probed_further():
    result = watch_start( shell=Shell( free_kb=200_000, swap_free_kb=0, tailscale="activating" ), down=( "http://here", ))
    assert result[ "cause" ].startswith( "host_memory: the dashboard's Linux (WSL) is OUT OF MEMORY" )
    assert "195 cron" in result[ "cause" ] and "python 729 MB" in result[ "cause" ]
    assert "service_up: not observed: that Linux is out of memory" in result[ "problems" ]


def test_the_bridge_row_names_the_phases_the_adw_runs():
    phases = build_phases( StartupWatch( Clock()), Port(), Shell(), Unit( 1 ), Http(), Log( "" ), Http(),
                           "b", "c", "d", print )
    assert load_table()[ "dashboard_startup" ].phases == [ phase.params.name for phase in phases ]
