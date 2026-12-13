"""Offline: Cashy's pieces, with no browser and no network."""
from __future__ import annotations

from pathlib import Path

import pytest

from browser_workflows.errors import BrowserWorkflowError
from browser_workflows.models import Period


def _kit( tmp_path: Path ):
    from cashy.kit import CashyKit
    return CashyKit( port=9, db_path=tmp_path / "db.sqlite", data_dir=tmp_path / "cashy",
                     transfers_file=tmp_path / "none.txt", observers=[])


def _option( text: str, kind: str = "button", href: str = "", number: int = 1 ):
    from cashy.models import PageOption
    return PageOption( number=number, kind=kind, tag="a" if kind == "link" else "button", text=text,
                       css=f"#o{ number }", href=href )


# -- reading what the person said ----------------------------------------------

@pytest.mark.parametrize( "said, kinds", [
    ( "Cashy, open Chase",                                [ "open_bank" ]),
    ( "I'm logged in. Open my statements.",               [ "logged_in", "go_to" ]),
    ( "Download my September 2025 statement.",            [ "get_statement" ]),
    ( "download it again",                                [ "get_statement" ]),
    ( "Remember how you did that.",                       [ "remember" ]),
    ( "click the second matching result",                 [ "click_number" ]),
    ( "What options do you see?",                         [ "list_options" ]),
    ( "go back",                                          [ "go_back" ]),
    ( "open the Transfer Activity for the Housing Gas Bill", [ "find_transaction" ]),
])
def test_interpreter_reads_the_mission_phrases( tmp_path: Path, said: str, kinds: list[ str ]) -> None:
    kit = _kit( tmp_path )
    from cashy.conversation.interpreter import RuleChainInterpreter
    from cashy.conversation.rules import default_rules
    intents = RuleChainInterpreter( default_rules( kit.banks(), kit.workflows.period_parser())).interpret( said )
    assert [ i.kind for i in intents ] == kinds


@pytest.mark.parametrize( "said", [ "open the login page", "go to the login page", "open my bank",
                                    "login page", "can you open the sign-in page", "log me in", "please log in" ])
def test_a_login_request_without_a_bank_is_still_an_open( tmp_path: Path, said: str ) -> None:
    kit = _kit( tmp_path )
    from cashy.conversation.interpreter import RuleChainInterpreter
    from cashy.conversation.rules import default_rules
    [ intent ] = RuleChainInterpreter( default_rules( kit.banks(), kit.workflows.period_parser())).interpret( said )
    assert intent.kind == "open_bank" and intent.bank == ""


def test_an_unnamed_login_request_asks_which_bank_when_there_is_none( tmp_path: Path ) -> None:
    from cashy.models import CashySession
    _kit( tmp_path ).sessions().save( CashySession( id="n", state="idle" ))
    reply = _kit( tmp_path ).agent().turn( "open the login page", session_id="n" )
    assert "which bank" in reply.text.lower()


def test_statement_request_carries_bank_and_period( tmp_path: Path ) -> None:
    kit = _kit( tmp_path )
    from cashy.conversation.interpreter import RuleChainInterpreter
    from cashy.conversation.rules import default_rules
    [ intent ] = RuleChainInterpreter( default_rules( kit.banks(), kit.workflows.period_parser())).interpret(
        "get my September 2025 Chase statement" )
    assert intent.bank == "chase" and intent.period == Period( year=2025, month=9 )


# -- what is never kept --------------------------------------------------------

def test_sanitizer_masks_accounts_money_and_query_strings_but_not_hosts() -> None:
    from cashy.storage.sanitizer import mask_text, mask_url
    assert mask_text( "Checking 1234567890 paid $1,204.33" ) == "Checking •7890 paid $…"
    assert mask_text( "September 2025" ) == "September 2025"
    assert mask_url( "http://127.0.0.1:45633/acct/123456789?token=abc#x" ) == "http://127.0.0.1:45633/acct/•6789"


def test_saved_session_holds_no_query_strings_or_account_numbers( tmp_path: Path ) -> None:
    from cashy.models import CashySession
    store = _kit( tmp_path ).sessions()
    store.save( CashySession( id="s", url="https://bank.example/acct/123456789?session=SECRET",
                              options=[ _option( "Account 9876543210" )]))
    raw = ( tmp_path / "db.sqlite" ).read_bytes()
    assert b"SECRET" not in raw and b"123456789" not in raw and b"9876543210" not in raw
    assert store.load( "s" ).url == "https://bank.example/acct/•6789"


# -- states ----------------------------------------------------------------------

