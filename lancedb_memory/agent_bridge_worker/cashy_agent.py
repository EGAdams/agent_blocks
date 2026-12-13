"""CashyMachineAgent: the IAgentAdapter that lets ChatGPT and Toyota drive Cashy on one named machine (R46 first).
No model in the path.

The prompt is JSON written by code (ChatGPT's `submit_agent_task` to agent `cashy-r46`, workspace `cashy-r46`):

    {"cashy": "status",       "machine": "R46", "session": "r46-bridge"}
    {"cashy": "open_bank",    "machine": "R46", "session": "r46-bridge", "bank": "fifth_third"}
    {"cashy": "logged_in",    "machine": "R46", "session": "r46-bridge"}      # only after EG says he is signed in
    {"cashy": "list_options", "machine": "R46", "session": "r46-bridge"}
    {"cashy": "allow_chrome", "machine": "R46", "session": "r46-bridge", "said": "yes, allow it"}   # the person's words

    {"cashy": "list_accounts",       "machine": "R46", "session": "r46-bridge"}
    {"cashy": "recent_transactions", "machine": "R46", "session": "r46-bridge", "account": "Essential Checking 5938", "count": 10}

    inspect    read_only        status | list_options | read_page | list_accounts | recent_transactions
    implement  workspace_write  open_bank | logged_in | pause | resume | stop | foreground | click_login | select_account
                                | allow_chrome

Two steps exist for people who can't use a mouse or keyboard (EG, 2026-12-05), on a machine with `desktop` set:
`allow_chrome` presses Chrome's Allow box once, only with the words the person just said (`said`); and when
`open_bank` or `click_login` leaves a filled form unsubmitted, Log In is pressed with the real mouse, at most twice.

`machine` and `session` are required, every time: a task that names another machine is refused here with both
names, and never runs on this one. (The gateway already offers a `cashy-r46` task only to R46's own worker --
`worker_pins` -- so this check is the second of two.) The session is Cashy's own, saved sanitised in SQLite on this
machine, so separate tasks continue the same tab.

Each task is one run of `adws/adw_cashy_<op>.py` (through `ICashyCommands`) with `--actor` set to the Bridge sender
(`chatgpt-bridge`, `toyota-bridge`, `sydney-bridge`), never `user`: Cashy lets only the user approve a consequential step, so a
Bridge caller can open and read a bank page but can never approve a transfer or a payment. Nothing here types,
reads or asks for a password or code; the person signs in by hand in the visible Chrome.
"""
from __future__ import annotations

import json
import re
from collections.abc import Callable
from pathlib import Path
from typing import Protocol

from pydantic import BaseModel, ConfigDict

from .models import AgentOutcome, ClaimedTask, OutcomeKind
from .ports import IClock, Signal

PERFORMER = "cashy"
READS     = frozenset({ "status", "list_options", "read_page", "list_accounts", "recent_transactions" })
WRITES    = frozenset({ "open_bank", "logged_in", "pause", "resume", "stop", "foreground", "click_login", "select_account", "allow_chrome" })
#: the ADW each operation runs (read_page and list_options are the same step)
ADWS      = { "status": "status", "list_options": "read_page", "read_page": "read_page", "open_bank": "open_bank",
              "logged_in": "logged_in", "pause": "pause", "resume": "resume", "stop": "stop",
              "foreground": "foreground", "click_login": "click_login", "list_accounts": "list_accounts",
              "select_account": "select_account", "recent_transactions": "recent_transactions" }
SESSION   = re.compile( r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}" )
BANK      = re.compile( r"[A-Za-z][A-Za-z0-9_ -]{0,40}" )
FIELDS    = frozenset({ "cashy", "machine", "session", "bank", "account", "count", "page", "said" })
ACCOUNT   = re.compile( r"[A-Za-z0-9][A-Za-z0-9 ™®.&/'#•x*-]{0,59}" )
#: which operations take which of the optional fields
TAKES     = { "account": frozenset({ "select_account", "recent_transactions" }),
              "count": frozenset({ "recent_transactions" }), "page": frozenset({ "recent_transactions" }),
              "said": frozenset({ "allow_chrome" }) }
