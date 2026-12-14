"""Offline: listing accounts, choosing one, reading its activity -- against sanitized page fixtures.

Nothing here has a browser. The activity page is a saved, invented list (`fixtures/activity_list.html`) in the shape
Fifth Third's page uses; the account tiles are options as `DomPageReader` produces them.
"""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from cashy.models import CashySession, Intent, PageOption, PageSnapshot, TransactionPage
from cashy.page.accounts import NamedAccountChooser, TileAccountReader
from cashy.page.transactions import DomTransactionReader, rows_from_html

FIXTURES = Path( __file__ ).parent / "fixtures"


def _tile( n: int, text: str, kind: str = "link" ) -> PageOption:
    return PageOption( number=n, kind=kind, tag="a", text=text, css=f"#t{ n }", href="javascript:;" )


TILES = [
    _tile( 1, "53 Essential Checking x5938 $1,111.11 Available" ),
    _tile( 2, "River of Life 1 x6285 $9.99 Available" ),
    _tile( 3, "5/3 Relationship Money Market x8245 $5.00 Available" ),
    _tile( 4, "MyAdvance™ x5938 $2.00 Balance" ),
    _tile( 5, "Pay bills x1234", ),
    _tile( 6, "Send money x1111", "button" ),
    _tile( 7, "Statements" ),
]


# -- the tiles ---------------------------------------------------------------------

def test_tiles_become_accounts_with_only_a_name_and_four_digits() -> None:
    found = TileAccountReader().accounts( TILES )
    assert [ a.masked for a in found ] == [ "53 Essential Checking •5938", "River of Life 1 •6285",
                                            "5/3 Relationship Money Market •8245", "MyAdvance™ •5938" ]
    assert all( "$" not in a.masked for a in found )


def test_an_action_is_never_an_account() -> None:
    names = [ a.name for a in TileAccountReader().accounts( TILES )]
    assert not any( n.lower().startswith(( "pay", "send" )) for n in names )


def test_bofa_account_details_link_accepts_dash_but_excludes_other_dash_links() -> None:
    path = "/myaccounts/brain/redirect.go"
    caption = "Adv Plus Banking - 1729"
    options = [
        _tile( 1, caption ).model_copy( update={ "href": path + "?source=overview&target=acctDetails&adx=fixture" }),
        _tile( 2, "Open an Account - 1234" ).model_copy( update={ "href": path + "?target=acctDetails" }),
        _tile( 3, "Other Bank - 9999" ).model_copy(
            update={ "href": "https://other.example" + path + "?target=acctDetails" } ),
        _tile( 4, "Credit Offer - 5555" ).model_copy( update={ "href": path + "?target=offers" }),
    ]
    [ account ] = TileAccountReader().accounts( options )
    assert account.last4 == "1729"
    assert account.option == options[ 0 ]


def test_bofa_statement_links_are_matched_by_account_and_card_date( monkeypatch ) -> None:
    from browser_workflows.models import Period
    from cashy.navigation import bofa_statements

    panel = "#stmt-panel .block-grid > .card"
    fixture = [
        ( "Feb 01, 2025", "Download PDF for February Statement for Adv Plus Banking - 1729" ),
        ( "Feb 01, 2026", "Download PDF for February Statement for Another Account - 8888" ),
        ( "Feb 06, 2026", "Download PDF for February Statement for Adv Plus Banking - 1729" ),
    ]
    opened = []

    def element( text ):
        return SimpleNamespace( text=text, is_displayed=lambda: True,
                                get_attribute=lambda key: "downloadPDFLink" if key == "id" else "#" )

    def find( css ):
        if css == panel:
            return [ element( "" ) for _ in fixture ]
        if css == f"{ panel }:nth-child(3 of .card).show-overlay":
            return [ element( "" ) ] if opened else []
        for number, ( date, label ) in enumerate( fixture, 1 ):
            card = f"{ panel }:nth-child({ number } of .card)"
            if css == f"{ card } .availableTillDate":
                return [ element( date ) ]
            if css == f"{ card } a.download-pdf-link":
                return [ element( label ) ]
        return []

    browser = SimpleNamespace( current_url="https://secure.bankofamerica.com/mycomm-acc-stmts-docs/", find=find,
                               bring_to_front=lambda: True )

    def press( turn, option ):
        opened.append( option.css )
        return True

    turn = SimpleNamespace( browser=lambda: browser, fail=pytest.fail,
                            services=SimpleNamespace( clicker=SimpleNamespace( press=press )))
    monkeypatch.setattr( bofa_statements, "_account_documents", lambda turn: "1729" )
    monkeypatch.setattr( bofa_statements, "_statement_controls", lambda turn, period: "stmt-panel" )
    selection = bofa_statements.statement_download( turn, Period( year=2026, month=2 ))
    assert selection is not None
    assert opened == [ f"{ panel }:nth-child(3 of .card) .front" ]
    assert selection.css == f"{ panel }:nth-child(3 of .card) a.download-pdf-link"


