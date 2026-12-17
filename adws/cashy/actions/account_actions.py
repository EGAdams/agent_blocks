"""Commands for hands-free account reading: bring the window up, press the button that shows the sign-in form,
list the accounts, pick one, read its latest activity.

Nothing here types or pays. A sign-in button is pressed while no password field is showing; once one is, the next
button submits it, and Cashy presses that one only when Chrome's password manager has already filled the form (EG,
2026-12-01) -- she never types, never reads a field, and a phone or code check after it is the person's. An account
is chosen only from the
tiles `TileAccountReader` found, and every press still goes through the risk policy, so an agent can never press
anything consequential. The words of a transaction never enter `turn.say` -- the lines are what every log keeps --
only `turn.private`, which reaches the caller and nothing else.
"""
from __future__ import annotations

import re
import time
from urllib.parse import urljoin
from pathlib import Path
from typing import TYPE_CHECKING

from ..banks.directory import on_hosts
from ..models import BankAccount, Intent, PageOption, PageSnapshot, Transaction
from ..page.ranker import ACTIONABLE
from .page_actions import arrive

if TYPE_CHECKING:
    from ..turn import Turn

DEFAULT_COUNT = 10
MAX_COUNT     = 25
MAX_PAGES     = 8
WAIT_SECONDS  = 20.0


def _wait( turn: "Turn", ready, seconds: float = WAIT_SECONDS ):
    """Poll `ready()` until it returns something truthy; the page is a single-page app and fills in late."""
    deadline = time.monotonic() + seconds
    value = ready()
    while not value and time.monotonic() < deadline:
        time.sleep( 0.5 )
        value = ready()
    return value


class ForegroundAction:
    """Raise the banking window above everything else on the desktop. Best effort, and it says which."""

    def run( self, intent: Intent, turn: "Turn" ) -> None:
        raised = turn.browser().bring_to_front()
        turn.event( "navigating", "bring the bank's window to the front" )
        turn.say( "The bank's window is in front." if raised else
                  "I asked Chrome to raise the bank's window but could not confirm it is in front." )


class ClickLoginAction:
    """Press the page's Log In button so the sign-in form appears. The person signs in themselves -- unless Chrome
    has already filled the form, and then pressing Log In once more submits what Chrome filled (EG, 2026-12-01)."""

    def run( self, intent: Intent, turn: "Turn" ) -> None:
        bank = turn.bank
        if bank is None:
            turn.fail( "Which bank? Open one first." )
            return
        raised = turn.browser().bring_to_front()
        page = turn.read_page()
        if page.login_form:
            if not _submit_autofilled( turn, page ):
                turn.say( "The sign-in form is already showing" + ( " and the window is in front." if raised else "." )
                          + " Please sign in yourself; I will not type or submit it. Tell me when you are logged in." )
                turn.move( "awaiting_user_login" )
            return
        if page.signed_in:
            turn.say( "You are already signed in; there is no Log In button to press." )
            return
        button = _login_button( turn, page )
        if button is None or not turn.services.clicker.press( turn, button ):
            return
        after = _wait( turn, lambda: _with_form( turn.read_page()), 12.0 )
        if after is None:
            turn.fail( "I pressed Log In, but the sign-in form did not appear." )
            return
        if submit_if_filled( turn, after ):
            return
        turn.move( "awaiting_user_login" )
        turn.say( "The sign-in form is showing. Please sign in yourself; I will not type anything. "
                  "Tell me when you are logged in." )


AUTOFILL_SECONDS = 3.0      # Chrome fills a form a moment after it is drawn
SIGN_IN_SECONDS  = 30.0


def submit_if_filled( turn: "Turn", page: PageSnapshot ) -> bool:
    """Give Chrome a moment to fill the showing form, then press Log In on it. False: not filled, nothing pressed."""
    return bool( _wait( turn, lambda: turn.browser().sign_in_autofilled(), AUTOFILL_SECONDS )) and _submit_autofilled( turn, page )


def _with_form( page: PageSnapshot ) -> PageSnapshot | None:
    return page if page.login_form else None