MAX_COUNT, MAX_PAGE = 25, 8
MAX_SAID, REAL_CLICKS = 200, 2


class CashyCommandFailed( Exception ):
    """The Cashy ADW gave no outcome (it crashed, timed out, or wrote nothing)."""


class Machine( BaseModel ):
    """This machine, as the Bridge names it: the hostname and the short alias (`R46`) a request may use."""
    model_config = ConfigDict( frozen=True )

    hostname: str
    alias:    str
    agent:    str
    #: post-office agents this machine's lane also serves (Sheila on BATI); each one's Bridge workspace has its name
    post_office_agents: tuple[ str, ... ] = ()
    #: the read-only notes agent this machine's lane also serves (`dad-notes` on Dad's computer); "" for none
    notes_agent: str = ""
    #: a second, Cashy-named agent this machine's lane also serves alongside its primary `agent` (`cashy-bati`
    #: alongside `bati-desktop`); "" for none. Its name must start with `cashy-` so `machine_agent()` builds it
    #: the same way as a machine whose only agent is Cashy.
    cashy_agent: str = ""
    #: the loopback DevTools port Cashy drives: 9222 is her own debug Chrome, 9223 the everyday-Chrome relay (R46)
    chrome_port: int = 9222
    #: start the debug Chrome when nothing answers; off where the port is the relay, so she never falls back to
    #: the profile the bank doesn't trust
    launch_chrome: bool = True

    def named( self, value: str ) -> bool:
        return value.strip().lower() in { self.hostname.lower(), self.alias.lower() }

    @classmethod
    def load( cls, path: Path, hostname: str ) -> "Machine | None":
        """The `machines.json` entry for this host, or None when this host runs no machine-pinned agent."""
        table = json.loads( path.read_text( encoding="utf-8" ))
        entry = table.get( hostname.lower())
        return cls( hostname=hostname.lower(), **entry ) if isinstance( entry, dict ) else None

    @staticmethod
    def lane_agents( path: Path ) -> frozenset[ str ]:
        """Every agent some machine lane serves. The general and express lanes never build these: a pinned
        workspace is offered only to its machine's worker, and this keeps the other workers from holding one too."""
        table = json.loads( path.read_text( encoding="utf-8" ))
        names: set[ str ] = set()
        for entry in table.values():
            if isinstance( entry, dict ):
                names.add( str( entry.get( "agent", "" )))
                names.update( str( n ) for n in entry.get( "post_office_agents", []))
                if entry.get( "notes_agent" ):
                    names.add( str( entry[ "notes_agent" ]))
                if entry.get( "cashy_agent" ):
                    names.add( str( entry[ "cashy_agent" ]))
        return frozenset( names - { "" })


class IRunningCashyCommand( Protocol ):
    def poll( self ) -> dict | None: ...        # None while running; the ADW's outcome once done
    def stop( self ) -> None: ...


class ICashyCommands( Protocol ):
    def start( self, adw: str, flags: dict[ str, str ]) -> IRunningCashyCommand: ...


class ITabTitles( Protocol ):
    def title( self, target_id: str ) -> str: ...


class IBankDesktop( Protocol ):
    def show( self, bank: str, task_id: str ) -> str: ...       # one line saying what is on screen; raises CashyCommandFailed


class IHandsFree( Protocol ):
    """The two real presses a person asks for instead of making. Both raise CashyCommandFailed."""

    def allow_chrome( self, approved_by: str, words: str, task_id: str ) -> str: ...      # one line saying what happened

    def press_login( self, bank: str, task_id: str ) -> str: ...                            # the window's title afterwards