def test_a_paused_session_resumes_only_where_it_was() -> None:
    from cashy.models import CashySession
    from cashy.session.machine import TableStateMachine
    from cashy.session.states import ALL_STATES
    machine, session = TableStateMachine( ALL_STATES ), CashySession( state="ready" )
    machine.move( session, "paused" )
    assert session.paused_from == "ready"
    with pytest.raises( BrowserWorkflowError ):
        machine.move( session, "awaiting_user_login" )
    machine.move( session, "ready" )
    assert session.state == "ready" and session.paused_from is None


def test_waiting_for_login_refuses_to_navigate( tmp_path: Path ) -> None:
    from cashy.models import CashySession
    agent = _kit( tmp_path ).agent()
    store = _kit( tmp_path ).sessions()
    store.save( CashySession( id="w", state="awaiting_user_login", bank="chase" ))
    reply = agent.turn( "click Statements", session_id="w" )
    assert reply.state == "awaiting_user_login" and "sign in" in reply.text.lower()


def test_asks_for_the_month_before_anything_else( tmp_path: Path ) -> None:
    from cashy.models import CashySession
    _kit( tmp_path ).sessions().save( CashySession( id="m", state="ready", bank="chase" ))
    reply = _kit( tmp_path ).agent().turn( "download my statement", session_id="m" )
    assert reply.state == "awaiting_user_input" and "Which month and year" in reply.text


# -- risk ------------------------------------------------------------------------

@pytest.mark.parametrize( "text, kind, href, asks", [
    ( "Transfer activity",   "link",   "/pay/activity", False ),
    ( "Pay & transfer",      "link",   "/pay",          False ),
    ( "Pay & transfer",      "link",   "javascript:go()", True ),
    ( "Pay & transfer",      "button", "",              True ),
    ( "Make a payment",      "button", "",              True ),
    ( "Send money",          "link",   "/send",         True ),
    ( "Confirm transfer",    "button", "",              True ),
    ( "Delete statement history", "button", "",         True ),
    ( "Statements",          "link",   "/documents",    False ),
])
def test_risk_asks_about_actions_not_destinations( tmp_path: Path, text: str, kind: str, href: str, asks: bool ) -> None:
    assert _kit( tmp_path ).risk().assess( _option( text, kind, href )).consequential is asks


# -- ranking, records, learning -----------------------------------------------

def test_ranker_prefers_the_exact_caption() -> None:
    from cashy.page.ranker import TokenOptionRanker
    ranked = TokenOptionRanker().rank([ _option( "Statement preferences", number=1 ),
                                        _option( "Statements", number=2 )], [ "statements" ])
    assert ranked[ 0 ].option.text == "Statements"


def test_transfer_hints_suggest_without_assuming( tmp_path: Path ) -> None:
    from cashy.finance.transfers import TextTransferRecords
    records = tmp_path / "t.txt"
    records.write_text( "Transfer: 01\nDate: 2025-09-28\nTo: gas at church\nFrom: River of Life 1, ending in 6285\n"
                        "Amount: $60.57\n\nTransfer: 02\nDate: 2025-09-01\nTo: water dept\nFrom: x, ending in 1111\n"
                        "Amount: $10.00\n" )
    [ hint ] = TextTransferRecords( records ).candidates( "Housing Gas Bill" )
    assert hint.payee == "gas at church" and hint.accounts == [ "•6285" ] and hint.score < 1.0


def test_learner_finds_the_month_by_words_only() -> None:
    from cashy.learning.learner import TrailWorkflowLearner
    from cashy.models import CashySession, CashyTask, NavigationStep
    from cashy.navigation.statements import CalendarStatementLocator
    from browser_workflows.templating.period import CalendarPeriodVocabulary
    session = CashySession( trail_start="https://b.example/home",
                            task=CashyTask( goal="statement_download", period=Period( year=2025, month=9 )),
                            trail=[ NavigationStep( action="click", text="Statements", css="#s", url_before="https://b.example/home",
                                                    url_after="https://b.example/docs" ),
                                    NavigationStep( action="click", text="Oops", css="#x", undone=True ),
                                    NavigationStep( action="click", text="September 2025", css="li:nth-child(2) a",
                                                    url_before="https://b.example/docs" )])
    steps = TrailWorkflowLearner( CalendarStatementLocator( CalendarPeriodVocabulary())).steps( session )
    assert [ s.action_type for s in steps ] == [ "navigate", "click", "click" ]
    assert [ c.strategy for c in steps[ 1 ].locators ] == [ "css", "text" ]
    assert [ c.strategy for c in steps[ 2 ].locators ] == [ "text" ]
    assert steps[ 1 ].wait_after[ 0 ].value == "/docs"