def test_bofa_statements_accordion_is_opened_by_its_body_not_by_aria_expanded( monkeypatch ) -> None:
    """Execution 35: a click in a background tab flipped aria-expanded while the panel body stayed hidden."""
    from cashy.navigation import bofa_statements

    state = SimpleNamespace( front=False, shown=False, clicks=0 )

    def click():
        state.clicks += 1
        state.shown = state.front and state.clicks >= 2     # the first press only half-opens it; the next one lands

    body = SimpleNamespace( is_displayed=lambda: state.shown )
    browser = SimpleNamespace( find=lambda css: [ body ] if css == "#panel0 > .panel-content" else [],
                               bring_to_front=lambda: setattr( state, "front", True ) or True )
    turn = SimpleNamespace( browser=lambda: browser, event=lambda *a: None )
    monkeypatch.setattr( bofa_statements, "_wait", lambda turn, ready, seconds=0: ready())
    section = SimpleNamespace( click=click )
    assert bofa_statements._open_panel( turn, section, "panel0" )
    assert state.front and state.clicks == 2
    assert bofa_statements._open_panel( turn, section, "panel0" ) and state.clicks == 2   # already open: no click


def test_bofa_statements_accordion_gives_up_when_the_panel_never_opens( monkeypatch ) -> None:
    from cashy.navigation import bofa_statements

    body = SimpleNamespace( is_displayed=lambda: False )
    clicks = []
    browser = SimpleNamespace( find=lambda css: [ body ], bring_to_front=lambda: True )
    turn = SimpleNamespace( browser=lambda: browser, event=lambda *a: None )
    monkeypatch.setattr( bofa_statements, "_wait", lambda turn, ready, seconds=0: ready())
    assert not bofa_statements._open_panel( turn, SimpleNamespace( click=lambda: clicks.append( 1 )), "panel0" )
    assert len( clicks ) == 3


@pytest.mark.parametrize( "words, last4", [
    ( "Essential Checking", "5938" ), ( "essential checking ending in 5938", "5938" ),
    ( "river of life", "6285" ), ( "8245", "8245" ), ( "6285", "6285" ), ( "myadvance 5938", "5938" ),
])
def test_an_account_is_chosen_by_name_or_digits( words: str, last4: str ) -> None:
    choice = NamedAccountChooser().choose( TileAccountReader().accounts( TILES ), words )
    assert choice.account is not None and choice.account.last4 == last4, choice.why


def test_digits_shared_by_two_accounts_are_not_guessed() -> None:
    choice = NamedAccountChooser().choose( TileAccountReader().accounts( TILES ), "5938" )
    assert choice.account is None and len( choice.candidates ) == 2 and "name" in choice.why


@pytest.mark.parametrize( "words", [ "pay bills", "send money 1111", "statements", "9999", "checking 6285", "" ])
def test_nothing_unlisted_is_chosen( words: str ) -> None:
    assert NamedAccountChooser().choose( TileAccountReader().accounts( TILES ), words ).account is None


# -- the rows --------------------------------------------------------------------------

def test_rows_are_read_as_printed_and_nothing_more() -> None:
    page = rows_from_html(( FIXTURES / "activity_list.html" ).read_text(), more=True )
    assert page.ready and page.more
    got = [( t.date, t.description, t.amount, t.direction, t.status, t.balance, t.day_balance ) for t in page.transactions]
    assert got == [
        ( "11/27/2026", "Sample Payroll Deposit", "$2,000.00", "credit", "posted", None, "$1,111.11" ),
        ( "11/27/2026", "Sample Grocery Store",   "$45.67",    "debit",  "posted", None, "$1,111.11" ),
        ( "11/24/2026", "Check # 1001",           "$1,200.00", "debit",  "posted", None, "$2,222.22" ),
    ]


