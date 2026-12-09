"""Reaching the everyday Chrome from NAT-mode WSL (BATI, Windows 10).

Chrome answers DevTools on Windows' 127.0.0.1 only. Under mirrored networking (R46) that loopback is WSL's too.
Windows 10 has no mirrored networking, and in NAT mode WSL cannot reach Windows' loopback at all. So the relay's one
upstream connection goes through a pipe:

    relay (WSL) --> 127.0.0.1:<pipe port> (WSL) --> python.exe on Windows, stdin/stdout --> 127.0.0.1:<Chrome's port>

`WindowsLoopbackPipe` listens on WSL's loopback, on a port the system picks. Each connection gets its own Windows
python.exe (`PIPE_SCRIPT`), which opens one socket to Chrome and copies bytes both ways until either side closes.
Nothing listens on Windows. Nothing changes the firewall, networking or registry, and nothing needs admin. The script
travels base64-encoded inside `-c`, as bati_desktop's relay_win.py does, so interop quoting can't alter it.
`WindowsLoopbackLocator` points the relay at the pipe and tells the pipe which port Chrome is on. Chrome's own
Allow box still guards every new connection.
"""
from __future__ import annotations

import asyncio
import base64
import contextlib
import logging
from collections.abc import Callable
from urllib.parse import urlsplit, urlunsplit

from browser_control.windows_exec import windows_argv

log = logging.getLogger( "chrome_relay" )

PIPE_SCRIPT = r'''
import msvcrt, os, socket, sys, threading
msvcrt.setmode( 0, os.O_BINARY )
msvcrt.setmode( 1, os.O_BINARY )
sock = socket.create_connection(( "127.0.0.1", int( sys.argv[ 1 ])), 10 )
sock.settimeout( None )

def upstream():
    try:
        while True:
            data = os.read( 0, 65536 )
            if not data:
                break
            sock.sendall( data )
    except OSError:
        pass
    try:
        sock.shutdown( socket.SHUT_WR )
    except OSError:
        pass

threading.Thread( target=upstream, daemon=True ).start()
try:
    while True:
        data = sock.recv( 65536 )
        if not data:
            break
        view = memoryview( data )
        while view:
            view = view[ os.write( 1, view ): ]
except OSError:
    pass
'''

WINDOWS_CWD = "/mnt/c"      # a WSL working directory would reach python.exe as a \\wsl.localhost UNC path


class WindowsLoopbackPipe:
    def __init__( self, python_exe: str, stop_seconds: float = 5.0,
                  argv: Callable[ ..., list[ str ]] = windows_argv, cwd: str | None = WINDOWS_CWD ) -> None:
        self._exe, self._stop, self._argv, self._cwd = python_exe, stop_seconds, argv, cwd
        self._target: int | None = None
        self._server: asyncio.Server | None = None
        self.port = 0

    def aim( self, windows_port: int ) -> None:
        self._target = int( windows_port )

    async def start( self ) -> int:
        self._server = await asyncio.start_server( self._serve, "127.0.0.1", 0 )
        self.port = self._server.sockets[ 0 ].getsockname()[ 1 ]
        log.info( "Windows loopback pipe on 127.0.0.1:%s", self.port )
        return self.port

    async def close( self ) -> None:
        if self._server is not None:
            self._server.close()
            await self._server.wait_closed()

    def command( self, windows_port: int ) -> list[ str ]:
        code = base64.b64encode( PIPE_SCRIPT.encode()).decode()
        boot = f"import base64;exec(compile(base64.b64decode('{ code }'),'chrome_pipe.py','exec'))"
        return self._argv( self._exe, "-I", "-u", "-c", boot, str( windows_port ))

    async def _serve( self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter ) -> None:
        if self._target is None:
            writer.close()
            return
        try:
            proc = await asyncio.create_subprocess_exec( *self.command( self._target ), cwd=self._cwd,
                                                         stdin=asyncio.subprocess.PIPE,
                                                         stdout=asyncio.subprocess.PIPE,
                                                         stderr=asyncio.subprocess.PIPE )
        except OSError as exc:
            log.info( "could not start the Windows pipe (%s)", type( exc ).__name__ )
            writer.close()
            return
        log.info( "Windows pipe started to Chrome's port %s", self._target )
        to_windows = asyncio.create_task( self._copy_in( reader, proc ))
        try:
            while data := await proc.stdout.read( 65536 ):
                writer.write( data )
                await writer.drain()
        except ConnectionError:
            pass
        finally:
            to_windows.cancel()
            writer.close()
            with contextlib.suppress( ConnectionError ):
                await writer.wait_closed()
            await self._finish( proc )

    async def _copy_in( self, reader: asyncio.StreamReader, proc: asyncio.subprocess.Process ) -> None:
        try:
            while data := await reader.read( 65536 ):
                proc.stdin.write( data )
                await proc.stdin.drain()
        except ConnectionError:
            pass
        finally:
            with contextlib.suppress( OSError ):
                proc.stdin.close()
        # The relay hung up: Chrome should close its end now. If it doesn't, stop the pipe so it can't linger.
        try:
            await asyncio.wait_for( proc.wait(), self._stop )
        except asyncio.TimeoutError:
            proc.kill()

    async def _finish( self, proc: asyncio.subprocess.Process ) -> None:
        try:
            await asyncio.wait_for( proc.wait(), self._stop )
        except asyncio.TimeoutError:
            proc.kill()
            await proc.wait()
        error = ( await proc.stderr.read()).decode( errors="replace" ).strip().splitlines()
        if proc.returncode:
            log.info( "Windows pipe ended (exit %s): %s", proc.returncode, error[ -1 ][ :200 ] if error else "" )
        else:
            log.info( "Windows pipe ended" )


class WindowsLoopbackLocator:
    """Wraps a locator: the same browser path, on the pipe's port, with the pipe aimed at Chrome's."""

    def __init__( self, locate: Callable[[], str ], pipe: WindowsLoopbackPipe ) -> None:
        self._locate, self._pipe = locate, pipe

    def __call__( self ) -> str:
        parts = urlsplit( self._locate())
        self._pipe.aim( parts.port )
        return urlunsplit(( parts.scheme, f"127.0.0.1:{ self._pipe.port }", parts.path, "", "" ))
