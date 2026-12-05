#!/usr/bin/env python3
"""R46 terminal ADW: validated commands, visible scrollback control and desktop operations on Rosemary46.

Actions (one per run, each recorded in the ADW Object Debugger under agent `r46-terminal`):
  send       run one validated command in its own window of the persistent tmux session `chatgpt-r46`
  read       a job's output in pages (stdout or stderr), with its exit status
  status     a job's state without its output
  interrupt  Ctrl-C to a running job (default: the job on screen)
  reconnect  make sure the session exists; report it
  foreground bring the Windows Terminal attached to the session to the front
  view       move what the Windows Terminal shows: scroll, page, top/bottom, scrollback, search, clear, show, capture
  desktop    Windows desktop operations (r46_terminal/desktop.py)
"""
from __future__ import annotations

import argparse
import base64
import fcntl
import hashlib
import json
import os
import re
import shutil
import socket
import subprocess
import time
import uuid
import sys
from pathlib import Path

sys.path.insert( 0, str( Path( __file__ ).resolve().parent ) )
from r46_terminal.commands import Plan, Refused, RootedPaths, default_registry
from r46_terminal.desktop import DesktopPlanner, DesktopRequest, WslPaths
from r46_terminal.jobs import JobFiles, DEFAULT_PAGE_LINES
from r46_terminal.view import ViewRequest, default_controls, read_state, search_hits

SESSION = "chatgpt-r46"
TMUX = [ "/usr/bin/tmux", "-L", SESSION, "-f", "/dev/null" ]
HOME = Path.home()
ENV = { "HOME": str( HOME ), "USER": "adamsl", "LOGNAME": "adamsl", "TERM": "xterm-256color",
        "PATH": "/usr/bin:/bin", "LANG": "C.UTF-8" }
COMMANDS = {
    "hostname": [ "/usr/bin/hostname" ],
    "whoami": [ "/usr/bin/whoami" ],
    "date": [ "/usr/bin/date" ],
    "tmux list-sessions": [ *TMUX, "list-sessions" ],
    "sleep 30": [ "/usr/bin/sleep", "30" ],
    "sleep 120": [ "/usr/bin/sleep", "120" ],
}
ROOTS = [ HOME, Path( "/mnt/c/Users/rbarn" ) ]
#: The window shows the banner, streams stdout live (tee), then stderr. Output files outlive the window;
#: `exit` holds the command's own status. stdin is /dev/null, so nothing can wait on the keyboard, and
#: ulimit -f (512-byte blocks) stops a runaway command at 100 MB per stream.
WRAPPER = ( 'printf "[%s] $ %s\\n" "$3" "$1"; d=$2; c=$3; shift 3; ulimit -f 204800; '
            'cd "$c" || { echo 126 >"$d/exit"; exit 126; }; '
            '{ "$@" </dev/null 2>"$d/stderr"; echo $? >"$d/exit"; } | /usr/bin/tee "$d/stdout"; '
            'cat "$d/stderr" >&2; rc=$(cat "$d/exit" 2>/dev/null || echo 1); exit "$rc"' )
TASK_ID = re.compile( r"t_[0-9a-f]{24}" )
POWERSHELL = "/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe"
#: Seconds `send` waits for the command to finish so a quick command answers in one request.
SEND_WAIT = 8.0
#: Job windows kept in tmux. Older finished ones are closed automatically; their output stays readable.
KEEP_WINDOWS = 60


def tmux( *args: str, check: bool = True ) -> subprocess.CompletedProcess[ str ]:
    return subprocess.run( [ *TMUX, *args ], env=ENV, cwd=HOME, text=True,
                           capture_output=True, check=check, timeout=5 )


def tmux_out( *args: str ) -> str:
    return tmux( *args ).stdout


def reconnect() -> dict:
    if tmux( "has-session", "-t", "=" + SESSION, check=False ).returncode:
        tmux( "new-session", "-d", "-s", SESSION, "-n", "ready", "-c", str( HOME ), "/usr/bin/sleep", "infinity" )
    tmux( "set-option", "-g", "history-limit", "50000" )
    tmux( "set-option", "-gw", "remain-on-exit", "on" )
    tmux( "set-option", "-gw", "remain-on-exit-format", "" )
    pid = int( tmux_out( "display-message", "-p", "-t", SESSION + ":ready", "#{pid}" ) )
    clients = int( tmux_out( "display-message", "-p", "-t", SESSION, "#{session_attached}" ) or 0 )
    windows = tmux_out( "list-windows", "-t", SESSION, "-F", "#{window_name}" ).count( "\n" )
    return { "session": SESSION, "server_pid": pid, "attached_clients": clients, "windows": windows }


