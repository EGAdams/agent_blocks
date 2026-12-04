"""TaskEventRelay: hands each gateway event to every sink, then remembers it, and reconnects for as long as it runs."""
from __future__ import annotations

from collections.abc import Callable, Sequence

from ..polling import classify
from ..watch import IWaiter
from .interfaces import ICursor, ITaskEventSink, ITaskEventSource, TaskEvent

SHORTEST, LONGEST = 2.0, 120.0


class TaskEventRelay:
    def __init__( self, source: ITaskEventSource, sinks: Sequence[ ITaskEventSink ], cursor: ICursor, waiter: IWaiter,
                  say: Callable[[ str ], None ]) -> None:
        self._source, self._sinks, self._cursor, self._waiter, self._say = source, list( sinks ), cursor, waiter, say

    def run( self ) -> None:
        """Until stopped. A rejected token raises `WorkerNotAuthorised`: trying again would only repeat it."""
        delay = SHORTEST
        while not self._waiter.stopping:
            try:
                for item in self._source.events( self._cursor.read()):
                    delay = SHORTEST
                    self._take( item )
                    if self._waiter.stopping:
                        return
            except Exception as error:  # noqa: BLE001 -- the network, or the gateway restarting
                classify( error )
                self._say( f"stream lost: { type( error ).__name__ }: { str( error )[ :160 ]}; again in { delay:.0f}s" )
                if self._waiter.wait( delay ):
                    return
                delay = min( delay * 2, LONGEST )

    def _take( self, item: TaskEvent | int ) -> None:
        if isinstance( item, int ):
            self._cursor.write( item )
            return
        for sink in self._sinks:
            try:
                sink.handle( item )
            except Exception as error:  # noqa: BLE001 -- one sink's trouble must not stop the others
                self._say( f"{ type( sink ).__name__ } failed on event { item.seq }: { type( error ).__name__ }: { str( error )[ :160 ]}" )
        self._cursor.write( item.seq )