def test_a_beginning_balance_line_is_not_a_transaction() -> None:
    page = rows_from_html(( FIXTURES / "activity_list.html" ).read_text())
    assert not any( "BALANCE" in ( t.description or "" ) for t in page.transactions )


def test_a_pending_row_is_marked_pending_and_an_unsigned_amount_has_no_direction() -> None:
    html = ( '<ul class="transaction-list"><li class="transaction-list__transaction"><span class="data-block__date">11/29/2026</span>'
            '<span class="data-block__description">Pending Sample Merchant</span><span class="data-block__secondary">$5.00</span></li></ul>' )
    [ row ] = rows_from_html( html ).transactions
    assert row.status == "pending" and row.direction == "unknown" and row.amount == "$5.00"


def test_a_row_with_no_amount_keeps_none_rather_than_a_guess() -> None:
    html = ( '<ul class="transaction-list"><li class="transaction-list__transaction"><span class="data-block__date">11/29/2026</span>'
            '<span class="data-block__description">Sample</span></li></ul>' )
    [ row ] = rows_from_html( html ).transactions
    assert row.amount is None and row.direction == "unknown" and row.status == "unknown"


def test_a_page_without_a_list_is_not_ready() -> None:
    class Browser:
        def _evaluate( self, script ): return { "html": "", "more": False }
    assert DomTransactionReader().read( Browser()) == TransactionPage()    # type: ignore[arg-type]


# -- the commands ------------------------------------------------------------------------

class _Browser:
    target_id = "t"
    current_url = "https://secure.example/olb/accounts"
    title = "Accounts"

    def __init__( self ) -> None:
        self.body = "Accounts"
        self.raised = False

    navigated: list[ str ] = []

    def navigate( self, url: str ) -> None: self.navigated.append( url )
    def body_text( self ) -> str: return self.body
    def bring_to_front( self ) -> bool:
        self.raised = True
        return True
    filled = False
    def sign_in_autofilled( self ) -> bool: return self.filled
    def release( self ) -> None: ...


class _Clicker:
    def __init__( self, browser: _Browser, after_body: str ) -> None:
        self.pressed: list[ str ] = []
        self._browser, self._after = browser, after_body

    def press( self, turn, option, approved: bool = False ) -> bool:
        self.pressed.append( option.text )
        self._browser.body = self._after
        return True


class _Reader:
    def __init__( self, *pages: PageSnapshot ) -> None: self._pages = list( pages )
    def snapshot( self, browser, bank ) -> PageSnapshot: return self._pages[ 0 ] if len( self._pages ) == 1 else self._pages.pop( 0 )


class _Rows:
    def __init__( self, html_by_body: dict[ str, str ], browser: _Browser ) -> None:
        self._html, self._browser = html_by_body, browser
    def read( self, browser ) -> TransactionPage:
        html = self._html.get( self._browser.body, "" )
        return rows_from_html( html ) if html else TransactionPage()


def _turn( tmp_path: Path, page: PageSnapshot, after_body: str, actor: str = "toyota" ):
    from cashy.kit import CashyKit
    from cashy.turn import Turn
    kit = CashyKit( port=9, db_path=tmp_path / "db.sqlite", data_dir=tmp_path / "cashy",
                    transfers_file=tmp_path / "none.txt", observers=[])
    services, browser = kit.services(), _Browser()
    services.reader = _Reader( page )
    services.clicker = _Clicker( browser, after_body )
    services.transaction_reader = _Rows({ after_body: ( FIXTURES / "activity_list.html" ).read_text()}, browser )
    services.connection = type( "C", (), { "attach": lambda self, target, hosts: browser })()
    turn = Turn( CashySession( id="s", state="ready", bank="fifth_third" ), services, actor )
    return turn, services, browser


def _page( options: list[ PageOption ], signed_in: bool | None = True, login: bool = False ) -> PageSnapshot:
    return PageSnapshot( url="https://secure.example/olb/accounts", title="Accounts", options=options,
                         signed_in=signed_in, login_form=login )