def state_root() -> Path:
    return HOME / ".local/share/r46-terminal"


def jobs() -> JobFiles:
    return JobFiles( state_root() / "jobs" )


def session_cwd() -> Path:
    """The session's working directory, which survives between Bridge requests."""
    try:
        saved = Path( ( state_root() / "cwd" ).read_text().strip() )
        if saved.is_dir() and RootedPaths( ROOTS ).resolve( str( saved ), HOME ) == saved:
            return saved
    except ( OSError, Refused ):
        pass
    return HOME


def command_plan( command: str, cwd: Path ) -> Plan:
    """A validated grammar command, or one of the fixed commands."""
    plan = default_registry().plan( command, cwd, RootedPaths( ROOTS ) )
    if plan:
        return plan
    if command in COMMANDS:
        return Plan( argv=COMMANDS[ command ], display=command )
    if command == "scala cabinet":
        return Plan( argv=[ "/usr/bin/ls", "-ld", "--", "/mnt/c/Users/rbarn/file_cabinet" ], display=command )
    if command != "scala solicitation":
        raise Refused( "command is outside the R46 command set "
                       f"(supported: {', '.join( default_registry().names )}, {', '.join( COMMANDS )})" )
    folder = Path( "/mnt/c/Users/rbarn/file_cabinet/documents_511/solicitation" )
    if not folder.is_dir() or folder.resolve() != folder:
        raise Refused( f"Scala solicitation directory is absent at the R46 cabinet path {folder}" )
    return Plan( argv=[ "/usr/bin/ls", "-la", "--quoting-style=escape", "--", str( folder ) ], display=command )


def windows() -> list[ dict ]:
    rows = tmux_out( "list-panes", "-s", "-t", SESSION, "-F",
                     "#{window_index}\t#{window_name}\t#{pane_id}\t#{pane_dead}\t#{pane_dead_status}\t#{window_active}" )
    out = []
    for row in rows.splitlines():
        index, name, pane, dead, code, active = row.split( "\t" )
        out.append( { "index": int( index ), "name": name, "pane": pane, "dead": dead == "1",
                      "code": code, "active": active == "1" } )
    return out


def find_job( job: str ) -> dict | None:
    return next( ( w for w in windows() if w[ "name" ] == job ), None )


def archive_old_windows() -> int:
    """Close the oldest finished job windows beyond KEEP_WINDOWS. Their output files are kept."""
    finished = [ w for w in windows() if TASK_ID.fullmatch( w[ "name" ] ) and w[ "dead" ] and not w[ "active" ] ]
    excess = len( [ w for w in windows() if TASK_ID.fullmatch( w[ "name" ] ) ] ) - KEEP_WINDOWS + 1
    closed = 0
    for window in sorted( finished, key=lambda w: w[ "index" ] )[ :max( 0, excess ) ]:
        tmux( "kill-window", "-t", window[ "pane" ], check=False )
        closed += 1
    return closed


def job_state( job: str ) -> dict:
    window = find_job( job )
    status = jobs().exit_status( job )
    if window is not None:
        state = "exited" if window[ "dead" ] else "running"
        if window[ "dead" ] and status is None and window[ "code" ].isdecimal():
            status = int( window[ "code" ] )
    else:
        state = "exited" if status is not None else "stopped"
    return { "state": state, "exit_status": status, "window_open": window is not None }


def job_report( job: str, with_output: bool, stream: str = "stdout", page: int = 1,
                size: int = DEFAULT_PAGE_LINES ) -> dict:
    if not jobs().exists( job ) and find_job( job ) is None:
        raise Refused( f"terminal job {job} does not exist" )
    meta = jobs().meta( job )
    result = { "job": job, "command": meta.get( "command", "" ), "cwd": meta.get( "cwd", "" ), **job_state( job ),
               "session_cwd": str( session_cwd() ) }
    if with_output:
        other = "stderr" if stream == "stdout" else "stdout"
        chosen = jobs().page( job, stream, page, size )
        rest = jobs().page( job, other, 1, 50 if other == "stderr" else size )
        for item in ( chosen, rest ):
            result[ item.stream ] = item.text
            result[ f"{item.stream}_page" ] = item.model_dump( exclude={ "text" } )
        out = result[ "stdout_page" ]
        result[ "output" ] = result[ "stdout" ]
        result[ "complete" ] = not ( out[ "has_more" ] or out[ "page_cut" ] or out[ "output_limit_reached" ] ) \
            and out[ "page" ] == 1
        if not result[ "complete" ]:
            result[ "more" ] = ( f"stdout has {out[ 'total_lines' ]} lines in {out[ 'pages' ]} pages; "
                                 "read this job with page N (page_size up to 2000) for the rest" )
    return result


