"""IDesktop: one validated desktop operation on this machine's Windows session, through `r46_desktop.ps1`.
user32 only, so it works whether or not Chrome's DevTools connection does."""
from __future__ import annotations

import base64
import json
import subprocess
from pathlib import Path
from typing import Protocol

from browser_control.link import WslInteropLink
from browser_control.windows_exec import windows_argv

POWERSHELL = "/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe"
SCRIPT = Path( __file__ ).resolve().parents[ 1 ] / "r46_desktop.ps1"


class DesktopFailed( RuntimeError ):
    """Windows did not carry the operation out."""


class IDesktop( Protocol ):
    def run( self, spec: dict ) -> dict: ...


class PowerShellDesktop:
    def __init__( self, timeout_seconds: float = 40.0, script: Path = SCRIPT ) -> None:
        self._timeout, self._script = timeout_seconds, script

    def run( self, spec: dict ) -> dict:
        ok, why = WslInteropLink().ensure()
        if not ok:
            raise DesktopFailed( why )
        literal = json.dumps( spec ).replace( "'", "''" )
        source = f"$Spec = '{ literal }'\n" + self._script.read_text( encoding="utf-8-sig" )
        encoded = base64.b64encode( source.encode( "utf-16le" )).decode( "ascii" )
        try:
            done = subprocess.run( windows_argv( POWERSHELL, "-NoProfile", "-NonInteractive", "-STA", "-EncodedCommand", encoded ),
                                   cwd="/mnt/c", capture_output=True, text=True, errors="replace", timeout=self._timeout )
        except ( OSError, subprocess.TimeoutExpired ) as exc:
            raise DesktopFailed( f"PowerShell did not answer ({ type( exc ).__name__ })" ) from None
        for line in done.stdout.splitlines():
            if line.startswith( "R46_DESKTOP: " ):
                return json.loads( line.removeprefix( "R46_DESKTOP: " ))
            if line.startswith( "R46_DESKTOP_ERROR: " ):
                raise DesktopFailed( line.removeprefix( "R46_DESKTOP_ERROR: " )[ :300 ])
        raise DesktopFailed( "the desktop operation gave no answer" )