def test_list_accounts_reports_names_and_digits_and_no_money( tmp_path: Path ) -> None:
    turn, _, _ = _turn( tmp_path, _page( TILES ), "x" )
    turn.run( Intent( kind="list_accounts" ))
    said = " ".join( turn.lines )
    assert turn.ok and "Essential Checking •5938" in said
    assert "$" not in said and "1,111" not in said
    assert [ a[ "last4" ] for a in turn.private[ "accounts" ]] == [ "5938", "6285", "8245", "5938" ]


def test_select_account_presses_only_the_named_tile_and_confirms_the_page( tmp_path: Path ) -> None:
    body = "53 Essential Checking x5938 activity"
    turn, services, _ = _turn( tmp_path, _page( TILES ), body )
    turn.run( Intent( kind="select_account", account="essential checking 5938" ))
    assert turn.ok, turn.lines
    assert services.clicker.pressed == [ TILES[ 0 ].text ]


@pytest.mark.parametrize( "words", [ "pay bills", "send money", "5938", "nothing like it" ])
def test_selecting_never_presses_an_action_or_a_guess( tmp_path: Path, words: str ) -> None:
    turn, services, _ = _turn( tmp_path, _page( TILES ), "x" )
    turn.run( Intent( kind="select_account", account=words ))
    assert not turn.ok and services.clicker.pressed == []


def test_a_signed_out_session_is_a_human_authentication_report_not_a_click( tmp_path: Path ) -> None:
    turn, services, _ = _turn( tmp_path, _page([], signed_in=False, login=True ), "x" )
    turn.run( Intent( kind="list_accounts" ))
    assert not turn.ok and "human authentication" in " ".join( turn.lines ).lower() and services.clicker.pressed == []


def test_recent_transactions_keep_the_rows_out_of_every_line_and_event( tmp_path: Path ) -> None:
    body = "53 Essential Checking x5938 activity"
    turn, _, _ = _turn( tmp_path, _page( TILES ), body )
    turn.run( Intent( kind="recent_transactions", account="essential checking 5938", count=2 ))
    assert turn.ok, turn.lines
    assert [ t[ "description" ] for t in turn.private[ "transactions" ]] == [ "Sample Payroll Deposit", "Sample Grocery Store" ]
    everything = " ".join( turn.lines ) + " ".join( e.detail for e in turn.events )
    for secret in ( "Sample", "2,000", "45.67", "Check #" ):
        assert secret not in everything


def test_asking_for_more_than_the_page_has_says_so_and_invents_nothing( tmp_path: Path ) -> None:
    body = "53 Essential Checking x5938 activity"
    turn, _, _ = _turn( tmp_path, _page( TILES ), body )
    turn.run( Intent( kind="recent_transactions", account="essential checking 5938", count=10 ))
    assert turn.private[ "count" ] == 3 and turn.private[ "asked" ] == 10 and "only 3 of the 10" in " ".join( turn.lines )


def test_the_new_commands_are_registered_and_known_to_the_states( tmp_path: Path ) -> None:
    from cashy.session.states import SIGNED_IN
    from cashy.kit import CashyKit
    kit = CashyKit( port=9, db_path=tmp_path / "db.sqlite", data_dir=tmp_path / "cashy", transfers_file=tmp_path / "n.txt", observers=[])
    for kind in ( "foreground", "click_login", "list_accounts", "select_account", "recent_transactions" ):
        assert kind in SIGNED_IN and kit.actions().action( kind ).__class__.__name__ != "UnknownAction"


def test_click_login_presses_one_login_button_and_never_a_form_field( tmp_path: Path ) -> None:
    login = _tile( 1, "Log In", "button" )
    forgot = _tile( 2, "Forgot username or password", "link" )
    form = PageSnapshot( url="https://secure.example/login", title="Sign in", options=[ login ], signed_in=False, login_form=True )
    turn, services, _ = _turn( tmp_path, _page([ forgot, login ], signed_in=False ), "x" )
    services.reader = _Reader( _page([ forgot, login ], signed_in=False ), form )
    turn.run( Intent( kind="click_login" ))
    assert turn.ok, turn.lines
    assert services.clicker.pressed == [ "Log In" ] and turn.session.state == "awaiting_user_login"


