"""The values that cross the steps of the Recent Transactions run. Pure data."""
from __future__ import annotations

from pydantic import BaseModel, Field


class CashyRow( BaseModel ):
    date:        str | None = None
    description: str | None = None
    amount:      str | None = None
    direction:   str = "unknown"
    status:      str = "unknown"


class CashyRead( BaseModel ):
    """What `adw_cashy_recent_transactions.py --json-out` left behind, narrowed to what this run uses."""
    ok:       bool
    last4:    str = ""
    bank:     str = ""
    rows:     list[ CashyRow ] = Field( default_factory=list )
    problem:  str = ""
    #: the picture Cashy kept of the bank's page right after sign-in, on this machine ("" when none)
    screenshot: str = ""


class SkippedRow( BaseModel ):
    description: str
    reason:      str


class ShapedStatement( BaseModel ):
    """The debits of one read, in the statement JSON `store_statement_transactions.py` consumes."""
    bank_name:     str
    account_last4: str
    first_date:    str = ""
    last_date:     str = ""
    transactions:  list[ dict ] = Field( default_factory=list )
    skipped:       list[ SkippedRow ] = Field( default_factory=list )

    def parse_dict( self ) -> dict:
        return { "ok": True, "bank_name": self.bank_name, "account_number": self.account_last4,
                 "statement_period": { "start": self.first_date, "end": self.last_date },
                 "transactions": self.transactions }


class OrgDecision( BaseModel ):
    org_id: int
    known:  bool
    reason: str


class StoreWarning( BaseModel ):
    """Something stored that a person should look at: Mazda stored the row, but it looks like another one."""
    expense_id:          int
    related_expense_ids: list[ int ] = Field( default_factory=list )
    message:             str


class StoreOutcome( BaseModel ):
    ran:         bool
    dry_run:     bool = True
    ok:          bool = False
    parsed:      int = 0
    stored:      int = 0
    duplicates:  int = 0
    uncategorized: int = 0
    failed:      int = 0
    expense_ids: list[ int ] = Field( default_factory=list )
    duplicate_expense_ids: list[ int ] = Field( default_factory=list )
    problems:    list[ str ] = Field( default_factory=list )
    warnings:    list[ StoreWarning ] = Field( default_factory=list )
    error:       str = ""
