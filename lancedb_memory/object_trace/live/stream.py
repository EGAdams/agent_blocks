"""LiveStream: replay what a client missed, then push each new event as it is committed.

The store's own `seq` is the only cursor and the store is the only source: nothing is held in memory for a client,
so a dropped client reconnects with its last `seq` and gets exactly what came after it. Messages:

    { type: hello,  max_seq, build }        first, always
    { type: gap,    from_seq, to_seq }      retention removed events the client had not seen
    { type: reset,  max_seq }               the client's cursor is ahead of this store: it is a different store
    { type: events, ... }                   the same body `/api/events` answers with
    { type: beat,   max_seq }               nothing new for a while

The client answers `{ "ack": seq }`. A client that stops acknowledging is sent nothing more until it catches up.
"""
from __future__ import annotations

from collections.abc import Callable

from .interfaces import IChangeSignal, ILiveConnection

PAGE         = 200
WINDOW       = 1000       # most events a client may hold unacknowledged
BEAT_SECONDS = 20.0
SETTLE       = 0.25       # the file notice can arrive a moment before the commit is readable, so look once more


class LiveStream:
    def __init__( self, changes: Callable[[ int, int ], dict ], bounds: Callable[[], tuple[ int, int ]],
                  signal: IChangeSignal, build: str, beat_seconds: float = BEAT_SECONDS ) -> None:
        self._changes, self._bounds = changes, bounds
        self._signal, self._build   = signal, build
        self._beat                  = beat_seconds

    def serve( self, client: ILiveConnection, after_seq: int | None ) -> None:
        seen         = self._signal.mark()
        oldest, last = self._bounds()
        client.send({ "type": "hello", "max_seq": last, "build": self._build })
        cursor = last if after_seq is None else after_seq
        if cursor > last:
            client.send({ "type": "reset", "max_seq": last })
            cursor = last
        elif after_seq is not None and oldest and cursor + 1 < oldest:
            client.send({ "type": "gap", "from_seq": cursor + 1, "to_seq": oldest - 1 })
            cursor = oldest - 1
        sent, look_again = cursor, False
        while client.open:
            if sent - cursor >= WINDOW and not client.acknowledged( sent - WINDOW, self._beat ):
                client.ping()
                continue
            page = self._changes( sent, PAGE )
            if page[ "events" ]:
                client.send({ "type": "events", **page })
                sent = page[ "max_seq" ]
                continue
            now  = self._signal.wait( seen, SETTLE if look_again else self._beat )
            if now != seen:
                seen, look_again = now, True
            elif look_again:
                look_again = False
            else:
                client.ping()
                client.send({ "type": "beat", "max_seq": sent })