def test_click_login_does_not_press_again_when_the_form_is_already_showing( tmp_path: Path ) -> None:
    form = PageSnapshot( url="https://secure.example/login", title="Sign in", options=[ _tile( 1, "Log In", "button" )],
                         signed_in=False, login_form=True )
    turn, services, _ = _turn( tmp_path, form, "x" )
    turn.run( Intent( kind="click_login" ))
    assert services.clicker.pressed == [] and "sign in yourself" in " ".join( turn.lines )


def test_click_login_with_no_such_button_reports_it( tmp_path: Path ) -> None:
    turn, services, _ = _turn( tmp_path, _page([ _tile( 1, "Forgot username", "link" )], signed_in=False ), "x" )
    turn.run( Intent( kind="click_login" ))
    assert not turn.ok and services.clicker.pressed == []


def _autofill_turn( tmp_path: Path, *pages: PageSnapshot, filled: bool = True ):
    turn, browser = _signing_in( tmp_path, "awaiting_user_login" )
    turn.services.reader = _Reader( *pages )
    browser.filled = filled
    return turn, browser


LOGIN_FORM = PageSnapshot( url="https://secure.example/olb/login", title="Sign in", signed_in=False, login_form=True,
                           options=[ _tile( 1, "Forgot username or password" ), _tile( 2, "Log In", "button" )])
SIGNED_IN  = _page( TILES, signed_in=True )


def test_click_login_submits_a_form_chrome_filled_and_keeps_the_sign_in_picture( tmp_path: Path ) -> None:
    turn, browser = _autofill_turn( tmp_path, LOGIN_FORM, SIGNED_IN )
    turn.run( Intent( kind="click_login" ))
    said = " ".join( turn.lines )
    assert turn.ok, turn.lines
    assert turn.services.clicker.pressed == [ "Log In" ] and turn.session.state == "ready"
    assert "Chrome had filled" in said and "signed in" in said
    assert len( browser.taken ) == 1 and turn.session.sign_in_screenshot


def test_click_login_leaves_a_form_chrome_did_not_fill_to_the_person( tmp_path: Path ) -> None:
    turn, browser = _autofill_turn( tmp_path, LOGIN_FORM, SIGNED_IN, filled=False )
    turn.run( Intent( kind="click_login" ))
    assert turn.services.clicker.pressed == [] and turn.session.state == "awaiting_user_login"
    assert "sign in yourself" in " ".join( turn.lines ) and browser.taken == []


def test_after_pressing_a_filled_form_a_code_check_is_handed_to_the_person( tmp_path: Path, monkeypatch ) -> None:
    import cashy.actions.account_actions as actions
    monkeypatch.setattr( actions, "SIGN_IN_SECONDS", 0.6 )
    still = LOGIN_FORM.model_copy( update={ "login_form": False, "options": []})     # a "we sent you a code" page
    turn, browser = _autofill_turn( tmp_path, LOGIN_FORM, still )
    turn.run( Intent( kind="click_login" ))
    said = " ".join( turn.lines )
    assert turn.ok and turn.services.clicker.pressed == [ "Log In" ]
    assert turn.session.state == "awaiting_user_login" and "code" in said and "yourself" in said
    assert browser.taken == []


def test_a_form_still_showing_after_the_press_is_not_called_a_code_check( tmp_path: Path, monkeypatch ) -> None:
    import cashy.actions.account_actions as actions
    monkeypatch.setattr( actions, "SIGN_IN_SECONDS", 0.6 )
    turn, _ = _autofill_turn( tmp_path, LOGIN_FORM, LOGIN_FORM )
    turn.run( Intent( kind="click_login" ))
    said = " ".join( turn.lines )
    assert "did not go through" in said and "code" not in said and turn.private == { "sign_in": "form_still_showing" }


def test_the_first_log_in_shows_the_form_and_a_filled_form_is_then_submitted( tmp_path: Path ) -> None:
    landing = _page([ _tile( 1, "Log In", "button" ), _tile( 2, "Open an account" )], signed_in=False )
    turn, _ = _autofill_turn( tmp_path, landing, LOGIN_FORM, SIGNED_IN )
    turn.run( Intent( kind="click_login" ))
    assert turn.ok, turn.lines
    assert turn.services.clicker.pressed == [ "Log In", "Log In" ] and turn.session.state == "ready"


