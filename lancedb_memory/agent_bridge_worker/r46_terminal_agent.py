"""Bridge policy and command interface for the machine-pinned R46 terminal ADW (`adws/adw_r46_terminal.py`).

Who may ask is fixed here (the authenticated ChatGPT sender, the dedicated workspace, a request naming R46);
what may run is decided by the ADW's capability grammar, not by a list of approved command lines.
Read-only actions are accepted under either Bridge operation; anything that changes the screen, the
desktop or the files needs `implement`. A screenshot is published to the gateway's file store so ChatGPT
can look at it with browser_view_file.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Protocol

from .models import AgentOutcome, OutcomeKind

NAME = "r46-terminal"
SENDER = "chatgpt-bridge"
DESCRIPTION = (
    "R46 Terminal: hands-free control of Rosemary46 (Mom's PC). A persistent tmux session (chatgpt-r46) shown in a "
    "visible Windows Terminal, plus Windows desktop operations. workspace r46-terminal; prompt is JSON with "
    "\"machine\":\"R46\" and \"terminal\":ACTION. Read-only actions work with operation inspect or implement; the "
    "others need implement. "
    "RUN: implement {\"machine\":\"R46\",\"terminal\":\"send\",\"command\":\"tree -L 2 -d\"} -> stdout, stderr, "
    "exit_status, cwd, session_cwd, adw_id, stdout_page {pages,total_lines,has_more}; waits up to 8s, else state "
    "running (then read it). The send task id is the job id. "
    "PAGES: inspect {\"machine\":\"R46\",\"terminal\":\"read\",\"job\":\"t_...\",\"page\":2,\"page_size\":500,"
    "\"stream\":\"stdout|stderr\"} (page_size up to 2000; nothing is cut silently: complete=false and more say so). "
    "status {job}. interrupt {job optional: default the job on screen}. reconnect. foreground (brings the terminal "
    "window to the front). "
    "SCREEN: implement {\"machine\":\"R46\",\"terminal\":\"view\",\"view\":V} with V = scroll_up|scroll_down (count "
    "lines) | page_up|page_down (count pages) | top | bottom | enter_scrollback | exit_scrollback | search (text) | "
    "clear | show (job: put that job on screen) | capture (inspect ok); optional job, count, text. Moves what the "
    "Windows Terminal shows and returns visible text, scroll_position, history_lines, in_scrollback. "
    "DESKTOP: {\"machine\":\"R46\",\"terminal\":\"desktop\",\"desktop\":D} with D = windows | screenshot (inspect ok; "
    "screenshot returns files[0].file_id for browser_view_file) | focus|maximize|minimize|restore|close (target: "
    "title text, process name or handle) | explorer (path) | open (path of a document or image) | open_url (url) | "
    "launch (app: notepad, calculator, paint, file explorer, chrome, edge, word, excel, terminal, settings, photos) | "
    "scroll_up|scroll_down|page_up|page_down|top|bottom (target, count). "
    "COMMANDS (no shell: one command, no pipes, redirects or globs; quote with \"\" or ''): pwd | cd [PATH] | "
    "ls [-lahdtSrAF1] | tree [-L 1-8] [-d -a -h -F --dirsfirst] [-I NAME] | find [PATH] [-name|-iname|-path|-ipath P] "
    "[-type f|d|l] [-maxdepth N] [-mindepth N] | grep [-inclLwxvrEFHhos] [-m N] [-A|-B|-C N] [--include G] "
    "[--exclude G] PATTERN [PATH] | rg [-inclwxvFS] [-g GLOB] [-t TYPE] [-m N] [--files] PATTERN [PATH] | "
    "cat|less [-n] FILE | head|tail [-n N] [-c N] FILE | stat | file | wc [-lwcmL] | sha256sum | du [-h -s -c -d N] | "
    "df [-h -T -i] | mkdir [-p] DIR | cp [-r -p -v] SRC... DEST | mv [-v] SRC... DEST | unzip -l ZIP | zipinfo ZIP | "
    "unzip ZIP [-d DIR] | hostname | whoami | date | tmux list-sessions | sleep 30 | sleep 120 | scala cabinet | "
    "scala solicitation. "
    "PERMISSIONS: paths resolve (symlinks followed) inside /home/adamsl or /mnt/c/Users/rbarn. Names may be listed "
    "anywhere there; contents are never read, copied or written in hidden entries, AppData or credential-looking "
    "files (token, secret, password, key, .pem, .env...), and recursive grep/rg skip them. cp, mv and unzip never "
    "overwrite or delete; there is no rm. Relative paths use the session directory, which cd changes and which "
    "persists across requests and worker restarts.")
#: Actions that change nothing; accepted under inspect or implement.
READ_ONLY = { "read", "status" }
VIEW_READ_ONLY = { "capture" }
DESKTOP_READ_ONLY = { "windows", "screenshot" }
ACTIONS = { "send", "read", "status", "interrupt", "reconnect", "foreground", "view", "desktop" }
#: The fields each action may carry besides machine and terminal. The ADW validates their values.
FIELDS = {
    "send": { "command" }, "read": { "job", "page", "page_size", "stream" }, "status": { "job" },
    "interrupt": { "job" }, "reconnect": set(), "foreground": set(),
    "view": { "view", "job", "count", "text" },
    "desktop": { "desktop", "target", "path", "url", "app", "count" },
}
REQUIRED = { "send": { "command" }, "read": { "job" }, "status": { "job" }, "view": { "view" }, "desktop": { "desktop" } }
JOB = re.compile( r"t_[0-9a-f]{24}" )


class ITerminalAdw( Protocol ):
    def run( self, action: str, job: str, command: str, task_id: str, request: dict ) -> dict: ...


class IDownloadPublisher( Protocol ):
    def publish( self, task, details: dict ) -> dict: ...


class LocalTerminalAdw:
    def __init__( self, script: Path ) -> None:
        self._script = script

    def run( self, action: str, job: str, command: str, task_id: str, request: dict ) -> dict:
        with tempfile.TemporaryDirectory( prefix="r46_terminal_" ) as directory:
            output = Path( directory ) / "result.json"
            subprocess.run( [ sys.executable, str( self._script ), f"--action={action}", f"--job={job}",
                              f"--command={command}", f"--request={json.dumps( request )}", f"--task-id={task_id}",
                              f"--json-out={output}" ], check=True, timeout=55, stdin=subprocess.DEVNULL )
            return json.loads( output.read_text( encoding="utf-8" ) )


def is_read_only( action: str, request: dict ) -> bool:
    return ( action in READ_ONLY or ( action == "view" and request.get( "view" ) in VIEW_READ_ONLY )
             or ( action == "desktop" and request.get( "desktop" ) in DESKTOP_READ_ONLY ) )


class R46TerminalAgent:
    def __init__( self, adw: ITerminalAdw, publisher: IDownloadPublisher | None = None ) -> None:
        self._adw, self._publisher = adw, publisher

    def run( self, task, workdir, keep_alive ) -> AgentOutcome:
        def outcome( kind: OutcomeKind, summary: str, details: dict | None = None ) -> AgentOutcome:
            return AgentOutcome( kind=kind, performer=NAME, summary=summary, details=details or {} )

        if ( task.agent, task.workspace, task.sender ) != ( NAME, NAME, SENDER ):
            return outcome( OutcomeKind.REFUSED, "R46 terminal requires the dedicated workspace and authenticated ChatGPT sender" )
        try:
            request = json.loads( task.prompt )
        except ValueError:
            request = None
        if not isinstance( request, dict ) or request.get( "machine" ) != "R46":
            return outcome( OutcomeKind.REFUSED, "R46 terminal requests must be JSON and name \"machine\": \"R46\"" )
        action = request.get( "terminal" )
        if action not in ACTIONS:
            return outcome( OutcomeKind.REFUSED, f"terminal must be one of: {', '.join( sorted( ACTIONS ) )}" )
        if task.operation not in ( "inspect", "implement" ) or ( task.operation == "inspect"
                                                               and not is_read_only( action, request ) ):
            return outcome( OutcomeKind.REFUSED, f"terminal {action} changes the screen, desktop or files: submit it "
                                                 "with operation implement" )
        extra = set( request ) - FIELDS[ action ] - { "machine", "terminal" }
        missing = REQUIRED.get( action, set() ) - set( request )
        if extra or missing:
            return outcome( OutcomeKind.REFUSED, f"terminal {action} takes {sorted( FIELDS[ action ] ) or 'no fields'}"
                                                 + ( f"; unexpected {sorted( extra )}" if extra else "" )
                                                 + ( f"; missing {sorted( missing )}" if missing else "" ) )
        job = task.task_id if action == "send" else request.get( "job", "" )
        command = request.get( "command", "" )
        if not isinstance( job, str ) or ( job and not JOB.fullmatch( job ) ):
            return outcome( OutcomeKind.REFUSED, "job must be a terminal job id (the send task's id, t_ and 24 hex digits)" )
        if not isinstance( command, str ) or len( command ) > 512 or "\x00" in command:
            return outcome( OutcomeKind.REFUSED, "command must be text of at most 512 characters" )
        options = { key: value for key, value in request.items() if key not in ( "machine", "terminal", "job", "command" ) }
        for key, value in options.items():
            if not isinstance( value, ( str, int ) ) or isinstance( value, bool ) or len( str( value ) ) > 2048:
                return outcome( OutcomeKind.REFUSED, f"{key} must be a short string or number" )
        if keep_alive() != "continue":
            return outcome( OutcomeKind.CANCELLED, "Terminal call cancelled before dispatch" )
        try:
            answer = self._adw.run( action, job, command, task.task_id, options )
        except ( OSError, ValueError, subprocess.SubprocessError ) as exc:
            return outcome( OutcomeKind.FAILED, f"R46 terminal ADW failed: {exc}" )
        if answer.get( "ok" ) and answer.get( "files" ):
            answer = self._published( task, answer )
        what = request.get( "view" ) or request.get( "desktop" ) or ""
        label = f"{action} {what}".strip()
        summary = f"R46 terminal {label}: {answer.get( 'error' ) or answer.get( 'state' ) or 'done'}"
        return outcome( OutcomeKind.SUCCEEDED if answer.get( "ok" ) else OutcomeKind.FAILED, summary, answer )

    def _published( self, task, answer: dict ) -> dict:
        if self._publisher is None:
            return { **answer, "inspectable": False, "inspect_problem": "this worker has no gateway publisher wired" }
        published = self._publisher.publish( task, { "files": answer[ "files" ] } )
        return { **answer, **published }
