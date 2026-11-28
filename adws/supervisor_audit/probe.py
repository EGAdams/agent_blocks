"""Sent to a machine on stdin and run by its own python3. Stdlib only, read-only; prints one JSON line."""
import json
import os
import pathlib
import socket
import subprocess
import time
from collections import Counter

HOME = pathlib.Path.home()
WORDS = ( "bridge", "supervis", "watch", "triage", "dashboard", "recept", "cashy", "scala", "relay", "recover" )


def run( *argv ):
    env = dict( os.environ, XDG_RUNTIME_DIR = f"/run/user/{ os.getuid() }" )
    try:
        return subprocess.run( argv, capture_output = True, text = True, timeout = 20, env = env ).stdout
    except ( OSError, subprocess.TimeoutExpired ):
        return ""


def units():
    out = []
    for line in run( "systemctl", "--user", "list-units", "--type=service,timer", "--all",
                     "--plain", "--no-legend", "--no-pager" ).splitlines():
        parts = line.split()
        if parts and any( w in parts[ 0 ] for w in WORDS ):
            shown = dict( l.split( "=", 1 ) for l in run( "systemctl", "--user", "show", parts[ 0 ], "-p", "MainPID",
                          "-p", "ActiveEnterTimestamp", "-p", "NRestarts", "-p", "FragmentPath" ).splitlines() if "=" in l )
            out.append( { "unit": parts[ 0 ], "state": f"{ parts[ 2 ] }/{ parts[ 3 ] }", **shown } )
    return out


def age( path ):
    return int( time.time() - path.stat().st_mtime ) if path.exists() else None


def supervisor():
    root = HOME / ".local/share/machine_supervisor"
    if not root.is_dir():
        return None
    boxes = Counter( str( p.parent.relative_to( root / "handoffs" )) for p in ( root / "handoffs" ).rglob( "*" ) if p.is_file() )
    log = ( root / "cron.log" ).read_text( errors = "replace" ).splitlines()[ -1: ] if ( root / "cron.log" ).exists() else []
    return { "watch_age_s": age( root / "watch_state.json" ), "last_watch": " ".join( log ),
             "mailboxes": dict( boxes ), "held_mail": len( list(( root / "mail_outbox" ).glob( "*" ))) }


def git( name ):
    repo = HOME / name
    if not ( repo / ".git" ).exists():
        return None
    head = run( "git", "-C", str( repo ), "rev-parse", "--short", "HEAD" ).strip()
    dirty = len( run( "git", "-C", str( repo ), "status", "--porcelain" ).splitlines())
    return { "head": head, "dirty": dirty }


cron = [ l for l in run( "crontab", "-l" ).splitlines() if "adw_machine" in l and not l.startswith( "#" )]
adw_state = HOME / ".cache/agent_bridge/adw_supervisor_state.json"
print( json.dumps( {
    "hostname": socket.gethostname(),
    "units": units(),
    "watch_cron": cron,
    "machine_supervisor": supervisor(),
    "adw_supervisor_state_age_s": age( adw_state ),
    "git": { name: git( name ) for name in ( "agent_blocks", "letta-code" ) },
} ))
