"""The values that cross between Cashy's pieces. Data only."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from browser_workflows.models import Period


def utc_now() -> str:
    return datetime.now( timezone.utc ).isoformat( timespec="seconds" )


# -- state ---------------------------------------------------------------------

#: Where a conversation rests between turns (the GoF State objects).
SessionStateName = Literal[ "idle", "awaiting_user_login", "ready", "awaiting_user_input", "paused" ]

#: What Cashy is doing inside a turn. Reported to observers, never rested in.
Activity = Literal[ "connecting", "navigating", "inspecting_dom", "executing_adw", "exploring",
                    "downloading", "learning", "completed", "failed" ]

TaskStatus = Literal[ "none", "running", "waiting", "paused", "completed", "failed" ]


# -- banks ---------------------------------------------------------------------

class GoalVocabulary( BaseModel ):
    """The words a bank's site uses for one destination, best first, and the
    words that say Cashy has arrived there."""
    model_config = ConfigDict( frozen=True )

    words:   list[ str ]
    arrived: list[ str ] = Field( default_factory=list )


class BankProfile( BaseModel ):
    """Everything bank-specific, as data. A new bank is one of these."""
    model_config = ConfigDict( frozen=True )

    key:              str
    title:            str
    names:            list[ str ]
    login_url:        str
    hosts:            list[ str ]
    signed_in_words:  list[ str ] = Field( default_factory=lambda: [ "sign out", "log out", "log off", "logout", "signout" ])
    goals:            dict[ str, GoalVocabulary ] = Field( default_factory=dict )
    #: the captions of the button that opens the sign-in form (never the one that submits it)
    login_words:      list[ str ] = Field( default_factory=lambda: [ "log in", "login", "sign in", "sign on" ])
    #: the bank's own address for its accounts list, opened when a menu entry is not on offer (read-only: a plain page load)
    accounts_url:     str = ""
    #: the captions of the control that shows the next page of activity
    more_words:       list[ str ] = Field( default_factory=lambda: [ "next page", "next", "load more", "show more", "more",
                                                                     "view more", "more transactions" ])


# -- the page ------------------------------------------------------------------

OptionKind = Literal[ "link", "button", "field", "list", "other" ]


class PageOption( BaseModel ):
    """One thing on the page a person could act on, numbered as Cashy said it."""
    number: int
    kind:   OptionKind
    tag:    str
    text:   str
    css:    str
    href:   str = ""
    label:  str = ""


class PageSnapshot( BaseModel ):
    url:       str
    title:     str
    options:   list[ PageOption ]
    signed_in: bool | None = None          # None: cannot tell from the page
    login_form: bool = False


class RankedOption( BaseModel ):
    option: PageOption
    score:  float
    why:    str = ""


class Risk( BaseModel ):
    consequential: bool
    reason:        str = ""


# -- conversation --------------------------------------------------------------

IntentKind = Literal[
    "open_bank", "logged_in", "go_to", "click", "click_number", "list_options", "go_back", "stop", "pause",
    "resume", "try_another", "remember", "save_adw", "get_statement", "find_transaction", "status",
    "confirm", "deny", "answer", "help", "unknown",
    "foreground", "click_login", "list_accounts", "select_account", "recent_transactions",
]


class Intent( BaseModel ):
    kind:    IntentKind
    text:    str = ""                      # the sentence it came from
    bank:    str = ""                      # a BankProfile key
    goal:    str = ""                      # a goal key, e.g. "statements"
    target:  str = ""                      # words naming an element ("Statements")
    number:  int = 0                       # "the second one" -> 2
    period:  Period | None = None
    account: str = ""                      # a masked account, "•6285"
    again:   bool = False                  # "download it again"
    count:   int = 0                       # how many transactions ("the last 10"); 0 means the default
    page:    int = 0                       # which page of activity (1 is the newest); 0 means the first


class Question( BaseModel ):
    """What Cashy is waiting to be told, and what to do with the answer."""
    about:   Literal[ "period", "account", "choice", "approval", "bank", "transaction" ]
    prompt:  str
    choices: list[ PageOption ] = Field( default_factory=list )
    hints:   list[ "TransferHint" ] = Field( default_factory=list )
    resume:  Intent | None = None          # the request the answer completes


class NavigationStep( BaseModel ):
    """One move Cashy made, as it would be replayed. No values, ever."""
    action:     Literal[ "click", "back", "open" ]
    text:       str = ""
    css:        str = ""
    tag:        str = ""
    label:      str = ""
    url_before: str = ""
    url_after:  str = ""
    undone:     bool = False


class CashyTask( BaseModel ):
    goal:    str = ""                      # statements | statement_download | transfer_activity | login | ...
    period:  Period | None = None
    account: str = ""
    subject: str = ""                      # "Housing Gas Bill"
    status:  TaskStatus = "none"
    detail:  str = ""
    mode:    Literal[ "", "discovery", "playback" ] = ""
    tried:   list[ str ] = Field( default_factory=list )   # option css already tried for this goal


class CashySession( BaseModel ):
    """What survives between turns. Sanitised before it is saved: no query
    strings, account numbers masked, no field values."""
    id:              str = "default"
    state:           SessionStateName = "idle"
    bank:            str = ""
    target_id:       str = ""
    url:             str = ""
    task:            CashyTask = Field( default_factory=CashyTask )
    options:         list[ PageOption ] = Field( default_factory=list )
    trail:           list[ NavigationStep ] = Field( default_factory=list )
    trail_start:     str = ""
    question:        Question | None = None
    paused_from:     SessionStateName | None = None
    asked_from:      SessionStateName | None = None   # where a question was asked from
    #: the picture of the bank's page taken right after the person last signed in ("" when none was taken)
    sign_in_screenshot: str = ""
    updated_at:      str = Field( default_factory=utc_now )


# -- replies -------------------------------------------------------------------

class CashyEvent( BaseModel ):
    activity: Activity | SessionStateName
    detail:   str = ""
    at:       str = Field( default_factory=utc_now )


class CashyReply( BaseModel ):
    lines:  list[ str ]
    state:  SessionStateName
    ok:     bool = True
    events: list[ CashyEvent ] = Field( default_factory=list )
    #: what the caller asked to be told but no log may hold (a transaction's words and amount). It travels in the
    #: reply only; `lines` and `events` -- what every observer and run record sees -- never carry it.
    private: dict = Field( default_factory=dict )

    @property
    def text( self ) -> str:
        return "\n".join( self.lines )


# -- learning ------------------------------------------------------------------

WorkflowStatus = Literal[ "candidate", "verified", "retired" ]


class WorkflowVersion( BaseModel ):
    """One version of a learned banking workflow. The steps live in the
    recording `playback` names; this row says which bank, which goal, which
    version, and whether a live run has proved it."""
    id:          int = 0
    bank:        str
    goal:        str
    version:     int
    playback:    str
    status:      WorkflowStatus = "candidate"
    start_url:   str = ""
    needs:       list[ str ] = Field( default_factory=list )     # placeholders: year, month_name, ...
    note:        str = ""
    created_at:  str = Field( default_factory=utc_now )
    verified_run: int = 0


class ResolvedWorkflow( BaseModel ):
    """A way that already exists to reach a goal."""
    playback: str
    source:   Literal[ "learned", "hand-made" ]
    version:  WorkflowVersion | None = None


class ProcedureMemory( BaseModel ):
    """What LanceDB holds: a sentence about how, and a pointer to the version
    that does it. Never a step, never a page."""
    bank:     str
    goal:     str
    playback: str
    version:  int
    summary:  str
    at:       str = Field( default_factory=utc_now )


class DownloadRecord( BaseModel ):
    bank:    str
    account: str = ""                      # masked
    period:  str = ""                      # "2025-09"
    path:    str
    size:    int
    sha256:  str
    at:      str = Field( default_factory=utc_now )


class TransferHint( BaseModel ):
    """A payee in the person's own transfer records that a request may mean."""
    payee:      str
    count:      int
    accounts:   list[ str ]                # masked, as the records name them
    last_date:  str = ""
    last_amount: str = ""
    score:      float = 0.0


