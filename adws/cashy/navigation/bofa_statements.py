"""Navigate from Bank of America's accounts overview to a dated statement download."""
from __future__ import annotations

import calendar
import re
from typing import TYPE_CHECKING
from urllib.parse import urljoin, urlsplit

from browser_workflows.models import Period

from ..actions.account_actions import _wait, ensure_accounts_page
from ..models import PageOption
from ..page.accounts import bofa_account_link

if TYPE_CHECKING:
    from ..turn import Turn

HOST = "secure.bankofamerica.com"
DOCUMENTS = "/mycomm-acc-stmts-docs/"
YEAR = 'select[aria-label="year"]'
SAFE_ID = re.compile( r"[A-Za-z][A-Za-z0-9_-]*" )


def _documents( url: str ) -> bool:
    parsed = urlsplit( url )
    return parsed.scheme == "https" and parsed.hostname == HOST and parsed.path.rstrip( "/" ) == DOCUMENTS.rstrip( "/" )


def _account_documents( turn: "Turn" ) -> str | None:
    overview = ensure_accounts_page( turn )
    if overview is None:
        return None
    accounts = [ account for account in turn.services.account_reader.accounts( overview.options )
                 if bofa_account_link( account.option ) ]
    wanted = turn.session.task.account
    account = ( accounts[ 0 ] if not wanted and len( accounts ) == 1 else
                turn.services.account_chooser.choose( accounts, wanted ).account )
    if account is None:
        turn.fail( "Cashy needs one Bank of America account. Specify its name or last four digits." )
        return None

    turn.session.task.account = account.last4
    turn.say( f"Opening { account.masked }." )
    if not turn.services.clicker.press( turn, account.option ):
        return None

    def documents_link():
        page = turn.read_page()
        if urlsplit( page.url ).hostname != HOST or urlsplit( page.url ).path == "/accounts-home/":
            return None
        links = [ option for option in page.options if option.kind == "link"
                  and option.text.casefold() == "statements & documents"
                  and _documents( urljoin( page.url, option.href )) ]
        return links[ 0 ] if len( links ) == 1 else None

    link = _wait( turn, documents_link )
    if link is None:
        turn.fail( f"I couldn't find Statements & Documents after opening { account.masked }." )
        return None
    if not turn.services.clicker.press( turn, link ):
        return None
    return account.last4


def _statement_controls( turn: "Turn", period: Period ) -> str | None:
    browser = turn.browser()
    def controls():
        if not _documents( browser.current_url ):
            return None
        years = [ element for element in browser.find( YEAR ) if element.is_displayed() ]
        sections = [ element for element in browser.find( "button[aria-controls][aria-expanded]" )
                     if element.is_displayed() and element.text.casefold() == "statements" ]
        return ( years[ 0 ], sections[ 0 ] ) if len( years ) == len( sections ) == 1 else None

    found = _wait( turn, controls )
    if found is None:
        turn.fail( "I couldn't find the year filter and Statements section on the bank's documents page." )
        return None
    year_filter, section = found
    year = str( period.year )
    selected = browser.find( f"{ YEAR } option:checked" )
    if len( selected ) != 1 or selected[ 0 ].get_attribute( "value" ) != year:
        turn.event( "navigating", f"selecting statement year { year }" )
        browser.select_option( year_filter, year )
        found = _wait( turn, controls )
        if found is None:
            turn.fail( f"I couldn't reopen the Statements controls for { year }." )
            return None
        _, section = found
    panel_id = section.get_attribute( "aria-controls" ) or ""
    if not SAFE_ID.fullmatch( panel_id ):
        turn.fail( "I couldn't identify the bank's Statements section." )
        return None
    if not _open_panel( turn, section, panel_id ):
        turn.fail( "The bank's Statements section did not open." )
        return None
    return panel_id


def _open_panel( turn: "Turn", section, panel_id: str, attempts: int = 3 ) -> bool:
    """Open the Statements accordion and wait until its cards are really on screen.

    The bank's accordion finishes opening on animation frames, which a background tab never runs: the button's
    ``aria-expanded`` flips to "true" while the panel body stays ``hidden`` (execution 35, 2026-12-14). So the tab
    comes forward first, and success is the panel body being displayed, not what ``aria-expanded`` says. A click
    that leaves it closed is a toggle that must be pressed again, so each attempt is one click and a look.
    """
    browser = turn.browser()
    body = f"#{ panel_id } > .panel-content"
    shown = lambda: any( element.is_displayed() for element in browser.find( body ))
    browser.bring_to_front()
    for _ in range( attempts ):
        if shown():
            return True
        turn.event( "navigating", "opening the Statements section" )
        section.click()  # the verified read-only accordion on the bank's documents page
        if _wait( turn, shown, 3.0 ):
            return True
    return shown()


def statement_download( turn: "Turn", period: Period ) -> PageOption | None:
    account = _account_documents( turn )
    if account is None:
        return None
    panel_id = _statement_controls( turn, period )
    if panel_id is None:
        return None
    browser = turn.browser()
    month = calendar.month_name[ period.month ]
    date = re.compile( rf"{ calendar.month_abbr[ period.month ] }\s+\d{{1,2}},\s+{ period.year }", re.IGNORECASE )
    caption = re.compile( rf"Download PDF for { month } Statement for .+ - { account }", re.IGNORECASE )

    def matching_download():
        if not _documents( browser.current_url ):
            return None
        cards = f"#{ panel_id } .block-grid > .card"
        links = []
        for number, card in enumerate( browser.find( cards ), 1 ):
            if not card.is_displayed():
                continue
            card_css = f"{ cards }:nth-child({ number } of .card)"
            dates = browser.find( f"{ card_css } .availableTillDate" )
            if len( dates ) != 1 or not date.fullmatch( " ".join( dates[ 0 ].text.split())):
                continue
            link_css = f"{ card_css } a.download-pdf-link"
            elements = browser.find( link_css )
            if len( elements ) != 1 or not elements[ 0 ].is_displayed():
                continue
            element = elements[ 0 ]
            title = " ".join( element.text.split())
            if caption.fullmatch( title ):
                links.append(( card_css, PageOption( number=1, kind="link", tag="a", text=title,
                                                     css=link_css, href=element.get_attribute( "href" ) or "" )))
        return links[ 0 ] if len( links ) == 1 else None

    found = _wait( turn, matching_download )
    if found is None:
        turn.fail( f"I couldn't verify one download for { month } { period.year } on account ending { account }." )
        return None
    card_css, option = found
    browser.bring_to_front()
    open_card = f"{ card_css }.show-overlay"
    if not browser.find( open_card ):
        front = PageOption( number=1, kind="other", tag="div", text=f"{ month } statement card",
                            css=f"{ card_css } .front" )
        if not turn.services.clicker.press( turn, front ):
            return None
        if not _wait( turn, lambda: browser.find( open_card )):
            turn.fail( "The bank did not open the verified statement card." )
            return None
    return option