def send( job: str, command: str ) -> dict:
    if find_job( job ) is not None or jobs().exists( job ):
        return job_report( job, True )
    cwd = session_cwd()
    plan = command_plan( command, cwd )
    archived = archive_old_windows()
    jobdir = jobs().directory( job )
    jobdir.mkdir( mode=0o700, parents=True, exist_ok=True )
    ( jobdir / "meta.json" ).write_text( json.dumps( { "command": command, "cwd": str( cwd ), "argv": plan.argv,
                                                       "started": time.time() } ) )
    tmux( "new-window", "-t", SESSION + ":", "-n", job, "-c", str( cwd ), "/bin/sh", "-c", WRAPPER, "sh",
          plan.display, str( jobdir ), str( cwd ), *plan.argv )
    if plan.new_cwd:
        ( state_root() / "cwd" ).write_text( plan.new_cwd )
    deadline = time.monotonic() + SEND_WAIT
    while time.monotonic() < deadline:
        window = find_job( job )
        if window is None or window[ "dead" ]:
            break
        time.sleep( 0.1 )
    report = job_report( job, True )
    if archived:
        report[ "archived_windows" ] = archived
    return report


def current_pane( job: str ) -> str:
    if job:
        window = find_job( job )
        if window is None:
            raise Refused( f"job {job} has no window any more; read it instead" )
        tmux( "select-window", "-t", window[ "pane" ] )
        return window[ "pane" ]
    return tmux_out( "display-message", "-p", "-t", SESSION, "#{pane_id}" ).strip()


def view( job: str, request: dict ) -> dict:
    control = str( request.get( "view", "" ) )
    if control == "clear":
        tmux( "select-window", "-t", SESSION + ":ready" )
        pane = tmux_out( "display-message", "-p", "-t", SESSION + ":ready", "#{pane_id}" ).strip()
        tmux( "send-keys", "-t", pane, "-X", "cancel", check=False )
        tmux( "clear-history", "-t", pane )
        return { "view": control, **read_state( tmux_out, pane ).model_dump(),
                 "note": "the terminal shows a blank window; every job's output is still readable" }
    if control == "show" and not job:
        raise Refused( "show needs the job to put on screen" )
    pane = current_pane( job )
    if control == "show":
        return { "view": control, **read_state( tmux_out, pane ).model_dump() }
    vr = ViewRequest( control=control, count=int( request.get( "count", 1 ) ), text=str( request.get( "text", "" ) ) )
    default_controls().get( control ).apply( tmux_out, pane, vr )
    result = { "view": control, **read_state( tmux_out, pane ).model_dump() }
    if control == "search":
        result[ "matches" ] = search_hits( tmux_out, pane, vr.text )
    return result


def powershell( source: str ) -> subprocess.CompletedProcess[ str ]:
    from browser_control.link import WslInteropLink
    from browser_control.windows_exec import windows_argv

    ok, why = WslInteropLink().ensure()
    if not ok:
        raise RuntimeError( why )
    encoded = base64.b64encode( source.encode( "utf-16le" ) ).decode( "ascii" )
    return subprocess.run( windows_argv( POWERSHELL, "-NoProfile", "-NonInteractive", "-STA", "-EncodedCommand", encoded ),
                           cwd="/mnt/c", text=True, capture_output=True, timeout=40 )


def foreground() -> dict:
    process = powershell( Path( __file__ ).with_name( "r46_terminal_foreground.ps1" ).read_text() )
    if process.returncode:
        error = next( ( line.removeprefix( "R46_TERMINAL_ERROR: " ) for line in process.stdout.splitlines()
                        if line.startswith( "R46_TERMINAL_ERROR: " ) ), "" )
        raise RuntimeError( error[ :400 ] or "Windows foreground verification failed" )
    return { "foreground_verified": True, "windows_evidence": process.stdout.strip() }


