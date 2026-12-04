"""FileCursor: ICursor as one small file, replaced whole so a crash never leaves half a number."""
from __future__ import annotations

import os
from pathlib import Path


class FileCursor:
    def __init__( self, path: Path ) -> None:
        self._path = path

    def read( self ) -> int | None:
        try:
            return int( self._path.read_text( encoding="ascii" ))
        except ( FileNotFoundError, ValueError ):
            return None

    def write( self, seq: int ) -> None:
        if seq == self.read():
            return
        self._path.parent.mkdir( parents=True, exist_ok=True )
        fresh = self._path.with_suffix( ".new" )
        fresh.write_text( str( seq ), encoding="ascii" )
        os.replace( fresh, self._path )
