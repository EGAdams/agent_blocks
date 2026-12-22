"""ResultFileSummary: the value-free part of an ADW's result file.

The intake writes its whole result (merchant, amount, dates) into the run's own
folder. n8n and the supervisor get only what is here: the outcome, the kind of
document, and counts.
"""
from __future__ import annotations

import json
from pathlib import Path

from .models import FiledWhere, ProposalSummary, RunSummary

NOT_ACCEPTED = ( "failed", "halted", "rolled_back" )
WAITING_ON_A_PERSON = ( "awaiting_vendor_review", "needs_human_review" )


class ResultFileSummary:
    """Implements IResultReader."""

    def read( self, path: Path ) -> RunSummary | None:
        try:
            raw = json.loads( path.read_text())
        except ( OSError, ValueError ):
            return None
        if not isinstance( raw, dict ) or not isinstance( raw.get( "outcome" ), str ):
            return None
        outcome = raw[ "outcome" ]
        try:
            return RunSummary(
                accepted=outcome not in NOT_ACCEPTED,
                outcome=outcome,
                doc_kind=str( raw.get( "doc_kind" ) or "" ),
                judgment_calls=int( raw.get( "judgment_calls" ) or 0 ),
                stored_count=len( raw.get( "expense_ids" ) or []),
                matched_count=len( raw.get( "duplicate_expense_ids" ) or []),
                review_pending=bool( raw.get( "review_id" )) or outcome in WAITING_ON_A_PERSON,
                problem_count=len( raw.get( "problems" ) or []),
                replayed=bool( raw.get( "replayed" )),
                improvement=raw.get( "improvement" ),
                filed=FiledWhere.model_validate( raw[ "filed" ]) if isinstance( raw.get( "filed" ), dict ) else None,
                proposal=ProposalSummary.model_validate( raw[ "proposal" ]) if isinstance( raw.get( "proposal" ), dict ) else None)
        except ( TypeError, ValueError ):   # pydantic's ValidationError is a ValueError
            return None
