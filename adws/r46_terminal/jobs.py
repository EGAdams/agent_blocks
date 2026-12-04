"""A terminal job's saved output, served in pages so nothing long is ever cut off silently.

Every command writes `stdout`, `stderr` and (when it finishes) `exit` into its own job directory. Those files
outlive the tmux window, the worker and a tmux server restart, so a job can always be read back.
"""
from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel

from .commands import Refused

#: Output kept on disk per stream. The command is stopped (SIGXFSZ) past this, and the page says so.
STREAM_LIMIT_BYTES = 100 * 1024 * 1024
DEFAULT_PAGE_LINES = 200
MAX_PAGE_LINES = 2000
#: Characters one page may carry; a page of very long lines is cut here and says `page_cut`.
MAX_PAGE_CHARS = 60_000


class OutputPage( BaseModel ):
    stream: str
    page: int
    pages: int
    page_size: int
    first_line: int
    total_lines: int
    total_bytes: int
    has_more: bool
    text: str
    page_cut: bool = False
    output_limit_reached: bool = False


class JobFiles:
    def __init__( self, root: Path ) -> None:
        self._root = root

    def directory( self, job: str ) -> Path:
        return self._root / job

    def exists( self, job: str ) -> bool:
        return ( self._root / job / "meta.json" ).exists()

    def meta( self, job: str ) -> dict:
        try:
            return json.loads( ( self._root / job / "meta.json" ).read_text() )
        except ( OSError, ValueError ):
            return {}

    def exit_status( self, job: str ) -> int | None:
        try:
            word = ( self._root / job / "exit" ).read_text().strip()
        except OSError:
            return None
        return int( word ) if word.lstrip( "-" ).isdecimal() else None

    def page( self, job: str, stream: str = "stdout", page: int = 1, size: int = DEFAULT_PAGE_LINES ) -> OutputPage:
        if stream not in ( "stdout", "stderr" ):
            raise Refused( "stream must be stdout or stderr" )
        if not 1 <= size <= MAX_PAGE_LINES:
            raise Refused( f"page_size must be 1 to {MAX_PAGE_LINES} lines" )
        if page < 1:
            raise Refused( "page starts at 1" )
        path = self._root / job / stream
        try:
            data = path.read_bytes()
        except OSError:
            data = b""
        lines = data.decode( "utf-8", "replace" ).splitlines()
        pages = max( 1, -( -len( lines ) // size ) )
        chosen = "\n".join( lines[ ( page - 1 ) * size: page * size ] )
        return OutputPage( stream=stream, page=page, pages=pages, page_size=size, first_line=( page - 1 ) * size + 1,
                           total_lines=len( lines ), total_bytes=len( data ), has_more=page < pages,
                           text=chosen[ :MAX_PAGE_CHARS ], page_cut=len( chosen ) > MAX_PAGE_CHARS,
                           output_limit_reached=len( data ) >= STREAM_LIMIT_BYTES )
