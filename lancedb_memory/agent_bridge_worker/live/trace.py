"""TaskTrace: each Bridge task as one object in the trace store, so the Object Debugger shows its life as it happens."""
from __future__ import annotations

from typing import Protocol

from object_trace.models import TraceEvent, TraceObject

from .interfaces import TaskEvent

_STATE = { "queued": "waiting", "running": "running", "succeeded": "succeeded", "failed": "failed", "cancelled": "cancelled" }
_KIND  = { "queued": "waiting", "running": "state", "succeeded": "succeeded", "failed": "failed", "cancelled": "cancelled" }


class ITraceStore( Protocol ):
    def object( self, object_id: str ) -> TraceObject | None: ...

    def put_object( self, obj: TraceObject ) -> None: ...

    def put_event( self, event: TraceEvent ) -> bool: ...


class TaskTrace:
    def __init__( self, store: ITraceStore ) -> None:
        self._store = store

    def handle( self, event: TaskEvent ) -> None:
        name = f"bridge-task:{ event.task_id }"
        if self._store.object( name ) is None:
            self._store.put_object( TraceObject( object_id=name, kind="bridge.task", interface="ITaskRepository",
                                                 implementation="gateway ledger", created_at=event.at, task_id=event.task_id,
                                                 label=f"{ event.agent }: { event.operation } in { event.workspace }"[ :200 ]))
        self._store.put_event( TraceEvent( event_id=f"bridge-event:{ event.seq }", object_id=name, at=event.at,
                                           kind=_KIND[ event.state ], state=_STATE[ event.state ], message=event.state,
                                           task_id=event.task_id ))
