"""One-time backfill: give every page filed before page folders existed its own folder and summary.json.

    python -m scala.backfill            # dry run: lists what it would move
    python -m scala.backfill --apply    # moves each flat image into <stem>/ and writes <stem>_summary.json

Only images that sit loose in a category (no summary beside them) are touched. Each one is MOVED (renamed
on the same volume, nothing is copied or deleted), read with tesseract, and described by a summary whose
`folder` is where it already was and whose `method` is `none`: what decided it was not kept. Nothing is
de-duplicated here; pairs that now look like the same page are only reported.
"""

from __future__ import annotations

import argparse
import os
from datetime import datetime
from pathlib import Path

from scala.cabinet import SUMMARY_SUFFIX, TOPS, FilingCabinet
from scala.desk import sha256_of
from scala.duplicates import find_duplicate
from scala.interfaces import IOcrReader
from scala.models import Method, ScanSummary

IMAGES = { ".jpg", ".jpeg", ".png", ".tif", ".tiff", ".pdf" }


def loose_pages( cabinet: FilingCabinet ) -> list[ Path ]:
    """Filed images with no summary beside them and no page folder of their own."""
    found: list[ Path ] = []
    for top in TOPS:
        base = cabinet.root / top
        if not base.is_dir():
            continue
        for image in sorted( base.rglob( "*" )):
            if image.suffix.lower() in IMAGES and image.is_file() and image.parent.name != image.stem:
                if not image.with_name( image.stem + SUMMARY_SUFFIX ).exists():
                    found.append( image )
    return found


def backfill( cabinet: FilingCabinet, ocr: IOcrReader, apply: bool ) -> list[ str ]:
    """Lines saying what was (or would be) done, including pairs that read as the same page."""
    lines: list[ str ] = []
    for image in loose_pages( cabinet ):
        category = cabinet.category_of( image )
        if not apply:
            lines.append( f"would move {image.relative_to( cabinet.root ).as_posix()} into its own folder" )
            continue
        sha, text = sha256_of( image ), ocr.read( image )
        earlier = find_duplicate( text, sha, list( cabinet.summaries()))
        page_dir = image.parent / image.stem
        page_dir.mkdir( exist_ok=True )
        moved = page_dir / image.name
        os.replace( image, moved )
        cabinet._write_summary( moved, ScanSummary(
            file_name=moved.name, filed_at=datetime.fromtimestamp( moved.stat().st_mtime ), sha256=sha,
            folder=category, title="", method=Method.NONE, confidence=None,
            reason="filed before summaries existed; read afterwards", text=text ))
        words = len( text.split())
        lines.append( f"moved {moved.relative_to( cabinet.root ).as_posix()} ({words} words read)" )
        if earlier:
            lines.append( f"  ! reads as the same page as {earlier[ 0 ].name} ({earlier[ 2 ]:.0%}) -- not touched" )
    return lines or [ "nothing to backfill" ]


def main() -> None:
    from scala.ocr import TesseractOcr
    parser = argparse.ArgumentParser( description=__doc__.splitlines()[ 0 ])
    parser.add_argument( "--apply", action="store_true" )
    args = parser.parse_args()
    print( "\n".join( backfill( FilingCabinet(), TesseractOcr(), args.apply )))


if __name__ == "__main__":
    main()