def _login_button( turn: "Turn", page: PageSnapshot ) -> PageOption | None:
    """The page's one Log In button, or None (already said why)."""
    words = list( turn.bank.login_words )
    ranked = [ r for r in turn.services.ranker.rank( page.options, words ) if _is_login_button( r.option, words )]
    if not ranked:
        turn.fail( "I do not see a Log In button on this page." )
        return None
    if len( ranked ) > 1 and ranked[ 0 ].score - ranked[ 1 ].score < 0.5:
        turn.fail( "More than one Log In button matches (" + ", ".join( r.option.text for r in ranked[ :3 ])
                   + "); I will not guess." )
        return None
    return ranked[ 0 ].option


def _submit_autofilled( turn: "Turn", page: PageSnapshot ) -> bool:
    """Press Log In on a form Chrome has filled, then hand over to 'I'm logged in' once the bank shows it.
    False, having pressed nothing, when Chrome did not fill it -- the person signs in as before."""
    if not turn.browser().sign_in_autofilled():
        return False
    button = _login_button( turn, page )
    if button is None:
        return True                                         # already said why; nothing pressed
    turn.browser().bring_to_front()                         # a real mouse press is what hands Chrome's fill to the page
    turn.move( "awaiting_user_login" )
    if not turn.services.clicker.press( turn, button ):
        return True
    turn.event( "navigating", "Chrome had filled the sign-in form, so I pressed Log In" )
    if not _wait( turn, lambda: turn.read_page().signed_in, SIGN_IN_SECONDS ):
        if turn.read_page().login_form:                     # the press never got past the form
            turn.private = { "sign_in": "form_still_showing" }
            turn.say( "I pressed Log In, but the sign-in form is still showing, so the sign-in did not go through. "
                      "Please finish signing in yourself and tell me when you are logged in." )
            return True
        turn.say( "Chrome had filled the sign-in form, so I pressed Log In, but the bank has not shown your accounts "
                  "yet -- it may be asking for a code or a phone check. Please finish signing in yourself and tell me "
                  "when you are logged in." )
        return True
    turn.say( "Chrome had filled the sign-in form, so I pressed Log In." )
    turn.handle( Intent( kind="logged_in" ))
    return True


def _is_login_button( option: PageOption, words: list[ str ]) -> bool:
    """A short caption that IS a login phrase. 'Log in to see rates' and 'Forgot username' are not it."""
    caption = " ".join( re.findall( r"[a-z]+", ( option.text or option.label ).casefold()))
    return option.kind in ACTIONABLE and caption in { " ".join( re.findall( r"[a-z]+", w.casefold())) for w in words }


class ListAccountsAction:
    def run( self, intent: Intent, turn: "Turn" ) -> None:
        page = ensure_accounts_page( turn )
        if page is None:
            return
        accounts = turn.services.account_reader.accounts( page.options )
        turn.private = { "accounts": [ { "number": i, "name": a.name, "last4": a.last4, "masked": a.masked }
                                       for i, a in enumerate( accounts, 1 )]}
        turn.say( f"I see { len( accounts ) } account{ '' if len( accounts ) == 1 else 's' }: "
                  + "; ".join( a.masked for a in accounts ) + "." )


class SelectAccountAction:
    def run( self, intent: Intent, turn: "Turn" ) -> None:
        page = ensure_accounts_page( turn )
        if page is None:
            return
        accounts = turn.services.account_reader.accounts( page.options )
        choice   = turn.services.account_chooser.choose( accounts, intent.account or intent.target )
        if choice.account is None:
            turn.fail( choice.why + ( ". Accounts here: " + "; ".join( a.masked for a in choice.candidates )
                                      if choice.candidates else "." ))
            return
        account = choice.account
        if not turn.services.clicker.press( turn, account.option ):
            return
        if not _wait( turn, lambda: on_account_page( turn, account )):
            turn.fail( f"I pressed { account.masked } but could not confirm its page opened." )
            return
        turn.session.task.goal   = "account_activity"
        turn.session.task.status = "completed"
        turn.private = { "selected": { "name": account.name, "last4": account.last4 }}
        turn.say( f"Selected { account.masked }; its page is open." )


