"""Corrections: what EG says a filed page should have been, kept so the rules can learn from it.

A correction is the answer to "is this the right place and name?". It does three things:

* `put_right` fixes the filed copy now (copy to the right folder and name, then remove the wrong copy
  only when it is byte-identical to the new one -- the original scan is never touched);
* `CorrectionBook` keeps it, with the page's OCR text in a private file beside it, as the catalogue the
  rules are judged on;
* `Replay` is the judge: every kept correction's page must classify to its folder and title under a
  candidate `rules.py`. The improver (Sonnet) never sees or edits this.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

from pydantic import BaseModel, ConfigDict

from .cabinet import FilingCabinet, FolderNotAllowed
from .models import Method, ScanSummary

MARK_START = "# >>> improvable:"
MARK_END = "# <<< end improvable"
_TITLE = re.compile( r"^[a-z0-9][a-z0-9_]{1,59}$" )


class Correction( BaseModel ):
    model_config = ConfigDict( extra="forbid" )

    id:           str
    at:           str
    sha256:       str
    wrong_folder: str = ""
    wrong_name:   str = ""
    right_folder: str
    right_title:  str = ""          # the words after "<date>_<folder>_" in the file name
    note:         str = ""


class CorrectionBook:
    """JSONL of corrections; each page's OCR text sits in `<id>.txt` (mode 600, never committed)."""

    def __init__( self, root: Path ) -> None:
        self._root = root
        root.mkdir( parents=True, exist_ok=True )

    def add( self, correction: Correction, ocr_text: str ) -> None:
        with ( self._root / "corrections.jsonl" ).open( "a" ) as out:
            out.write( correction.model_dump_json() + "\n" )
        text = self._root / f"{ correction.id }.txt"
        text.write_text( ocr_text )
        os.chmod( text, 0o600 )

    def all( self ) -> list[ Correction ]:
        path = self._root / "corrections.jsonl"
        if not path.exists():
            return []
        return [ Correction.model_validate_json( line ) for line in path.read_text().splitlines() if line.strip()]

    def text( self, correction: Correction ) -> str:
        try:
            return ( self._root / f"{ correction.id }.txt" ).read_text()
        except OSError:
            return ""


def new_id( sha256: str ) -> str:
    return datetime.now().strftime( "%Y%m%d%H%M%S" ) + "-" + sha256[ :8 ]


def clean_title( raw: str ) -> str:
    """'Probate Affidavit of Heirship' -> 'probate_affidavit_of_heirship'; "" when nothing usable is left."""
    title = re.sub( r"[^a-z0-9]+", "_", raw.lower()).strip( "_" )[ :60 ]
    return title if _TITLE.match( title ) else ""


def put_right( cabinet: FilingCabinet, wrong: Path, folder: str, title: str ) -> Path:
    """Copy `wrong` into `folder` under `title`; remove `wrong` only when the copy is byte-identical."""
    if not cabinet.is_allowed( folder ):
        raise FolderNotAllowed( folder )
    digest = hashlib.sha256( wrong.read_bytes()).hexdigest()
    earlier = cabinet.summary_of( wrong )
    summary = ( earlier or ScanSummary()).model_copy( update={ "folder": folder, "title": title, "method": Method.OPERATOR,
                                                            "confidence": 1.0, "reason": "EG corrected where it goes" })
    destination, _ = cabinet.file( wrong, folder, digest, title, summary )
    if destination.resolve() != wrong.resolve() and hashlib.sha256( destination.read_bytes()).hexdigest() == digest:
        cabinet.remove( wrong )
    return destination


def improvable( source: str ) -> str:
    """The text between the two marker lines of rules.py, markers included."""
    start, end = source.find( MARK_START ), source.find( MARK_END )
    if start < 0 or end < start:
        raise ValueError( "rules.py has lost its improvable markers" )
    return source[ start:end + len( MARK_END ) ]


class Replay:
    """The judge: classify every kept page under a rules.py and report the ones that come out wrong."""

    def __init__( self, book: CorrectionBook ) -> None:
        self._book = book

    def failures( self, rules_py: Path ) -> list[ str ]:
        spec = importlib.util.spec_from_file_location( "scala._candidate_rules", rules_py,
                                                       submodule_search_locations=None )
        module = importlib.util.module_from_spec( spec )
        module.__package__ = "scala"                 # rules.py imports `.models`
        sys.modules[ "scala._candidate_rules" ] = module
        try:
            spec.loader.exec_module( module )
            failed: list[ str ] = []
            for c in self._book.all():
                text = self._book.text( c )
                if not text:
                    continue
                verdict = module.RuleClassifier().classify( text, Path( "x" ))
                if verdict.folder != c.right_folder or ( c.right_title and verdict.title != c.right_title ):
                    failed.append( f"{ c.id }: wants { c.right_folder }/{ c.right_title }, "
                                   f"got { verdict.folder }/{ verdict.title }" )
            return failed
        finally:
            sys.modules.pop( "scala._candidate_rules", None )


def copies_page_text( added: str, ocr_text: str, run: int = 6 ) -> bool:
    """True when `added` repeats `run` or more consecutive words of the page: a rule is a keyword, not a quotation."""
    words = ocr_text.lower().split()
    hay = " ".join( added.lower().split())
    return any( " ".join( words[ i:i + run ]) in hay for i in range( max( 0, len( words ) - run + 1 )))