class CashyMachineAgent:
    def __init__( self, commands: ICashyCommands, clock: IClock, machine: Machine, titles: ITabTitles | None = None,
                  poll_seconds: float = 1.0, deadline_seconds: float = 180.0,
                  desktop: IBankDesktop | None = None, hands: IHandsFree | None = None ) -> None:
        self._desktop, self._hands = desktop, hands
        self._commands, self._clock, self._machine, self._titles = commands, clock, machine, titles
        self._poll, self._deadline = poll_seconds, deadline_seconds

    def run( self, task: ClaimedTask, workdir: Path, keep_alive: Callable[[], Signal ]) -> AgentOutcome:
        try:
            request = json.loads( task.prompt )
        except ValueError:
            request = None
        if not isinstance( request, dict ) or not isinstance( request.get( "cashy" ), str ):
            return self._refused( 'a Cashy task is JSON, e.g. {"cashy": "status", "machine": "'
                                  + self._machine.alias + '", "session": "r46-bridge"}; operations: '
                                  + ", ".join( sorted( READS ) + sorted( WRITES )))
        what     = request[ "cashy" ].removeprefix( "cashy." )
        expected = "inspect" if what in READS else "implement" if what in WRITES else None
        if expected is None:
            return self._refused( f"Cashy does not offer { what!r} over the Bridge" )
        if expected != task.operation:
            return self._refused( f"{ what } runs as { expected }, not { task.operation }" )
        unknown = set( request ) - FIELDS
        if unknown:
            return self._refused( "unknown field(s): " + ", ".join( sorted( str( k )[ :20 ] for k in unknown )))
        machine = request.get( "machine" )
        if not isinstance( machine, str ) or not machine.strip():
            return self._refused( f'name the machine every time: "machine": "{ self._machine.alias }"' )
        if not self._machine.named( machine ):
            return self._refused( f"this task names machine { machine[ :40 ]!r}, but this worker is "
                                  f"{ self._machine.alias } ({ self._machine.hostname }); nothing was opened here" )
        if task.agent != self._machine.agent:
            return self._refused( f"agent { task.agent } is not this machine's Cashy ({ self._machine.agent })" )
        session = request.get( "session" )
        if not isinstance( session, str ) or not SESSION.fullmatch( session ):
            return self._refused( 'name the Cashy session every time, e.g. "session": "r46-bridge" '
                                  "(letters, digits, . _ -, at most 64)" )
        flags = { "session": session, "actor": task.sender }
        if what == "open_bank":
            bank = request.get( "bank" )
            if not isinstance( bank, str ) or not BANK.fullmatch( bank ):
                return self._refused( 'open_bank needs a bank, e.g. "bank": "fifth_third"' )
            flags[ "bank" ] = bank
            if self._machine.launch_chrome:
                flags[ "launch_chrome" ] = "true"
        elif "bank" in request:
            return self._refused( f"{ what } takes no bank; the session already knows it" )
        for field, ops in TAKES.items():
            if field in request and what not in ops:
                return self._refused( f"{ what } takes no { field }" )
        if what == "select_account" and "account" not in request:
            return self._refused( 'select_account needs an account, e.g. "account": "Essential Checking 5938"' )
        if "account" in request:
            account = request[ "account" ]
            if not isinstance( account, str ) or not ACCOUNT.fullmatch( account.strip()):
                return self._refused( 'account is a name and/or the last four digits, e.g. "Essential Checking 5938" (at most 60 characters)' )
            flags[ "account" ] = account.strip()
        for field, top in ( "count", MAX_COUNT ), ( "page", MAX_PAGE ):
            if field in request:
                value = request[ field ]
                if isinstance( value, bool ) or not isinstance( value, int ) or not 1 <= value <= top:
                    return self._refused( f"{ field } is a whole number from 1 to { top }" )
                flags[ field ] = str( value )
        if what == "allow_chrome":
            said = request.get( "said" )
            if not isinstance( said, str ) or not 0 < len( said.strip()) <= MAX_SAID:
                return self._refused( 'allow_chrome needs the words the person just said, e.g. "said": "yes, allow it"' )
            if self._hands is None:
                return self._refused( "this machine has no Chrome Allow box for Cashy" )
        if keep_alive() != "continue":
            return AgentOutcome( kind=OutcomeKind.CANCELLED, performer=PERFORMER, summary="cancelled before it started" )
        if what == "allow_chrome":
            return self._allow( request[ "said" ].strip(), task, session )
        try:
            answer, signal = self._wait( self._commands.start( ADWS[ what ], flags ), what, keep_alive )
        except CashyCommandFailed as exc:
            return self._failed( f"Cashy on { self._machine.alias } gave no outcome ({ exc })", what, session )
        if signal == "lost" and what in READS:
            return AgentOutcome( kind=OutcomeKind.LEASE_LOST, performer=PERFORMER, summary="the gateway took the lease back" )
        if signal == "cancel" and what in READS:
            return AgentOutcome( kind=OutcomeKind.CANCELLED, performer=PERFORMER, summary="cancelled before it finished" )
        if what == "open_bank" and signal == "continue":
            answer = self._on_screen_anyway( answer, flags[ "bank" ], task.task_id )
        if what in ( "open_bank", "click_login" ) and signal == "continue":
            answer = self._press_for_real( answer, flags, task.task_id, keep_alive )
        return self._outcome( answer, what, session, task.sender )

    def _on_screen_anyway( self, answer: dict, bank: str, task_id: str ) -> dict:
        """Cashy could not reach Chrome (an Allow box, or Chrome closed): the person can still be given the bank's
        login page, desktop only. The task stays failed, since Cashy cannot read that page yet."""
        line = str( answer.get( "message" ) or answer.get( "line" ) or "" )
        if self._desktop is None or answer.get( "ok" ) or f"127.0.0.1:{ self._machine.chrome_port }" not in line:
            return answer
        try:
            shown = self._desktop.show( bank, task_id )
        except CashyCommandFailed as exc:
            shown = f"Opening the login page without DevTools also failed: { exc }"
        return { **answer, "message": f"{ shown } Cashy herself is not connected: { line }" }

    def _allow( self, said: str, task: ClaimedTask, session: str ) -> AgentOutcome:
        try:
            line = self._hands.allow_chrome( f"the person, relayed by { task.sender }", said, task.task_id )
        except CashyCommandFailed as exc:
            return self._failed( f"Chrome was not allowed on { self._machine.alias }: { exc }", "allow_chrome", session )
        return self._outcome({ "ok": True, "message": line, "data": {}}, "allow_chrome", session, task.sender )

    def _press_for_real( self, answer: dict, flags: dict[ str, str ], task_id: str,
                         keep_alive: Callable[[], Signal ]) -> dict:
        """Chrome can hold a filled sign-in back until a real mouse press. Only when Cashy herself pressed a filled
        form and it stayed showing; the desktop step refuses any page but the bank's login page."""
        data  = answer.get( "data" ) if isinstance( answer.get( "data" ), dict ) else {}
        mine  = data.get( "private" ) if isinstance( data.get( "private" ), dict ) else {}
        saved = data.get( "session" ) if isinstance( data.get( "session" ), dict ) else {}
        if self._hands is None or mine.get( "sign_in" ) != "form_still_showing":
            return answer
        title, clicks = "", 0
        try:
            while clicks < REAL_CLICKS and keep_alive() == "continue":
                title, clicks = self._hands.press_login( str( saved.get( "bank" ) or "" ), task_id ), clicks + 1
                if not title.lower().startswith( "login" ):
                    break
            if not clicks:
                return answer
            if title.lower().startswith( "login" ):
                return { **answer, "message": f"I pressed Log In with the mouse { clicks } times, but the login page "
                                              "is still showing. Please finish signing in yourself." }
            own        = { name: flags[ name ] for name in ( "session", "actor" )}     # logged_in takes no bank
            checked, _ = self._wait( self._commands.start( ADWS[ "logged_in" ], own ), "logged_in", keep_alive )
        except CashyCommandFailed as exc:
            return { **answer, "message": f"The sign-in did not go through, and pressing Log In with the mouse did "
                                          f"not finish ({ exc }). Please look at the bank's window." }
        if checked.get( "ok" ):
            line = str( checked.get( "message" ) or checked.get( "line" ) or "" )
            return { **checked, "message": f"I pressed Log In with the mouse. { line }" }
        return { **answer, "message": f"I pressed Log In with the mouse and the bank moved on to '{ mask( title )[ :120 ]}'. "
                                      "It may want a code or a phone call; that part is yours." }

    def _wait( self, running: IRunningCashyCommand, what: str, keep_alive: Callable[[], Signal ]) -> tuple[ dict, Signal ]:
        """Heartbeat until the ADW answers. A read may be stopped; a step that has started runs to its end."""
        deadline, seen = self._clock.monotonic() + self._deadline, "continue"
        while True:
            answer = running.poll()
            if answer is not None:
                return answer, seen
            if self._clock.monotonic() >= deadline:
                running.stop()
                raise CashyCommandFailed( "timed out" )
            signal = keep_alive()
            if signal != "continue":
                seen = signal
                if what in READS:
                    running.stop()
                    return {}, signal
            self._clock.sleep( self._poll )

    def _where( self ) -> dict:
        return { "hostname": self._machine.hostname, "alias": self._machine.alias, "agent": self._machine.agent }

    def _outcome( self, answer: dict, what: str, session: str, actor: str ) -> AgentOutcome:
        data    = answer.get( "data" ) if isinstance( answer.get( "data" ), dict ) else {}
        line    = str( answer.get( "message" ) or answer.get( "line" ) or "" )[ :2000 ]
        ok      = bool( answer.get( "ok" ))
        saved   = data.get( "session" ) if isinstance( data.get( "session" ), dict ) else {}
        tab     = str( saved.get( "target_id" ) or "" )
        title   = ""
        if tab and self._titles is not None:
            try:
                title = mask( self._titles.title( tab ))[ :200 ]
            except Exception:                       # noqa: BLE001 -- a title is a nicety; the step's outcome stands
                title = ""
        details = { "cashy": what, "ok": ok, "machine": self._where(), "session": session, "actor": actor,
                    "state": data.get( "state" ) or saved.get( "state" ), "bank": saved.get( "bank", "" ),
                    "tab": tab, "url": saved.get( "url", "" ), "title": title,
                    "task": saved.get( "task", {}), "question": saved.get( "question", "" ),
                    "events": data.get( "events", [])[ -20: ],
                    "adw_id": str( data.get( "adw_id" ) or "" )}     # the run in the ADW Object Debugger
        #: what the caller asked to be told (accounts, transactions). It reaches the caller in this result and
        #: nowhere else: not the summary, not a log line, not the events above.
        private = data.get( "private" ) if isinstance( data.get( "private" ), dict ) else {}
        if private:
            details[ "result" ] = private
        where   = f"[{ self._machine.alias } { self._machine.hostname } session { session }: { details[ 'state' ] or '?' }]"
        body    = f"{ line }\n\n{ where }\n\n" + json.dumps( details, indent=1, default=str )[ :30000 ]
        summary = f"{ where } { line.splitlines()[ 0 ] if line else '' }".strip()[ :300 ]
        if ok:
            return AgentOutcome( kind=OutcomeKind.SUCCEEDED, performer=PERFORMER, summary=summary, body=body, details=details )
        return AgentOutcome( kind=OutcomeKind.FAILED, performer=PERFORMER, summary=summary, body=body, retryable=False,
                             details=details )

    def _failed( self, summary: str, what: str, session: str ) -> AgentOutcome:
        return AgentOutcome( kind=OutcomeKind.FAILED, performer=PERFORMER, summary=summary[ :300 ], body=summary, retryable=False,
                             details={ "cashy": what, "ok": False, "machine": self._where(), "session": session })

    def _refused( self, summary: str ) -> AgentOutcome:
        return AgentOutcome( kind=OutcomeKind.REFUSED, performer=PERFORMER,
                             summary=f"refused by the worker on { self._machine.alias } ({ self._machine.hostname }): { summary }",
                             details={ "machine": self._where() })


DIGITS = re.compile( r"\d{4,}" )


def mask( text: str ) -> str:
    """A tab title can hold an account number once signed in; keep the last four digits of any long run."""
    return DIGITS.sub( lambda m: "*" * ( len( m.group()) - 4 ) + m.group()[ -4: ], text )
