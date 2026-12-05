"""Chrome left a DevTools connection waiting: bring its window forward so the person can answer its Allow box.

Desktop only (`r46_repair.desktop`), so it works exactly when DevTools does not. It never clicks, types into or
answers anything: Allow is the person's decision.
"""
from __future__ import annotations

import logging

from r46_repair.desktop import IDesktop, PowerShellDesktop

log = logging.getLogger( "chrome_relay" )


def bring_chrome_forward( desktop: IDesktop | None = None ) -> None:
    ( desktop or PowerShellDesktop()).run({ "op": "focus", "target": "chrome" })
    log.info( "brought Chrome forward for its Allow box" )