def desktop( request: dict, adw_id: str ) -> dict:
    fields = { key: request[ key ] for key in ( "target", "path", "url", "app", "count" ) if key in request }
    spec = DesktopPlanner( RootedPaths( ROOTS ), WslPaths(), session_cwd() ).plan(
        DesktopRequest( op=str( request.get( "desktop", "" ) ), **fields ), f"screen-{adw_id}" )
    literal = json.dumps( spec ).replace( "'", "''" )
    script = f"$Spec = '{literal}'\n" + Path( __file__ ).with_name( "r46_desktop.ps1" ).read_text()
    process = powershell( script )
    lines = process.stdout.splitlines()
    error = next( ( l.removeprefix( "R46_DESKTOP_ERROR: " ) for l in lines if l.startswith( "R46_DESKTOP_ERROR: " ) ), None )
    answer = next( ( l.removeprefix( "R46_DESKTOP: " ) for l in lines if l.startswith( "R46_DESKTOP: " ) ), None )
    if error is not None or answer is None or process.returncode:
        raise RuntimeError( ( error or process.stderr.strip() or "the desktop operation gave no answer" )[ :400 ] )
    result = { "desktop": request.get( "desktop" ), **{ k: v for k, v in spec.items() if k not in ( "op", "name" ) },
               **json.loads( answer ) }
    if spec[ "op" ] == "screenshot":
        result[ "files" ] = [ screenshot_file( result, adw_id ) ]
    return result


def screenshot_file( result: dict, adw_id: str ) -> dict:
    source = Path( subprocess.run( [ "/usr/bin/wslpath", "-u", result.pop( "path" ) ], text=True, capture_output=True,
                                   check=True, timeout=10 ).stdout.strip() )
    folder = state_root() / "screens"
    folder.mkdir( mode=0o700, parents=True, exist_ok=True )
    saved = folder / f"r46-screen-{adw_id}.jpg"
    shutil.move( str( source ), saved )
    saved.chmod( 0o600 )
    data = saved.read_bytes()
    digest = hashlib.sha256( data ).hexdigest()
    page = { "page": 1, "rendition": "full", "path": str( saved ), "mime": "image/jpeg", "width": result[ "width" ],
             "height": result[ "height" ], "bytes": len( data ), "sha256": digest }
    return { "name": saved.name, "original_name": saved.name, "path": str( saved ), "mime": "image/jpeg",
             "bytes": len( data ), "sha256": digest,
             "inspection": { "kind": "image", "page_count": 1, "text": "", "pages": [ page ],
                             "note": "R46 desktop screenshot" } }


def execute( operation: str, job: str, command: str, request: dict, adw_id: str ) -> dict:
    if os.geteuid() == 0 or HOME != Path( "/home/adamsl" ) or socket.gethostname().lower() != "rosemary46":
        raise PermissionError( "R46 Terminal requires the ordinary adamsl account on Rosemary46" )
    root = state_root()
    root.mkdir( mode=0o700, parents=True, exist_ok=True )
    if operation == "desktop":
        return desktop( request, adw_id )                  # the Windows desktop, not the tmux session: no lock needed
    with ( root / "actions.lock" ).open( "a" ) as lock:
        fcntl.flock( lock, fcntl.LOCK_EX )
        session = reconnect()
        if operation == "reconnect":
            return session
        if operation == "foreground":
            evidence = foreground()
            attached = reconnect()[ "attached_clients" ]
            if not attached:
                raise RuntimeError( "Windows Terminal is foreground but no client is attached to chatgpt-r46" )
            return { **session, **evidence, "attached_clients": attached }
        if operation == "view":
            return { "session": SESSION, **view( job, request ) }
        if job and not TASK_ID.fullmatch( job ):
            raise Refused( "expected an R46 terminal job ID (t_ and 24 hex digits)" )
        if operation == "send":
            return { "session": SESSION, **send( job, command ) }
        if operation == "interrupt":
            if not job:
                active = next( ( w for w in windows() if w[ "active" ] ), None )
                if active is None or not TASK_ID.fullmatch( active[ "name" ] ):
                    raise Refused( "no job is on screen; name the job to interrupt" )
                job = active[ "name" ]
            window = find_job( job )
            if window is not None and not window[ "dead" ]:
                tmux( "send-keys", "-t", window[ "pane" ], "C-c" )
                deadline = time.monotonic() + 3
                while time.monotonic() < deadline and not ( find_job( job ) or { "dead": True } )[ "dead" ]:
                    time.sleep( 0.05 )
            return { "session": SESSION, **job_report( job, True ) }
        if not job:
            raise Refused( f"{operation} needs a job" )
        stream = str( request.get( "stream", "stdout" ) )
        page, size = int( request.get( "page", 1 ) ), int( request.get( "page_size", DEFAULT_PAGE_LINES ) )
        return { "session": SESSION, **job_report( job, operation == "read", stream, page, size ) }


