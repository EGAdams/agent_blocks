"""The audit's seams. Nothing here can write to a machine or the Gateway."""
from __future__ import annotations

from typing import Protocol

from .models import MachineFacts, RequestFinding


class IMachineProbe( Protocol ):
    def look( self, machine: str ) -> MachineFacts: ...


class IRequestSource( Protocol ):
    def open_requests( self ) -> list[ dict ]: ...


class IReportWriter( Protocol ):
    def write( self, machines: list[ MachineFacts ], requests: list[ RequestFinding ]) -> str: ...
