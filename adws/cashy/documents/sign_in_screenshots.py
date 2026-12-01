"""A picture of the bank's page right after the person signs in.

EG, 2026-12-01: "We also need a screenshot of the account immediately after we log in so that in case of a Grid
breakdown, we have some evidence of what was in the account." Cashy otherwise never takes pictures -- she reads
the DOM -- so this is the one place that does, and only to keep the image. Nothing reads it back.

The image stays on this machine, in Cashy's gitignored data folder, named for the bank, the session and the time.
Its path rides in the session (`CashySession.sign_in_screenshot`), and a recent-transactions read hands it to the
caller, so the Recent Transactions ADW can file it beside the read in the statement's own folder. A picture that
cannot be taken is a missing picture, never a failed sign-in.
"""
from __future__ import annotations

import re
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from ..interfaces.browser import ICashyBrowser

_SAFE = re.compile( r"[^A-Za-z0-9_-]+" )


class FolderSignInScreenshots:
    def __init__( self, directory: Path, now: Callable[[], datetime ] = datetime.now ) -> None:
        self._directory, self._now = Path( directory ), now

    def capture( self, browser: ICashyBrowser, bank: str, session_id: str ) -> str:
        take = getattr( browser, "capture_image", None )
        if take is None:
            return ""
        name = "_".join( _SAFE.sub( "-", part ) or "unknown" for part in ( bank, session_id ))
        target = self._directory / f"{ name }_{ self._now().strftime( '%Y%m%d-%H%M%S' ) }.jpg"
        try:
            self._directory.mkdir( parents=True, exist_ok=True )
            taken = bool( take( str( target ), "jpeg", True ))
        except Exception:                                   # noqa: BLE001 -- best effort, by contract
            taken = False
        if taken and target.is_file() and target.stat().st_size > 0:
            return str( target )
        target.unlink( missing_ok=True )
        return ""