def main() -> None:
    parser = argparse.ArgumentParser( description=__doc__ )
    parser.add_argument( "--action", required=True,
                         choices=( "send", "read", "status", "interrupt", "reconnect", "foreground", "view", "desktop" ) )
    parser.add_argument( "--job", default="" )
    parser.add_argument( "--command", default="" )
    parser.add_argument( "--request", default="{}", help="JSON of the action's other fields" )
    parser.add_argument( "--task-id", required=True )
    parser.add_argument( "--json-out", type=Path, required=True )
    args = parser.parse_args()
    reply = { "adw_id": uuid.uuid4().hex[ :8 ], "action": args.action }
    sys.path.insert( 0, str( Path( __file__ ).resolve().parents[ 1 ] / "lancedb_memory" ) )
    from machine_supervisor.adapters.live import PostOfficeSteps

    event_root = Path( os.environ.get( "AGENT_POST_OFFICE_ROOT" ) or Path( __file__ ).resolve().parent / "adw_data/post_office" )
    steps = PostOfficeSteps( event_root / "events.jsonl", "r46-terminal" )
    steps.adw_id = reply[ "adw_id" ]
    try:
        request = json.loads( args.request )
        if not isinstance( request, dict ):
            raise ValueError
    except ValueError:
        request = {}
    label = args.action
    detail = args.command or request.get( "view" ) or request.get( "desktop" ) or args.job
    if detail:
        label += f" {str( detail )[ :80 ]}"
    steps.step( args.task_id, "command", f"R46 terminal {label}" )
    from object_trace.adw_hooks import AdwRunTrace
    from object_trace.factory import default_tracer
    from object_trace.tracer import trace_scope

    tracer = default_tracer()
    inputs = { "action": args.action, "job": args.job, "command": args.command, "request": request }
    with trace_scope( task_id=args.task_id ), AdwRunTrace( tracer, "adw_r46_terminal", reply[ "adw_id" ], inputs=inputs,
                                                            task_id_of=lambda: args.task_id ) as hooks:
        action = tracer.begin( "r46.terminal_action", f"r46.terminal_action:{reply[ 'adw_id' ]}", interface="ITerminalAdw",
                               implementation="adw_r46_terminal", module="adw_r46_terminal", label=f"R46 terminal {label}",
                               inputs=inputs, adw_id=reply[ "adw_id" ], deps=[ f"adw.run:{reply[ 'adw_id' ]}" ] )
        hooks.closing( lambda reason: action.done or action.fail( f"the run ended first: {reason}" ) )

        def run_action() -> None:
            try:
                reply.update( execute( args.action, args.job, args.command, request, reply[ "adw_id" ] ), ok=True )
            except subprocess.CalledProcessError as exc:
                reply.update( ok=False, error=( exc.stderr or "" ).strip()[ :400 ] or str( exc ) )
            except ( OSError, ValueError, Refused, RuntimeError, subprocess.TimeoutExpired ) as exc:
                reply.update( ok=False, error=str( exc ) )
            summary = { k: reply[ k ] for k in ( "state", "exit_status", "session_cwd", "view", "desktop", "scroll_position",
                                                  "in_scrollback", "complete" ) if k in reply }
            if reply[ "ok" ]:
                action.succeed( summary, f"{label}: {summary.get( 'state' ) or 'done'}" )
            else:
                action.fail( reply[ "error" ], outputs=summary )

        hooks.phase( args.action, run_action, f"R46 terminal {label}" )()
    if reply[ "ok" ]:
        output = reply.get( "output" ) or reply.get( "visible" ) or reply.get( "windows_evidence" )
        if output:
            steps.step( args.task_id, "result", str( output )[ :500 ] )
        state = reply.get( "state" ) or reply.get( "view" ) or reply.get( "desktop" ) or "verified"
        steps.step( args.task_id, "finished", f"R46 terminal {label}: {state}" )
    else:
        steps.step( args.task_id, "error", f"R46 terminal {label}: {reply[ 'error' ]}" )
    args.json_out.write_text( json.dumps( reply ), encoding="utf-8" )


if __name__ == "__main__":
    main()
