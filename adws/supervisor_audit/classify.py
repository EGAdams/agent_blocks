"""Pure: one Gateway request view in, what is really happening to it out."""
from __future__ import annotations

from .models import RequestFinding

ACTIVE = ( "queued", "running" )


def classify( view: dict ) -> RequestFinding:
    tasks = [ t for t in view.get( "child_tasks", []) if not t.get( "status_check" )]
    active = [ t for t in tasks if t[ "state" ] in ACTIVE ]
    deliverables = view.get( "deliverables", [])
    waiting = [ d for d in deliverables if d[ "status" ] == "submitted" ]
    failed = [ d for d in deliverables if d[ "status" ] in ( "failed", "unconfirmed" )]
    client = view.get( "client", "" )
    if active:
        actual = "executing"
        owner = f"{ active[ -1 ][ 'agent' ] } worker"
        action = f"wait for task { active[ -1 ][ 'task_id' ] }"
    elif view.get( "blocked_on" ):
        actual = "blocked"
        owner = view.get( "blocked_owner" ) or client
        action = f"clear: { view[ 'blocked_on' ] }"
    elif failed:
        actual, owner = "step_failed", client
        action = f"read the failure and decide: { failed[ 0 ][ 'why' ] }"
    elif waiting:
        actual, owner = "awaiting_read", client
        action = waiting[ 0 ][ "why" ]
    elif not tasks:
        actual, owner = "never_started", client
        action = "submit the first step, or close the request"
    else:
        last = tasks[ -1 ]
        actual, owner = "abandoned", client
        action = ( f"last task { last[ 'task_id' ] } { last[ 'state' ] } and nothing followed: "
                   "submit the next step, record a blocker, or close with evidence" )
    return RequestFinding( request_id       = view[ "request_id" ],
                           title            = view.get( "title", "" ),
                           gateway_phase    = view.get( "phase", "" ),
                           actual           = actual,
                           owner            = owner,
                           next_action      = action[ :400 ],
                           quiet_hours      = round(( view.get( "since_progress_seconds" ) or 0 ) / 3600, 1 ),
                           tasks            = view.get( "child_task_count", len( tasks )),
                           can_close_itself = bool( deliverables ))
