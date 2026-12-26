"""IFilingCabinet over `C:\\Users\\NewUser\\scanned_documents` on this box.

Scala grows the tree as documents need it: the first water bill creates
`bills_511/water/`. Growth is fenced, because a folder name can come from
Haiku:

* only under `bills_511/` and `documents_511/`, one level deep;
* lower-case snake_case names, 2-40 characters -- nothing like `..`;
* never `rol_receipts/`: receipts are Mazda's paperwork, not Scala's.

Scans are *copied*, never moved. The source is Mazda's staged copy in
`incoming_scans/`, and her turn may still be reading it. Each filed copy is
named `<scan date>_<kind>_<title>.<ext>` when the classifier could say what the
page is (`2026-12-21_mortgage_escrow_statement_property_tax.jpg`), else
`<scan date>_<kind>_<first 12 of sha256>.<ext>`. The same image filed twice
lands on the same name instead of beside itself; a different image that
earns the same name gets `_2`, `_3`, ... and is never skipped.

A filed page gets a folder of its own, named for the page, holding the image and what Scala knows
about it (`models.ScanSummary`):

    bills_511/water/2026-12-25_water_city_water_bill/
        2026-12-25_water_city_water_bill.jpg
        2026-12-25_water_city_water_bill_summary.json

`summaries()` reads those files, so "have I filed this page before?" never opens an image
(`duplicates.py`). `destination` is still the image's own path. The inbox stays flat: a page waiting
for EG is not filed yet, and `questions.py` finds it by path.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
from datetime import datetime
from pathlib import Path
from typing import Iterator

from .models import ScanSummary

TOPS = ( "bills_511", "documents_511" )
INBOX = "inbox"
SUMMARY_SUFFIX = "_summary.json"
_TITLE = re.compile( r"^[a-z0-9][a-z0-9_]{1,59}$" )
_FOLDER = re.compile( rf"^({ '|'.join( TOPS ) })(/[a-z0-9][a-z0-9_]{{1,39}})?$" )


def default_root() -> Path:
    return Path( os.environ.get( "SCALA_CABINET", "/mnt/c/Users/NewUser/scanned_documents" ))


def _digest( path: Path ) -> str:
    return hashlib.sha256( path.read_bytes()).hexdigest()


class FolderNotAllowed( ValueError ):
    pass


class FilingCabinet:
    def __init__( self, root: Path | None = None ) -> None:
        self._root = root or default_root()

    @property
    def root( self ) -> Path:
        return self._root

    def folders( self ) -> tuple[ str, ... ]:
        found: list[ str ] = []
        for top in TOPS:
            base = self._root / top
            if not base.is_dir():
                continue
            found.append( top )
            found.extend( f"{ top }/{ child.name }" for child in sorted( base.iterdir())
                          if child.is_dir() and _FOLDER.match( f"{ top }/{ child.name }" ))
        return tuple( found )

    def is_allowed( self, folder: str ) -> bool:
        return bool( _FOLDER.match( folder ))

    def file( self, image: Path, folder: str, sha256: str, title: str = "",
              summary: ScanSummary | None = None ) -> tuple[ Path, bool ]:
        """Copy the scan into its own folder under `folder`, with its summary; ( the image's path, folder was new )."""
        if not self.is_allowed( folder ):
            raise FolderNotAllowed( folder )
        target = self._root / folder
        created = not target.is_dir()
        target.mkdir( parents=True, exist_ok=True )
        destination = self._copy( image, target, folder.rsplit( "/", 1 )[ -1 ], sha256, title, item=True )
        known = summary or ScanSummary( title=title )
        self._write_summary( destination, known.model_copy( update={
            "file_name": destination.name, "folder": folder, "sha256": sha256,
            "filed_at": known.filed_at or datetime.now().astimezone() }))
        return destination, created

    def inbox( self, image: Path, sha256: str ) -> Path:
        target = self._root / INBOX
        target.mkdir( parents=True, exist_ok=True )
        return self._copy( image, target, "unsorted", sha256 )

    # -- what is filed ---------------------------------------------------------

    def summaries( self ) -> Iterator[ tuple[ Path, ScanSummary ]]:
        """Every filed page's summary, with the image it describes. A damaged file is skipped, never raised."""
        for top in TOPS:
            base = self._root / top
            if not base.is_dir():
                continue
            for found in sorted( base.rglob( f"*{ SUMMARY_SUFFIX }" )):
                try:
                    summary = ScanSummary.model_validate( json.loads( found.read_text( encoding="utf-8" )))
                except ( OSError, ValueError ):
                    continue
                if summary.file_name and ( found.parent / summary.file_name ).is_file():
                    yield found.parent / summary.file_name, summary

    def summary_of( self, image: Path ) -> ScanSummary | None:
        """The summary kept beside a filed image, or None for a page filed before summaries existed."""
        found = self._summary_path( image )
        try:
            return ScanSummary.model_validate( json.loads( found.read_text( encoding="utf-8" )))
        except ( OSError, ValueError ):
            return None

    def category_of( self, image: Path ) -> str:
        """The cabinet folder a filed image sits in (`bills_511/water`), whether or not it has its own page folder."""
        here = image.resolve().parent
        if self._summary_path( image ).is_file():
            here = here.parent
        try:
            return here.relative_to( self._root.resolve()).as_posix()
        except ValueError:
            return ""

    def remove( self, image: Path ) -> None:
        """Take a filed page away: its image and summary, and the page folder if that leaves it empty."""
        summary = self._summary_path( image )
        image.unlink( missing_ok=True )
        if summary.is_file():
            summary.unlink()
            try:
                image.parent.rmdir()
            except OSError:
                pass

    @staticmethod
    def _summary_path( image: Path ) -> Path:
        return image.with_name( image.stem + SUMMARY_SUFFIX )

    def _write_summary( self, image: Path, summary: ScanSummary ) -> None:
        path = self._summary_path( image )
        partial = path.with_name( path.name + ".part" )
        partial.write_text( summary.model_dump_json( indent=1 ), encoding="utf-8" )
        os.replace( partial, path )

    def _copy( self, image: Path, target: Path, kind: str, sha256: str, title: str = "", item: bool = False ) -> Path:
        scanned = datetime.fromtimestamp( image.stat().st_mtime ).strftime( "%Y-%m-%d" )
        ext = image.suffix.lower()
        title = title if _TITLE.match( title ) else ""
        stem = f"{ scanned }_{ kind }_{ title or sha256[ :12 ] }"

        def at( name: str ) -> Path:
            return target / name / f"{ name }{ ext }" if item else target / f"{ name }{ ext }"

        destination, number = at( stem ), 1
        while title and destination.exists() and _digest( destination ) != sha256:
            number += 1
            destination = at( f"{ stem }_{ number }" )
        return self._place( image, destination )

    @staticmethod
    def _place( image: Path, destination: Path ) -> Path:
        destination.parent.mkdir( parents=True, exist_ok=True )
        if not destination.exists():
            partial = destination.with_name( destination.name + ".part" )
            shutil.copy2( image, partial )
            os.replace( partial, destination )
        return destination