# -- navigating ----------------------------------------------------------------

#: How an exploration ended: on the page, stopped to ask, or out of ideas.
ExploreOutcome = Literal[ "arrived", "asked", "lost" ]


class PlaybackResult( BaseModel ):
    ok:      bool
    run_id:  int = 0
    state:   str = ""
    message: str = ""


Question.model_rebuild()
CashySession.model_rebuild()


# -- the dashboard desk --------------------------------------------------------

class DeskHandoff( BaseModel ):
    """'Put Toyota on': which dashboard window to open. The key is one of
    receptionist_team's HANDOFF_AGENTS, which the dashboard mirrors."""
    model_config = ConfigDict( frozen=True )

    agent: str
    name:  str


# -- accounts and their activity ------------------------------------------------

Direction = Literal[ "debit", "credit", "unknown" ]
TxStatus  = Literal[ "pending", "posted", "unknown" ]


class BankAccount( BaseModel ):
    """One account tile on the accounts page: its name and the last four digits the bank itself shows.
    No balance -- nothing here asks for one -- and never a full number."""
    model_config = ConfigDict( frozen=True )

    option: PageOption
    name:   str
    last4:  str

    @property
    def masked( self ) -> str:
        return f"{ self.name } •{ self.last4 }"


class AccountChoice( BaseModel ):
    """Which account the words named: one, none, or several (then the caller must say more)."""
    account:    BankAccount | None = None
    candidates: list[ BankAccount ] = Field( default_factory=list )
    why:        str = ""


class Transaction( BaseModel ):
    """One row of the account activity page, as the page printed it. A field the page did not show is None:
    nothing is inferred, estimated or filled in."""
    date:        str | None = None          # the date text as shown, e.g. "Nov 28, 2026"
    description: str | None = None
    amount:      str | None = None          # unsigned, as shown, e.g. "$12.34"
    direction:   Direction = "unknown"      # debit or credit, only when the page shows the sign or says so
    status:      TxStatus = "unknown"       # pending or posted, only when the page says so
    balance:     str | None = None          # a running balance printed on the row itself; None when it prints none
    day_balance: str | None = None          # the balance the page prints in this row's date header, when it does


class TransactionPage( BaseModel ):
    transactions: list[ Transaction ] = Field( default_factory=list )
    more:         bool = False             # a "next / load more" control is on the page
    ready:        bool = False             # an activity list was found at all
