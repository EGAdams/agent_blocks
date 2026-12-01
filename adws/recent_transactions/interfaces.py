"""Interfaces for the Recent Transactions steps. I-prefixed Protocols, no implementation."""
from __future__ import annotations

from pathlib import Path
from typing import Protocol

from .models import CashyRead, OrgDecision, ShapedStatement, StoreOutcome


class IReadSource( Protocol ):
    def read( self ) -> CashyRead: ...


class IStatementShaper( Protocol ):
    def shape( self, read: CashyRead ) -> ShapedStatement: ...


class IOrgDirectory( Protocol ):
    def org_for( self, last4: str ) -> OrgDecision: ...


class IStatementStore( Protocol ):
    def store( self, statement: ShapedStatement, evidence: Path, org: OrgDecision, apply: bool,
               companions: list[ Path ] | None = None ) -> StoreOutcome:
        """`companions` (the sign-in picture) are filed beside the archived read, under its name."""
        ...


class IPagePublisher( Protocol ):
    def publish( self, html: str, name: str ) -> str: ...


class IStoredLedger(Protocol):
    def record( self, ids: list[ int ], org_id: int, run: str, warnings: dict[ int, str ] | None = None ) -> int: ...
