"""DomTransactionReader: the rows of an account's activity page, exactly as the page prints them.

The browser is asked for one thing -- the markup of the page's transaction list -- and the rows are read out of it
here, in Python, so the same reading runs offline against a saved page. Nothing on the page is clicked, and a field
the page does not show stays None: no sign is guessed, no status invented, no balance computed.

Shape read (Fifth Third's activity list): an `li.transaction-list__transaction` is either a date header (an `h4`
holding the day and that day's closing balance) or a row (`data-block__date`, `data-block__description`, and
`data-block__secondary`, the amount, whose class says whether it is a credit). A row under a dated header is one
the bank has posted; a row or section that says "pending" is pending; an "*** BEGINNING BALANCE ***" line is not a
transaction and is left out.
"""
from __future__ import annotations

import re
from html.parser import HTMLParser

from ..interfaces.browser import ICashyBrowser
from ..models import Transaction, TransactionPage

#: One expression, run in the page: the list's markup and whether a "More" control sits under it.
LIST_SCRIPT = r"""(function(){
  var ul = document.querySelector('ul.transaction-list');
  if (!ul) { return { html: '', more: false }; }
  var scope = ul.parentElement, more = false;
  var buttons = scope ? scope.querySelectorAll('button, a') : [];
  for (var i = 0; i < buttons.length; i++) {
    if (!ul.contains(buttons[i]) && /^(more|load more|show more|view more|next)$/i.test((buttons[i].innerText || '').trim())
        && !buttons[i].disabled) { more = true; }
  }
  return { html: ul.outerHTML, more: more };
})()"""

_MONEY = re.compile( r"^\s*(-|\+)?\s*(-|\+)?\s*\$\s*[\d,]+(?:\.\d{1,2})?\s*(-|\+)?\s*$" )
_BEGINNING = re.compile( r"\*{2,}.*balance.*\*{2,}", re.IGNORECASE )


class _ListParser( HTMLParser ):
    """Walks the list once, collecting each `li` as the text of the classed spans inside it."""

    WANTED = ( "data-block__date", "data-block__description", "data-block__secondary", "row-title",
               "has-secondary__primary", "has-secondary__secondary" )

    def __init__( self ) -> None:
        super().__init__( convert_charrefs=True )
        self.items: list[ dict[ str, str ]] = []
        self._depth_li = 0
        self._open: list[ tuple[ str, str ]] = []             # ( tag, field ) for spans being read
        self._current: dict[ str, str ] | None = None

    def handle_starttag( self, tag: str, attrs: list[ tuple[ str, str | None ]]) -> None:
        classes = ( dict( attrs ).get( "class" ) or "" ).split()
        if tag == "li" and "transaction-list__transaction" in classes:
            self._current = { "all": "" }
            self.items.append( self._current )
            self._depth_li += 1
            return
        if self._current is None:
            return
        field = next(( w for w in self.WANTED if w in classes ), "")
        if field == "data-block__secondary" or any( c in classes for c in ( "txt-negative", "txt-positive" )):
            self._current.setdefault( "tone", "" )
            if "txt-negative" in classes:
                self._current[ "tone" ] = "negative"
            elif "txt-positive" in classes:
                self._current[ "tone" ] = "positive"
        if tag == "span" or field:
            self._open.append(( tag, field ))

    def handle_endtag( self, tag: str ) -> None:
        if tag == "li" and self._current is not None and self._depth_li:
            self._depth_li -= 1
            if not self._depth_li:
                self._current = None
            return
        if self._open and self._open[ -1 ][ 0 ] == tag:
            self._open.pop()

    def handle_data( self, data: str ) -> None:
        if self._current is None:
            return
        text = " ".join( data.split())
        if not text:
            return
        self._current[ "all" ] = ( self._current[ "all" ] + " " + text ).strip()
        for _, field in reversed( self._open ):
            if field:
                self._current[ field ] = ( self._current.get( field, "" ) + " " + text ).strip()
                break


def rows_from_html( html: str, more: bool = False ) -> TransactionPage:
    """The transactions in a list's markup, newest first as the page lists them."""
    parser = _ListParser()
    parser.feed( html )
    parser.close()
    rows: list[ Transaction ] = []
    day, day_balance, pending_section = None, None, False
    for item in parser.items:
        if "row-title" in item or "has-secondary__primary" in item:             # a date header
            day = item.get( "has-secondary__primary" ) or item.get( "row-title" )
            day_balance = item.get( "has-secondary__secondary" )
            pending_section = bool( re.search( r"pending", item[ "all" ], re.IGNORECASE ))
            continue
        description, amount = item.get( "data-block__description" ), item.get( "data-block__secondary" )
        date = item.get( "data-block__date" )
        if not ( description or amount ) or _BEGINNING.search( item[ "all" ]):
            continue
        shown = _unsigned( amount ) if amount and _MONEY.match( amount ) else None
        direction = "unknown"
        if shown:
            negative = amount.strip().startswith( "-" ) or amount.strip().endswith( "-" ) or item.get( "tone" ) == "negative"
            positive = item.get( "tone" ) == "positive" or amount.strip().startswith( "+" )
            direction = "debit" if negative else "credit" if positive else "unknown"
        pending = pending_section or bool( re.search( r"\bpending\b", item[ "all" ], re.IGNORECASE ))
        status = "pending" if pending else "posted" if day else "unknown"
        rows.append( Transaction( date=date or None, description=description or None, amount=shown, direction=direction,
                                  status=status, balance=None,
                                  day_balance=day_balance if day_balance and _MONEY.match( day_balance ) else None ))
    return TransactionPage( transactions=rows, more=more, ready=bool( parser.items ))


def _unsigned( amount: str ) -> str:
    return "$" + amount.replace( "$", "" ).replace( "-", "" ).replace( "+", "" ).strip()


class DomTransactionReader:
    def read( self, browser: ICashyBrowser ) -> TransactionPage:
        found = browser._evaluate( LIST_SCRIPT )
        if not isinstance( found, dict ) or not found.get( "html" ):
            return TransactionPage()
        return rows_from_html( str( found[ "html" ]), bool( found.get( "more" )))
