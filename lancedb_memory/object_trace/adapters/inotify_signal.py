"""InotifySignal: IChangeSignal over one or more files, from the kernel's own notices, so nothing asks on a timer.

It watches the folder, because SQLite deletes and remakes the `-wal` file. `-shm` is left out: readers touch it.
"""
from __future__ import annotations

import ctypes
import os
import struct
import threading
from pathlib import Path

_MODIFY, _MOVED_TO, _CREATE = 0x2, 0x80, 0x100
_HEADER = struct.Struct( "iIII" )


class InotifySignal:
    def __init__( self, *files: Path ) -> None:
        self._names = { name for f in files for name in ( f.name, f"{ f.name }-wal" )}
        self._count = 0
        self._moved = threading.Condition()
        libc = ctypes.CDLL( None, use_errno=True )
        self._fd = libc.inotify_init1( os.O_CLOEXEC )
        for folder in { f.parent for f in files }:
            if self._fd < 0 or libc.inotify_add_watch( self._fd, os.fsencode( folder ), _MODIFY | _MOVED_TO | _CREATE ) < 0:
                raise OSError( ctypes.get_errno(), f"cannot watch { folder }" )
        threading.Thread( target=self._listen, name="trace-store-watch", daemon=True ).start()

    def mark( self ) -> int:
        with self._moved:
            return self._count

    def wait( self, seen: int, seconds: float ) -> int:
        with self._moved:
            self._moved.wait_for( lambda: self._count != seen, seconds )
            return self._count

    def _listen( self ) -> None:
        while True:
            data, at, ours = os.read( self._fd, 65536 ), 0, False
            while at < len( data ):
                _, mask, _, length = _HEADER.unpack_from( data, at )
                name = data[ at + _HEADER.size:at + _HEADER.size + length ].rstrip( b"\0" ).decode( errors="replace" )
                ours = ours or name in self._names or bool( mask & 0x4000 )      # 0x4000: the queue overflowed
                at  += _HEADER.size + length
            if ours:
                with self._moved:
                    self._count += 1
                    self._moved.notify_all()