def test_a_filled_form_with_two_log_in_buttons_is_not_guessed( tmp_path: Path ) -> None:
    two = LOGIN_FORM.model_copy( update={ "options": [ _tile( 1, "Log In", "button" ), _tile( 2, "Log in", "button" )]})
    turn, _ = _autofill_turn( tmp_path, two )
    turn.run( Intent( kind="click_login" ))
    assert not turn.ok and turn.services.clicker.pressed == []


def _opening( tmp_path: Path, *pages: PageSnapshot, filled: bool = True ):
    turn, browser = _signing_in( tmp_path, "idle" )
    turn.services.reader = _Reader( *pages )
    browser.filled = filled
    browser.current_url = "about:blank"                            # not on the bank yet
    def open_tab( url: str ) -> None:
        browser.current_url = "https://secure.53.com/olb/login"    # where the bank's login link lands
    browser.open_tab = open_tab
    return turn, browser


def test_open_bank_submits_a_form_chrome_filled_without_being_asked( tmp_path: Path ) -> None:
    turn, _ = _opening( tmp_path, LOGIN_FORM, SIGNED_IN )
    turn.run( Intent( kind="open_bank", bank="fifth_third" ))
    said = " ".join( turn.lines )
    assert turn.ok, turn.lines
    assert turn.services.clicker.pressed == [ "Log In" ] and turn.session.state == "ready"
    assert "Chrome had filled" in said and "Please sign in yourself" not in said and not turn.halted


def test_open_bank_leaves_a_form_chrome_did_not_fill_to_the_person( tmp_path: Path, monkeypatch ) -> None:
    import cashy.actions.account_actions as actions
    monkeypatch.setattr( actions, "AUTOFILL_SECONDS", 0.2 )
    turn, _ = _opening( tmp_path, LOGIN_FORM, filled=False )
    turn.run( Intent( kind="open_bank", bank="fifth_third" ))
    assert turn.services.clicker.pressed == [] and turn.session.state == "awaiting_user_login"
    assert "Please sign in yourself" in " ".join( turn.lines ) and turn.halted


# -- a notice box over the sign-in picture ----------------------------------------------------------

class _Notices:
    def __init__( self, heading: str ) -> None:
        self.heading, self.order = heading, []
    def dismiss( self, browser ) -> str:
        self.order.append( "dismiss" )
        return self.heading


def test_a_notice_box_is_closed_before_the_sign_in_picture_and_named_in_the_events( tmp_path: Path ) -> None:
    turn, browser = _signing_in( tmp_path, "awaiting_user_login" )
    notices = _Notices( "Attention" )
    turn.services.notices = notices
    real_capture = browser.capture_image
    browser.capture_image = lambda *a, **k: ( notices.order.append( "picture" ), real_capture( *a, **k ))[ 1 ]
    turn.run( Intent( kind="logged_in" ))
    assert notices.order == [ "dismiss", "picture" ]
    assert any( "Attention" in e.detail and "notice" in e.detail for e in turn.events )


class _Element:
    def __init__( self, page: "_NoticePage" ) -> None: self._page = page
    def click( self ) -> None:
        self._page.clicks += 1
        if self._page.closes:
            self._page.boxes.pop( 0 )


class _NoticePage:
    """Answers FIND_NOTICE_JS the way a page would: the heading of the first plain notice, or nothing."""
    def __init__( self, boxes: list[ str ], closes: bool = True ) -> None:
        self.boxes, self.closes, self.clicks = list( boxes ), closes, 0
    def _evaluate( self, script: str ):
        return { "heading": self.boxes[ 0 ]} if self.boxes else None
    def find( self, css: str ):
        return [ _Element( self )] if self.boxes and css == "[data-cashy-notice]" else []


def test_the_dismisser_presses_the_notice_once_and_names_it() -> None:
    from cashy.page.notices import AcknowledgeOnlyNoticeDismisser
    page = _NoticePage([ "Attention" ])
    assert AcknowledgeOnlyNoticeDismisser( settle_seconds=0 ).dismiss( page ) == "Attention"    # type: ignore[arg-type]
    assert page.clicks == 1