def test_a_new_version_never_replaces_the_old_one( tmp_path: Path ) -> None:
    from cashy.models import WorkflowVersion
    registry = _kit( tmp_path ).registry()
    one = registry.add( WorkflowVersion( bank="chase", goal="statements", version=1, playback="p1" ))
    registry.set_status( one.id, "verified", 7 )
    assert registry.next_version( "chase", "statements" ) == 2
    registry.add( WorkflowVersion( bank="chase", goal="statements", version=2, playback="p2" ))
    assert registry.latest( "chase", "statements" ).playback == "p1"            # v2 unproven
    assert [ v.version for v in registry.versions( "chase", "statements" )] == [ 2, 1 ] or \
           [ v.version for v in registry.versions( "chase", "statements" )] == [ 1, 2 ]


# -- the ADW catalog ------------------------------------------------------------

def test_operations_share_one_agent_and_refuse_bad_input( tmp_path: Path ) -> None:
    from cashy.kit import CashyKit
    from cashy.operations import cashy_operations
    ops = cashy_operations( None, None, factory=lambda port: CashyKit(
        port=port, db_path=tmp_path / "db.sqlite", data_dir=tmp_path / "c", transfers_file=tmp_path / "n", observers=[]))
    assert {"cashy_turn", "cashy_get_statement", "cashy_click", "cashy_list_workflows"} <= set( ops )
    assert not ops[ "cashy_get_statement" ].run({ "period": "someday" }).ok
    assert not ops[ "cashy_open_bank" ].run({ "bank": "Bank of Nowhere" }).ok
    assert "idle" in ops[ "cashy_status" ].run({}).line
    assert ops[ "cashy_list_workflows" ].run({}).line == "No learned banking workflows yet."


def test_open_bank_waits_for_the_bank_domain_and_never_trusts_a_lookalike() -> None:
    """2026-11-11, R46: Fifth Third's "Login Redirect" page read about:blank, and Cashy said the login page was ready."""
    from browser_workflows.errors import BrowserWorkflowError
    from cashy.actions.bank_actions import landed, on_hosts

    assert on_hosts( "https://secure.53.com/olb/login", [ "53.com" ])
    assert on_hosts( "https://53.com/", [ "53.com" ])
    assert not on_hosts( "http://secure.53.com/olb/login", [ "53.com" ])
    assert not on_hosts( "https://evil53.com/login", [ "53.com" ])
    assert not on_hosts( "https://53.com.example.net/", [ "53.com" ])
    assert not on_hosts( "about:blank", [ "53.com" ])

    class Redirecting:
        def __init__( self, urls: list[ str ]) -> None:
            self.urls = urls

        @property
        def current_url( self ) -> str:
            return self.urls.pop( 0 ) if len( self.urls ) > 1 else self.urls[ 0 ]

    slept: list[ float ] = []
    assert landed( Redirecting([ "about:blank", "about:blank", "https://secure.53.com/olb/login" ]), [ "53.com" ],
                   sleep=slept.append ) == "https://secure.53.com/olb/login"
    assert len( slept ) == 2
    try:
        landed( Redirecting([ "https://evil53.com/login?x=1" ]), [ "53.com" ], seconds=1.0, sleep=lambda _: None )
    except BrowserWorkflowError as exc:
        assert "evil53.com" in str( exc ) and "x=1" not in str( exc )
    else:
        raise AssertionError( "a lookalike domain was accepted" )


def test_fnbo_is_a_known_bank_on_its_own_domain() -> None:
    from cashy.actions.bank_actions import on_hosts
    from cashy.banks.profiles import ALL_BANKS

    fnbo = next( b for b in ALL_BANKS if b.key == "fnbo" )
    assert fnbo.login_url == "https://www.banking.fnbo.com/"
    assert on_hosts( fnbo.login_url, fnbo.hosts )
    assert not on_hosts( "https://fnbo.com.example.net/", fnbo.hosts )
    assert not on_hosts( "https://myfnbo.com/", fnbo.hosts )


def test_a_statement_named_by_its_closing_date_is_found_for_its_month() -> None:
    """2026-11-11, R46: FNBO lists "Statement Closing 01/02/2026", and Cashy saw no January 2026 statement."""
    from browser_workflows.templating.period import CalendarPeriodVocabulary
    from cashy.navigation.statements import CalendarStatementLocator

    words = CalendarStatementLocator( CalendarPeriodVocabulary()).words( Period( year=2026, month=1 ))
    assert words[ 0 ] == "January 2026"
    assert any( w in "Statement Closing 01/02/2026" for w in words )
    assert not any( w in "Statement Closing 02/02/2026" for w in words )
    assert not any( w in "Statement Closing 12/03/2025" for w in words )


