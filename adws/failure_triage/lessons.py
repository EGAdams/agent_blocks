"""Turn a cluster into an operational lesson, and keep the shared lesson store up to date. Pure apart from the
injected store: the clock is a parameter, and nothing here imports lancedb (that is `lessons_store.py`).

A lesson says what failed, where, why, what was done about it and what proved it worked, and what to do before a
similar task. It is rewritten only when it changed, so a quiet pass writes nothing.

    open       failures seen; no fix recorded and no later success
    corrected  a fix was recorded (adw_failure_triage_fix.py), not yet proven
    verified   the same agent and operation then succeeded for the same caller, or the cluster stayed quiet
               after its fix until it closed
"""
from __future__ import annotations

import re
from datetime import datetime

from .interfaces import ILessonStore, ISecretCheck
from .models import Cluster, Failure, OperationalLesson, OwnerRule

KEEP_TASKS = 10
SHAPE      = re.compile( r"e\.g\. (\{.*?\})(?:;|$)" )
SHAPE_KINDS = { "prompt_contract", "task_rejected" }
TEXT_FIELDS = ( "context", "error", "root_cause", "corrective_action", "verified_outcome", "lesson" )


def _unique( values: list[ str ]) -> list[ str ]:
    return [ v for v in dict.fromkeys( values ) if v ]


def build_lesson( cluster: Cluster, failures: list[ Failure ], rule: OwnerRule | None, previous: OperationalLesson | None,
                  now: datetime ) -> OperationalLesson:
    failures = sorted( failures, key=lambda f: f.failed_at )
    newest    = failures[ -1 ] if failures else None
    kinds     = _unique([ f.kind or "post_office_failure" for f in failures ])
    machines  = _unique([ f.machine or ( "SQMC post office" if f.source == "post-office" else "" ) for f in failures ])
    clients   = _unique([ f.sender for f in failures ])
    operation = newest.task_type if newest else ( previous.operation if previous else "" )
    shape     = next(( m.group( 1 ) for f in reversed( failures ) for m in [ SHAPE.search( f.error )] if m ), "" )
    by_shape  = any( k in SHAPE_KINDS for k in kinds ) or rule is not None and rule.name.startswith( "caller: prompt" )

    if by_shape:
        root = ( f"The request was not in the shape the { cluster.agent } agent reads: it takes one JSON object with "
                 f"a key naming the operation, not natural language." )
        lesson = ( f"Before sending { cluster.agent } a task, write the prompt as one JSON object"
                   + ( f", e.g. { shape }" if shape else "" ) + "; the gateway refuses anything else before it is queued, "
                   "so nothing runs and the corrected prompt may be sent once with the same idempotency_key." )
    else:
        root   = f"{ rule.name }: { rule.advice }" if rule and rule.advice else ( rule.name if rule else "not yet known" )
        lesson = ( rule.advice if rule and rule.advice else
                   f"Read { cluster.agent }'s lessons before sending it this kind of task; a person or the owner "
                   f"({ cluster.owner or 'unassigned' }) has not yet named the cause." )

    action = ""
    if cluster.fix:
        action = f"Fix recorded { cluster.fixed_at:%Y-%m-%d }: { cluster.fix }" if cluster.fixed_at else cluster.fix
        lesson += f" Fixed by: { cluster.fix }"
    elif newest and newest.action:
        action = newest.action
    elif cluster.routed_task:
        action = f"Sent to { cluster.owner } for a plan or a diagnosis (post-office task { cluster.routed_task })."

    state, outcome, verified_at = ( "corrected" if cluster.fix else "open" ), "", None
    if newest and newest.resolved_task:
        state, verified_at = "verified", newest.resolved_at
        outcome = ( f"A later { cluster.agent } { operation } task from { newest.sender or 'the same caller' } succeeded "
                    f"(task { newest.resolved_task }"
                    + ( f", { newest.resolved_at:%Y-%m-%d %H:%M} UTC)" if newest.resolved_at else ")" ) + "." )
    elif cluster.fix and cluster.state == "closed" and cluster.closed_at:
        state, verified_at = "verified", cluster.closed_at
        outcome = f"No recurrence after the fix; the cluster closed quiet on { cluster.closed_at:%Y-%m-%d }."
    elif previous and previous.state == "verified" and previous.verified_at and cluster.last_seen <= previous.verified_at:
        state, verified_at, outcome = "verified", previous.verified_at, previous.verified_outcome

    if not failures and previous is not None:
        # aged out of every source window: keep what was learned, move only the outcome on
        kept = previous.lesson
        if cluster.fix and "Fixed by:" not in kept:
            kept += f" Fixed by: { cluster.fix }"
        return previous.model_copy( update={
            "task_ids": cluster.task_ids[ -KEEP_TASKS: ], "count": cluster.count, "last_seen": cluster.last_seen,
            "corrective_action": action or previous.corrective_action, "verified_outcome": outcome,
            "verified_at": verified_at, "state": state, "lesson": kept, "updated_at": now })

    where = ", ".join( machines ) or "an unrecorded machine"
    context = ( f"{ cluster.agent }{ ' ' + operation if operation else '' } task(s)"
                + ( f" from { ', '.join( clients[ :4 ])}" if clients else "" ) + f" on { where }"
                + ( f" ({ ', '.join( kinds )})" if kinds else "" ) )
    return OperationalLesson(
        id=cluster.id, agent=cluster.agent, operation=operation, kinds=kinds or ( previous.kinds if previous else []),
        machines=machines or ( previous.machines if previous else []), clients=clients or ( previous.clients if previous else []),
        task_ids=cluster.task_ids[ -KEEP_TASKS: ], count=cluster.count, first_seen=cluster.first_seen,
        last_seen=cluster.last_seen, context=context, error=cluster.sample_error[ :600 ], root_cause=root,
        corrective_action=action, verified_outcome=outcome, verified_at=verified_at, lesson=lesson, state=state,
        updated_at=now )


def scrub( lesson: OperationalLesson, secrets: ISecretCheck ) -> OperationalLesson:
    """A field that looks like it holds a credential is replaced, never stored."""
    changes: dict[ str, str ] = {}
    for name in TEXT_FIELDS:
        hits = secrets.found( getattr( lesson, name ))
        if hits:
            changes[ name ] = f"(withheld: it looked like it held { ', '.join( hits )})"
    return lesson.model_copy( update=changes ) if changes else lesson


class LessonKeeper:
    """Writes one lesson per cluster that has failures in this pass, only when it changed."""

    def __init__( self, store: ILessonStore, secrets: ISecretCheck ) -> None:
        self._store, self._secrets = store, secrets

    def learn( self, clusters: dict[ str, Cluster ], grouped: dict[ str, list[ Failure ]],
               rule_for: dict[ str, OwnerRule | None ], now: datetime, dry_run: bool = False ) -> list[ str ]:
        written: list[ str ] = []
        for cid, cluster in clusters.items():
            failures = grouped.get( cid, [])
            previous = self._store.get( cid )
            if not failures and previous is None:
                continue                     # older than every source window and never learned: leave it
            lesson = scrub( build_lesson( cluster, failures, rule_for.get( cid ), previous, now ), self._secrets )
            if lesson.same_as( previous ):
                continue
            if not dry_run:
                self._store.put( lesson )
            written.append( cid )
        return written
