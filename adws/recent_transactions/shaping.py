"""Cashy's rows -> the debits of a statement, in the JSON Mazda's store tool reads.

Debits only (EG, 2026-12-01). A row is kept only if it is a posted debit with a date and an amount; every
other row is named in `skipped` with the reason, never dropped silently."""
from __future__ import annotations

import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from .models import CashyRead, CashyRow, ShapedStatement, SkippedRow

DATE_FORMATS = ( "%b %d, %Y", "%B %d, %Y", "%m/%d/%Y", "%Y-%m-%d" )


def parse_date( text: str | None ) -> date | None:
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime( ( text or "" ).strip(), fmt ).date()
        except ValueError:
            continue
    return None


def parse_amount( text: str | None ) -> Decimal | None:
    cleaned = re.sub( r"[,$\s+-]", "", text or "" )
    try:
        value = Decimal( cleaned )
    except InvalidOperation:
        return None
    return value if value.is_finite() and value > 0 else None


class DebitStatementShaper:
    def shape( self, read: CashyRead ) -> ShapedStatement:
        kept: list[ tuple[ date, dict ]] = []
        skipped: list[ SkippedRow ] = []
        for row in read.rows:
            reason = self._why_not( row )
            when, amount = parse_date( row.date ), parse_amount( row.amount )
            if reason or when is None or amount is None:
                skipped.append( SkippedRow( description=row.description or "(no description)",
                                            reason=reason or "date or amount unreadable" ))
                continue
            kept.append(( when, { "date": when.isoformat(), "description": " ".join( ( row.description or "" ).split()),
                                  "amount": -float( amount ) }))
        kept.sort( key=lambda pair: pair[ 0 ])
        return ShapedStatement( bank_name=read.bank, account_last4=read.last4,
                                first_date=kept[ 0 ][ 0 ].isoformat() if kept else "",
                                last_date=kept[ -1 ][ 0 ].isoformat() if kept else "",
                                transactions=[ t for _, t in kept ], skipped=skipped )

    @staticmethod
    def _why_not( row: CashyRow ) -> str:
        if row.direction == "credit":
            return "credit: only debits are stored"
        if row.direction != "debit":
            return "the page did not say debit or credit"
        if row.status == "pending" or not row.date:
            return "pending, no posted date yet"
        return ""