def test_a_box_that_stays_after_the_press_is_not_claimed_closed() -> None:
    from cashy.page.notices import AcknowledgeOnlyNoticeDismisser
    page = _NoticePage([ "Attention" ], closes=False )
    assert AcknowledgeOnlyNoticeDismisser( settle_seconds=0, close_seconds=0.3 ).dismiss( page ) == ""   # type: ignore[arg-type]
    assert page.clicks == 1


def test_no_notice_presses_nothing_and_a_broken_page_is_no_notice() -> None:
    from cashy.page.notices import AcknowledgeOnlyNoticeDismisser
    page = _NoticePage([])
    assert AcknowledgeOnlyNoticeDismisser( settle_seconds=0 ).dismiss( page ) == "" and page.clicks == 0    # type: ignore[arg-type]
    class Broken:
        def _evaluate( self, script ): raise RuntimeError( "page went away" )
    assert AcknowledgeOnlyNoticeDismisser( settle_seconds=0 ).dismiss( Broken()) == ""                     # type: ignore[arg-type]


def test_list_accounts_from_an_activity_page_presses_one_named_accounts_entry( tmp_path: Path ) -> None:
    nav  = PageOption( number=1, kind="link", tag="a", text="Accounts", css="nav" )
    pay  = PageOption( number=2, kind="link", tag="a", text="Pay & Transfer", css="nav" )
    turn, services, _ = _turn( tmp_path, _page([ pay, nav ]), "x" )
    services.reader = _Reader( _page([ pay, nav ]), _page( TILES ))
    turn.run( Intent( kind="list_accounts" ))
    assert turn.ok, turn.lines
    assert services.clicker.pressed == [ "Accounts" ]


def test_two_accounts_entries_are_a_guess_so_nothing_is_pressed_by_that_route( tmp_path: Path, monkeypatch ) -> None:
    import cashy.actions.account_actions as module
    monkeypatch.setattr( module, "arrive", lambda turn, goal: False )
    monkeypatch.setattr( _Browser, "current_url", "https://elsewhere.example/x" )
    a = PageOption( number=1, kind="link", tag="a", text="Accounts", css="nav" )
    b = PageOption( number=2, kind="link", tag="a", text="My Accounts", css="nav" )
    turn, services, _ = _turn( tmp_path, _page([ a, b ]), "x" )
    turn.run( Intent( kind="list_accounts" ))
    assert services.clicker.pressed == []


def test_more_that_appends_to_the_list_does_not_repeat_the_rows_already_held( tmp_path: Path ) -> None:
    from cashy.actions.account_actions import RecentTransactionsAction
    from cashy.models import Transaction
    def t( n: int ) -> Transaction:
        return Transaction( date="11/%02d/2026" % n, description=f"row {n}", amount="$1.00", direction="debit", status="posted" )
    first, grown = [ t( 1 ), t( 2 ), t( 3 )], [ t( 1 ), t( 2 ), t( 3 ), t( 4 ), t( 5 )]
    reads = iter([ TransactionPage( transactions=first, more=True, ready=True ), TransactionPage( transactions=first, more=True, ready=True )])
    turn, services, _ = _turn( tmp_path, _page( TILES ), "x" )
    services.transaction_reader = type( "R", (), { "read": lambda self, b: next( reads )})()
    RecentTransactionsAction._next = staticmethod( lambda turn, current: TransactionPage( transactions=grown, more=False, ready=True ))
    try:
        turn.run( Intent( kind="recent_transactions", count=5 ))
    finally:
        del RecentTransactionsAction._next
    descriptions = [ x[ "description" ] for x in turn.private.get( "transactions", [])]
    assert descriptions == [ "row 1", "row 2", "row 3", "row 4", "row 5" ], ( descriptions, turn.lines )


def test_with_no_menu_entry_the_banks_own_accounts_address_is_opened_inside_its_site( tmp_path: Path ) -> None:
    _Browser.navigated.clear()
    turn, services, browser = _turn( tmp_path, _page([]), "x" )
    browser.current_url = "https://secure.53.com/olb/accounts/accountDetails"
    services.reader = _Reader( _page([]), _page( TILES ))
    turn.run( Intent( kind="list_accounts" ))
    assert turn.ok, turn.lines
    assert _Browser.navigated == [ "https://secure.53.com/olb/accounts" ] and services.clicker.pressed == []