def test_a_closing_date_list_ranks_only_the_statement_for_the_month() -> None:
    """2026-11-11, R46: "02/2026" matched the day of "11/02/2026", so Cashy asked which February statement."""
    from browser_workflows.templating.period import CalendarPeriodVocabulary
    from cashy.actions.statement_actions import WHOLE_PHRASE
    from cashy.navigation.statements import CalendarStatementLocator
    from cashy.page.ranker import TokenOptionRanker

    listed = [ "11/02/2026", "10/02/2026", "05/04/2026", "04/03/2026", "03/04/2026", "02/02/2026", "01/02/2026" ]
    options = [ _option( f"Statement Closing { d }", number=i ) for i, d in enumerate( listed, 1 )]
    words = CalendarStatementLocator( CalendarPeriodVocabulary()).words
    for month, closing in (( 2, "02/02/2026" ), ( 3, "03/04/2026" ), ( 4, "04/03/2026" )):
        ranked = [ r for r in TokenOptionRanker().rank( options, words( Period( year=2026, month=month )))
                   if r.score >= WHOLE_PHRASE ]
        assert [ r.option.text for r in ranked ] == [ f"Statement Closing { closing }" ]
    assert TokenOptionRanker().rank([ _option( "Statement 02/2026" )], [ "02/2026" ])[ 0 ].score >= WHOLE_PHRASE


def test_open_bank_adopts_a_tab_already_signed_in_and_never_loads_the_login_page_over_it() -> None:
    """2026-11-27, R46: EG signed in to Fifth Third by hand in the everyday Chrome; reloading the login page
    over that tab could have signed him out."""
    from types import SimpleNamespace
    from cashy.actions.bank_actions import OpenBankAction
    from cashy.banks.profiles import ALL_BANKS
    from cashy.models import CashySession, Intent

    fifth = next( b for b in ALL_BANKS if "53.com" in b.hosts )

    class Browser:
        target_id = "T1"
        def __init__( self, url: str ) -> None:
            self.current_url, self.visited = url, []
        def navigate( self, url: str ) -> None:
            self.visited.append( url )
        def open_tab( self, url: str ) -> None:
            self.visited.append( url )

    def run( url: str, signed_in: bool ):
        browser = Browser( url )
        said: list[ str ] = []
        turn = SimpleNamespace(
            session=CashySession(), said=said, state=[], halted=False,
            services=SimpleNamespace( banks=SimpleNamespace( by_key=lambda k: fifth if k == fifth.key else None ),
                                      workflows=SimpleNamespace( resolve=lambda *a: None )),
            browser=lambda: browser, read_page=lambda: SimpleNamespace( signed_in=signed_in ),
            say=said.append, event=lambda *a: None, handle=lambda *a: None )
        turn.move = turn.state.append
        try:
            OpenBankAction().run( Intent( kind="open_bank", bank=fifth.key, text="open fifth third" ), turn )
        except Exception:
            pass                                    # the login-page path waits for a landing we don't fake here
        return browser, turn

    browser, turn = run( "https://secure.53.com/olb/accounts", True )
    assert browser.visited == [] and turn.state == [ "ready" ] and turn.session.target_id == "T1"
    browser, _ = run( "https://secure.53.com/olb/login", False )
    assert browser.visited == [ fifth.login_url ]
    browser, _ = run( "https://evil53.com/olb/accounts", True )
    assert browser.visited == [ fifth.login_url ]


def test_connection_opens_a_blank_tab_when_chrome_has_no_web_page():
    from browser_session.models import DebugEndpoint
    from browser_workflows.errors import BrowserWorkflowError
    from cashy.connection import BLANK_PAGE, PinnedTabConnection

    class Provider:
        opened = False

        def attach( self, endpoint ):
            if not Provider.opened:
                raise BrowserWorkflowError( "the debug Chrome at x has no open web page" )
            return type( "B", (), { "target_id": "T1" })()

    class Opener:
        def open_page( self, endpoint, url ):
            assert url == BLANK_PAGE
            Provider.opened = True

    connection = PinnedTabConnection( DebugEndpoint( port=1 ), Opener())
    connection.use( Provider())
    assert connection.attach( "", [] ).target_id == "T1"


def test_connection_opens_a_blank_tab_when_no_tab_answers():
    """BATI, 2026-12-08: every tab tried was frozen; a fresh tab is somewhere she can work."""
    from browser_session.models import DebugEndpoint
    from browser_workflows.errors import BrowserWorkflowError
    from cashy.connection import PinnedTabConnection
    from cdp_browser.provider import NO_TAB_ANSWERS

    opened = []

    class Provider:
        def attach( self, endpoint ):
            if not opened:
                raise BrowserWorkflowError( f"the debug Chrome at x { NO_TAB_ANSWERS } (3 tried)" )
            return type( "B", (), { "target_id": "T2" })()

    class Opener:
        def open_page( self, endpoint, url ):
            opened.append( url )

    connection = PinnedTabConnection( DebugEndpoint( port=1 ), Opener())
    connection.use( Provider())
    assert connection.attach( "", [] ).target_id == "T2" and opened == [ "about:blank" ]
