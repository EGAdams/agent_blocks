"""Is this page one Scala has already filed? Compared by its words, not its bytes.

A page scanned twice is two different JPEGs, so the SHA-256 never matches; the words tesseract reads
off it almost do. Each filed page keeps its text in `<name>_summary.json` (`cabinet.summaries()`), so
the check reads those and never opens an image.

Two pages are the same when they share at least `SAME` of their words (Jaccard overlap: words in both /
words in either). A re-scan of one mailer measured 0.91; its back page, 0.26. Numbers count as words, so
this month's bill and last month's -- the same form with other dates and amounts -- do not match. A page
with fewer than `MIN_WORDS` words is only ever a duplicate of the same bytes: too little text to trust.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Iterable

from .models import ScanSummary

SAME = 0.85
MIN_WORDS = 20
_WORD = re.compile( r"[a-z0-9]+" )


def words( text: str ) -> frozenset[ str ]:
    """Lower-case words of 3+ letters, and every number however short."""
    return frozenset( w for w in _WORD.findall( text.lower()) if len( w ) >= 3 or any( c.isdigit() for c in w ))


def overlap( a: frozenset[ str ], b: frozenset[ str ]) -> float:
    return len( a & b ) / len( a | b ) if a or b else 0.0


def find_duplicate( text: str, sha256: str,
                    filed: Iterable[ tuple[ Path, ScanSummary ]]) -> tuple[ Path, ScanSummary, float ] | None:
    """The best earlier page this one repeats, with how alike they are (1.0 = the same bytes); None if new."""
    mine = words( text )
    best: tuple[ Path, ScanSummary, float ] | None = None
    for image, summary in filed:
        if sha256 and summary.sha256 == sha256:
            return image, summary, 1.0
        if len( mine ) < MIN_WORDS:
            continue
        theirs = words( summary.text )
        if len( theirs ) < MIN_WORDS:
            continue
        score = overlap( mine, theirs )
        if score >= SAME and ( best is None or score > best[ 2 ]):
            best = ( image, summary, score )
    return best