class RecentTransactionsAction:
    def run( self, intent: Intent, turn: "Turn" ) -> None:
        count = min( max( intent.count or DEFAULT_COUNT, 1 ), MAX_COUNT )
        wanted_page = max( intent.page or 1, 1 )
        if not _kept( turn.session.sign_in_screenshot ):
            turn.remember_sign_in()             # signed in before pictures were kept: take it now, before moving on
        account: BankAccount | None = None
        if intent.account or intent.target:
            account = self._account_page( intent, turn )
            if account is None:
                return
        reader = turn.services.transaction_reader
        found  = _wait( turn, lambda: _rows( reader.read( turn.browser())))
        if not found:
            turn.fail( "This is not an account activity page, or its transactions have not loaded"
                       + ( "; select an account first." if account is None else "." ))
            return
        current = reader.read( turn.browser())
        for _ in range( wanted_page - 1 ):                  # the page the caller asked for
            current = self._next( turn, current )
            if current is None:
                turn.fail( f"There is no page { wanted_page } of activity." )
                return
        rows: list[ Transaction ] = list( current.transactions )
        presses = 0
        while len( rows ) < count and current.more and presses < MAX_PAGES:        # fewer than asked: the next page
            following = self._next( turn, current )
            if following is None:
                break
            presses += 1
            current = following
            # the bank's "More" appends to the list already showing, so the new read starts with the rows we hold
            rows = list( current.transactions ) if current.transactions[ :len( rows ) ] == rows else rows + current.transactions
        rows = rows[ :count ]
        complete = [ t for t in rows if t.date and t.description and t.amount ]
        turn.private = { "account": { "name": account.name, "last4": account.last4 } if account else {},
                         "page": wanted_page, "count": len( rows ), "asked": count, "more_available": current.more,
                         "verified": { "rows_read": len( rows ), "rows_with_date_description_amount": len( complete ),
                                       "account_confirmed_on_page": account is not None },
                         "transactions": [ t.model_dump() for t in rows ],
                         "sign_in_screenshot": turn.session.sign_in_screenshot if _kept( turn.session.sign_in_screenshot ) else "" }
        who = f" from { account.masked }" if account else ""
        short = "" if len( rows ) >= count else f" (the page offered only { len( rows )} of the { count } asked for)"
        turn.say( f"Read { len( rows )} transaction{ '' if len( rows ) == 1 else 's' }{ who }, page { wanted_page }{ short }. "
                  "The rows are in the result, not in this line." )

    @staticmethod
    def _account_page( intent: Intent, turn: "Turn" ) -> BankAccount | None:
        """Make sure the named account's page is the one showing. None (already said why) when it cannot be."""
        page     = turn.read_page()
        accounts = turn.services.account_reader.accounts( page.options )
        words    = intent.account or intent.target
        chosen   = turn.services.account_chooser.choose( accounts, words ).account if accounts else None
        if chosen is None:
            # not on the accounts list: perhaps already on that account's own page
            body = turn.browser().body_text()
            digits = re.findall( r"(?<!\d)\d{4}(?!\d)", words )
            if digits and all( d in body for d in digits ) and _rows( turn.services.transaction_reader.read( turn.browser())):
                return BankAccount( option=PageOption( number=0, kind="other", tag="", text="", css="" ),
                                    name=_name_from( words ), last4=digits[ 0 ])
            select = Intent( kind="select_account", account=intent.account, target=intent.target )
            SelectAccountAction().run( select, turn )
            if turn.halted or not turn.ok:
                return None
            page = turn.read_page()
            return _selected( turn )
        if on_account_page( turn, chosen ):
            return chosen
        SelectAccountAction().run( Intent( kind="select_account", account=intent.account, target=intent.target ), turn )
        if turn.halted or not turn.ok:
            return None
        return chosen

    @staticmethod
    def _next( turn: "Turn", current ):
        page = turn.read_page()
        bank = turn.bank
        ranked = turn.services.ranker.rank( page.options, bank.more_words if bank else [ "next", "load more" ])
        ranked = [ r for r in ranked if _is_more_control( r.option )]
        if len( ranked ) != 1:                    # none, or two controls that could both be "more": never guess
            return None
        before = [ t.model_dump() for t in current.transactions ]
        if not turn.services.clicker.press( turn, ranked[ 0 ].option ):
            return None
        reader = turn.services.transaction_reader
        fresh  = _wait( turn, lambda: _changed( reader.read( turn.browser()), before ), 15.0 )
        return fresh or None


