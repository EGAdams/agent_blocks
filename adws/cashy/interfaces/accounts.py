"""Accounts and their activity: reading the tiles, choosing one by words, reading the rows."""
from __future__ import annotations

from typing import Protocol

from ..models import AccountChoice, BankAccount, PageOption, TransactionPage
from .browser import ICashyBrowser


class IAccountReader( Protocol ):
    """The accounts a page lists, from the options already read off it."""

    def accounts( self, options: list[ PageOption ]) -> list[ BankAccount ]: ...


class IAccountChooser( Protocol ):
    """Which of those accounts a person's words mean -- by name or by last four digits, never by guessing."""

    def choose( self, accounts: list[ BankAccount ], words: str ) -> AccountChoice: ...


class ITransactionReader( Protocol ):
    """The rows of the account activity page in front of the browser. Reads; never clicks, never types."""

    def read( self, browser: ICashyBrowser ) -> TransactionPage: ...
