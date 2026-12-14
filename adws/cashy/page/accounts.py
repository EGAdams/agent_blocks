"""TileAccountReader and NamedAccountChooser: which accounts a page lists, and which one some words mean.

An account is a tile whose caption is a name followed by the bank's own masked number ("53 Essential Checking
x5938 ... Available"). The tile comes from the options `DomPageReader` already read, so its css is the one the
clicker re-finds. A tile whose name is an action ("Pay bills x1234") is never offered: choosing an account must
not be able to press something that moves money.
"""
from __future__ import annotations

import re
from urllib.parse import parse_qs, urlsplit

from ..models import AccountChoice, BankAccount, PageOption
from .ranker import tokens

_TILE   = re.compile( r"^(?P<name>.+?)\s+(?:x{1,}|\*{1,}|•{1,}|\.{3})(?P<last4>\d{4})\b", re.IGNORECASE )
_BOFA_TILE = re.compile( r"^(?P<name>.+?)\s+-\s+(?P<last4>\d{4})$" )
_LAST4  = re.compile( r"(?<!\d)(\d{4})(?!\d)" )
#: Words that make a caption something to do, not somewhere to look. Never an account.
ACTION_WORDS = frozenset({ "pay", "payment", "payments", "transfer", "send", "zelle", "deposit", "withdraw", "wire",
                           "apply", "open", "close", "cancel", "delete", "remove", "submit", "confirm", "authorize" })
#: Words that only make a request sound natural.
FILLER = frozenset({ "account", "accounts", "ending", "in", "number", "with", "last", "four", "digits", "my", "the",
                     "select", "choose", "open", "x" })


def bofa_account_link( option: PageOption ) -> bool:
    if option.kind != "link":
        return False
    link = urlsplit( option.href )
    return ( not link.netloc and not link.scheme or
             link.scheme == "https" and link.hostname == "secure.bankofamerica.com" ) \
        and link.path == "/myaccounts/brain/redirect.go" \
        and parse_qs( link.query ).get( "target" ) == [ "acctDetails" ]


class TileAccountReader:
    def accounts( self, options: list[ PageOption ]) -> list[ BankAccount ]:
        found: list[ BankAccount ] = []
        seen:  set[ tuple[ str, str ]] = set()
        for option in options:
            if option.kind not in ( "link", "button", "other" ):
                continue
            text = " ".join( option.text.split())
            match = _BOFA_TILE.fullmatch( text ) if bofa_account_link( option ) else _TILE.match( text )
            if match is None:
                continue
            name = match.group( "name" ).strip()
            if tokens( name ) & ACTION_WORDS:
                continue
            key = ( name.casefold(), match.group( "last4" ))
            if key in seen:
                continue
            seen.add( key )
            found.append( BankAccount( option=option, name=name, last4=match.group( "last4" )))
        return found


class NamedAccountChooser:
    def choose( self, accounts: list[ BankAccount ], words: str ) -> AccountChoice:
        said  = words.strip()
        if not said:
            return AccountChoice( candidates=accounts, why="say which account: its name or its last four digits" )
        digits = _LAST4.findall( said )
        name   = tokens( _LAST4.sub( " ", said )) - FILLER
        pool   = accounts
        if digits:
            pool = [ a for a in pool if a.last4 in digits ]
        if name:
            pool = [ a for a in pool if name <= tokens( a.name )]
        if len( pool ) == 1:
            return AccountChoice( account=pool[ 0 ], candidates=pool )
        if not pool:
            return AccountChoice( candidates=[], why=f"no account here matches '{ said }'" )
        return AccountChoice( candidates=pool, why=f"{ len( pool )} accounts match '{ said }'; say the name as well as the digits" )