def _kept( path: str ) -> bool:
    """A sign-in picture that is still on disk."""
    return bool( path ) and Path( path ).is_file()


def _name_from( words: str ) -> str:
    return " ".join( w for w in re.findall( r"[A-Za-z]+", words )).strip() or "account"


def _selected( turn: "Turn" ) -> BankAccount | None:
    chosen = turn.private.get( "selected" ) if hasattr( turn, "private" ) else None
    if not chosen:
        return None
    return BankAccount( option=PageOption( number=0, kind="other", tag="", text="", css="" ),
                        name=chosen[ "name" ], last4=chosen[ "last4" ])


def _rows( page ):
    return page if page.ready and page.transactions else None


def _changed( page, before: list[ dict ]):
    return page if page.ready and page.transactions and [ t.model_dump() for t in page.transactions ] != before else None


def _is_more_control( option: PageOption ) -> bool:
    """A short caption that asks for more of the same list. Not 'Next steps' or 'Pay next bill'."""
    caption = " ".join( re.findall( r"[a-z]+", ( option.text or option.label ).casefold()))
    return option.kind in ACTIONABLE and caption in { "next", "next page", "load more", "show more", "view more",
                                                      "more", "more transactions", "load more transactions",
                                                      "show more transactions", "view more transactions" }


def on_account_page( turn: "Turn", account: BankAccount ) -> bool:
    """Does the page now showing belong to this account? Its name and last four are on it, and it lists rows."""
    try:
        body = turn.browser().body_text()
    except Exception:                                        # noqa: BLE001 -- mid-navigation; the caller waits and asks again
        return False
    words = [ w for w in re.findall( r"[a-z0-9]+", account.name.casefold()) if len( w ) > 1 ]
    text  = body.casefold()
    return account.last4 in body and all( w in text for w in words ) \
        and bool( turn.services.transaction_reader.read( turn.browser()).ready )


ACCOUNTS_NAV = frozenset({ "accounts", "my accounts", "account summary", "all accounts" })


def ensure_accounts_page( turn: "Turn" ) -> PageSnapshot | None:
    """The page that lists the accounts, reached from wherever the session is. None (already said why) if not."""
    s = turn.session
    if s.state == "awaiting_user_login":
        page = turn.read_page()
        if not page.signed_in:
            turn.fail( "Human sign-in is required first: please sign in to " + ( turn.bank.title if turn.bank else "the bank" )
                       + ", then tell me you are logged in." )
            return None
        turn.move( "ready" )
    page = turn.read_page()
    if page.login_form or page.signed_in is False:
        turn.fail( "The session is signed out: human authentication is required. Use click_login to show the form, "
                   "sign in yourself, then tell me you are logged in." )
        return None
    if turn.services.account_reader.accounts( page.options ):
        return page
    bank = turn.bank
    known_links = [ o for o in page.options if o.kind == "link" and o.href and bank and bank.accounts_url
                    and urljoin( page.url, o.href ).rstrip( "/" ) == bank.accounts_url.rstrip( "/" ) ]
    nav = known_links or [ o for o in page.options if o.text.strip().lower() in ACCOUNTS_NAV and o.kind in ACTIONABLE ]
    if len( nav ) == 1:                    # one plainly named way back to the list (a menu entry): press it, nothing else
        if not turn.services.clicker.press( turn, nav[ 0 ] ):
            return None
        return _final( turn )
    if bank and bank.accounts_url and on_hosts( turn.browser().current_url, bank.hosts ):
        turn.browser().navigate( bank.accounts_url )       # the bank's own accounts address, only while inside the bank's site
        return _final( turn )
    if not arrive( turn, "accounts" ):
        return None if not turn.ok or turn.halted else _final( turn )
    return _final( turn )


def _final( turn: "Turn" ) -> PageSnapshot | None:
    page = _wait( turn, lambda: turn.read_page() if turn.services.account_reader.accounts( turn.read_page().options ) else None )
    if page is None:
        turn.fail( "I could not find the accounts list on this page." )
    return page
