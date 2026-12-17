"""Ubuntu Chrome adapter for Cashy's isolated Dad smoke and acceptance runs."""
from __future__ import annotations

import os
import re
import signal
import stat
import subprocess
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlsplit

from browser_session.chrome_command import ChromeCommandBuilder
from browser_session.models import DebugEndpoint
from browser_workflows.errors import BrowserWorkflowError
from cdp_browser.targets import HttpTargetDirectory, LoopbackOnly

ROOT = Path.home() / ".local/share/cashy-dad"


class DadChromeError( RuntimeError ):
    pass


class UbuntuChrome:
    def __init__( self, root: Path = ROOT ) -> None:
        self.root = root
        self.binary = Path( "/opt/google/chrome/chrome" )
        self.libraries = root / "chrome-libs/usr/lib/x86_64-linux-gnu"
        if not self.binary.is_file():
            self.binary = root / "chrome/chrome-linux64/chrome"
        self.env = { "PATH": os.defpath, "HOME": str( root ), "LANG": "C.UTF-8" }
        if self.binary.is_relative_to( root ) and self.libraries.is_dir():
            self.env[ "LD_LIBRARY_PATH" ] = str( self.libraries )

    def version( self ) -> str:
        try:
            result = subprocess.run([ self.binary, "--version" ], env=self.env, capture_output=True,
                                     text=True, timeout=5, check=True )
        except ( OSError, subprocess.SubprocessError ):
            raise DadChromeError( "Google Chrome is unavailable or its runtime libraries are missing." ) from None
        version = result.stdout.strip()
        if not re.fullmatch( r"Google Chrome(?: for Testing)? [0-9]+(?:\.[0-9]+){3}", version ):
            raise DadChromeError( "Google Chrome is required." )
        return version

    @contextmanager
    def session( self ):
        self.version()
        self.root.mkdir( mode=0o700, parents=True, exist_ok=True )
        permissions = self.root.lstat()
        if not stat.S_ISDIR( permissions.st_mode ) or permissions.st_uid != os.getuid() or permissions.st_mode & 0o077:
            raise DadChromeError( "Cashy Dad requires a private, user-owned state directory." )
        with tempfile.TemporaryDirectory( prefix="session-", dir=self.root ) as directory:
            workspace = Path( directory )
            profile = workspace / "profile"
            profile.mkdir( mode=0o700 )
            command = ( ChromeCommandBuilder().executable( str( self.binary )).profile( str( profile ))
                        .debugging_port( 0 ).url( "about:blank" ).flag( "--headless" )
                        .flag( "--remote-debugging-address=127.0.0.1" ).flag( "--no-first-run" )
                        .flag( "--no-default-browser-check" ).flag( "--disable-background-networking" )
                        .flag( "--disable-sync" ).flag( "--disable-extensions" ).flag( "--no-proxy-server" )
                        .flag( "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost" ).build())
            with tempfile.TemporaryFile() as diagnostics:
                process = subprocess.Popen( command, env={ **self.env, "HOME": directory },
                                            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                            stderr=diagnostics, start_new_session=True )
                try:
                    yield self._endpoint( profile, process, diagnostics ), workspace
                finally:
                    try:
                        os.killpg( process.pid, signal.SIGTERM )
                    except ProcessLookupError:
                        pass
                    try:
                        process.wait( timeout=4 )
                    except subprocess.TimeoutExpired:
                        os.killpg( process.pid, signal.SIGKILL )
                        process.wait()

    @staticmethod
    def _endpoint( profile: Path, process: subprocess.Popen, diagnostics ) -> DebugEndpoint:
        targets = HttpTargetDirectory( LoopbackOnly(), timeout_seconds=0.5 )
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline and process.poll() is None:
            try:
                port, socket_path = ( profile / "DevToolsActivePort" ).read_text().splitlines()
                endpoint = DebugEndpoint( port=int( port ))
                if urlsplit( targets.browser_socket( endpoint )).path == socket_path:
                    return endpoint
            except ( OSError, ValueError, KeyError, BrowserWorkflowError ):
                pass
            time.sleep( 0.1 )
        diagnostics.seek( 0 )
        if b"sandbox" in diagnostics.read( 8192 ).lower():
            raise DadChromeError( "Google Chrome could not start with its sandbox enabled." )
        raise DadChromeError( "Google Chrome did not start its local debugging endpoint." )
