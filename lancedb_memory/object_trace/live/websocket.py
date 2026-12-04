"""The server half of RFC 6455, on the stdlib: handshake, and one `ILiveConnection` over a request's socket.

Text frames only. Client frames are masked and may be fragmented; server frames never are.
"""
from __future__ import annotations

import base64
import hashlib
import json
import struct
import threading
from typing import BinaryIO
from urllib.parse import urlsplit

GUID      = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
MAX_FRAME = 4096                                     # a client only ever sends a short acknowledgement
TEXT, CLOSE, PING, PONG = 0x1, 0x8, 0x9, 0xA


def accept_key( key: str ) -> str:
    return base64.b64encode( hashlib.sha1(( key + GUID ).encode( "ascii" )).digest()).decode( "ascii" )


def same_origin( origin: str | None, host: str | None ) -> bool:
    """A browser always sends Origin, and a WebSocket is not covered by its same-origin rule, so it is checked here."""
    return origin is None or ( bool( host ) and urlsplit( origin ).netloc.lower() == host.lower())


def frame( payload: bytes, opcode: int = TEXT ) -> bytes:
    n = len( payload )
    if n < 126:
        head = struct.pack( "!BB", 0x80 | opcode, n )
    elif n < 1 << 16:
        head = struct.pack( "!BBH", 0x80 | opcode, 126, n )
    else:
        head = struct.pack( "!BBQ", 0x80 | opcode, 127, n )
    return head + payload


class WebSocketConnection:
    """Reads on its own thread, so a slow sender never hides a close or an acknowledgement."""

    def __init__( self, incoming: BinaryIO, outgoing: BinaryIO ) -> None:
        self._in, self._out = incoming, outgoing
        self._lock = threading.Lock()
        self._ack  = 0
        self._news = threading.Condition()
        self._open = True
        threading.Thread( target=self._listen, name="live-reader", daemon=True ).start()

    @property
    def open( self ) -> bool:
        return self._open

    def acknowledged( self, beyond: int, seconds: float ) -> bool:
        with self._news:
            self._news.wait_for( lambda: self._ack > beyond or not self._open, seconds )
            return self._ack > beyond

    def send( self, message: dict ) -> None:
        self._write( frame( json.dumps( message, default=str ).encode()))

    def ping( self ) -> None:
        self._write( frame( b"", PING ))

    def _write( self, data: bytes ) -> None:
        try:
            with self._lock:
                self._out.write( data )
                self._out.flush()
        except OSError as error:
            self._open = False
            raise ConnectionError( "the client has gone" ) from error

    def _listen( self ) -> None:
        try:
            while True:
                opcode, payload = self._read()
                if opcode == CLOSE:
                    self._write( frame( payload[ :2 ], CLOSE ))
                    return
                if opcode == PING:
                    self._write( frame( payload, PONG ))
                elif opcode == TEXT:
                    with self._news:
                        self._ack = max( self._ack, int( json.loads( payload )[ "ack" ]))
                        self._news.notify_all()
        except ( OSError, ValueError, KeyError, TypeError ):       # gone, or not speaking this protocol: either way, done
            return
        finally:
            with self._news:
                self._open = False
                self._news.notify_all()

    def _read( self ) -> tuple[ int, bytes ]:
        first, second = self._exactly( 2 )
        length = second & 0x7F
        if length == 126:
            length = struct.unpack( "!H", self._exactly( 2 ))[ 0 ]
        if not first & 0x80 or not second & 0x80 or length > MAX_FRAME:
            raise ConnectionError( "fragmented, unmasked or oversized frame" )
        mask = self._exactly( 4 )
        return first & 0x0F, bytes( b ^ mask[ i % 4 ] for i, b in enumerate( self._exactly( length )))

    def _exactly( self, n: int ) -> bytes:
        data = self._in.read( n ) if n else b""
        if len( data ) < n:
            raise ConnectionError( "closed" )
        return data