# -- the picture kept right after sign-in (EG, 2026-12-01) ---------------------------------

class _PictureBrowser( _Browser ):
    def __init__( self, works: bool = True ) -> None:
        super().__init__()
        self.works, self.taken = works, []

    def capture_image( self, path: str, image_format: str = "jpeg", full_page: bool = True ) -> bool:
        self.taken.append(( path, image_format, full_page ))
        if self.works:
            Path( path ).write_bytes( b"\xff\xd8 a picture" )
        return self.works


def _signing_in( tmp_path: Path, state: str, works: bool = True ):
    turn, services, _ = _turn( tmp_path, _page( TILES ), "53 Essential Checking x5938 activity" )
    browser = _PictureBrowser( works )
    browser.body = "53 Essential Checking x5938 activity"
    services.connection = type( "C", (), { "attach": lambda self, target, hosts: browser })()
    services.notices = None
    turn.session.state = state
    return turn, browser


def test_saying_logged_in_keeps_a_whole_page_picture_and_remembers_it( tmp_path: Path ) -> None:
    turn, browser = _signing_in( tmp_path, "awaiting_user_login" )
    turn.run( Intent( kind="logged_in" ))
    assert turn.session.state == "ready" and len( browser.taken ) == 1
    path, image_format, full_page = browser.taken[ 0 ]
    assert image_format == "jpeg" and full_page and path.endswith( ".jpg" )
    assert Path( path ).parent == tmp_path / "cashy" / "sign_in_screenshots" and "fifth_third_s_" in Path( path ).name
    assert turn.session.sign_in_screenshot == path


def test_signing_in_again_on_a_ready_session_takes_a_fresh_picture( tmp_path: Path ) -> None:
    turn, browser = _signing_in( tmp_path, "ready" )
    turn.run( Intent( kind="logged_in" ))
    assert len( browser.taken ) == 1 and turn.session.sign_in_screenshot


def test_a_picture_that_cannot_be_taken_is_not_a_failed_sign_in( tmp_path: Path ) -> None:
    turn, _ = _signing_in( tmp_path, "awaiting_user_login", works=False )
    turn.run( Intent( kind="logged_in" ))
    assert turn.ok and turn.session.state == "ready" and turn.session.sign_in_screenshot == ""
    assert not list(( tmp_path / "cashy" / "sign_in_screenshots" ).glob( "*" ))


def test_a_read_hands_back_the_sign_in_picture_and_takes_none_if_one_is_kept( tmp_path: Path ) -> None:
    turn, browser = _signing_in( tmp_path, "awaiting_user_login" )
    turn.run( Intent( kind="logged_in" ))
    turn.run( Intent( kind="recent_transactions", account="essential checking 5938", count=2 ))
    assert turn.ok, turn.lines
    assert len( browser.taken ) == 1 and turn.private[ "sign_in_screenshot" ] == turn.session.sign_in_screenshot


def test_a_read_on_a_session_signed_in_before_pictures_takes_one_first( tmp_path: Path ) -> None:
    turn, browser = _signing_in( tmp_path, "ready" )
    turn.run( Intent( kind="recent_transactions", account="essential checking 5938", count=2 ))
    assert turn.ok and len( browser.taken ) == 1 and Path( turn.private[ "sign_in_screenshot" ]).is_file()

def test_a_refused_operation_leaves_its_phase_failed_but_still_answers():
    import pytest
    for needed in ( "yaml", "rich", "dotenv" ):
        pytest.importorskip( needed )
    import browser_workflow_adw as adw
    from agent_comms.operations.base import OperationOutcome
    class Op:
        name, performer, description = "x", "t", "d"
        def run( self, args ):
            return OperationOutcome( ok=False, line="no", data={})
    class Log:
        def __getattr__( self, name ):
            return lambda *a, **k: None
    handle = type( "H", (), { "log": lambda self, **k: None })()
    try:
        adw.BrowserOperationPhase( Op(), {}, Log()).act( handle )
        raise AssertionError( "a refusal must fail the phase" )
    except adw.PhaseRefused as refused:
        assert refused.outcome.line == "no"
