"""The Windows loopback pipe (NAT-mode WSL, BATI) against the fake everyday Chrome. The Windows python.exe is stood in
for by this Python running PIPE_SCRIPT with a no-op msvcrt, so the bytes take the same path. Offline."""
import asyncio
import sys
from pathlib import Path

import aiohttp
from aiohttp import web

sys.path.insert( 0, str( Path( __file__ ).resolve().parents[ 2 ]))

from chrome_relay.server import Relay                                                        # noqa: E402
from chrome_relay.tests.test_relay import FakeChrome, _serve                                 # noqa: E402
from chrome_relay.upstream import UpstreamBrowser                                            # noqa: E402
from chrome_relay.windows_loopback import WindowsLoopbackLocator, WindowsLoopbackPipe       # noqa: E402

SHIM = ( "import os, sys, types; os.O_BINARY = 0; sys.modules['msvcrt'] = types.SimpleNamespace(setmode=lambda *a: None); "
         "boot, port = sys.argv[1], sys.argv[2]; sys.argv = ['-c', port]; exec(boot)" )


def local_argv( exe: str, *args: str ) -> list[ str ]:
    assert args[ :3 ] == ( "-I", "-u", "-c" ), args
    return [ sys.executable, "-c", SHIM, args[ 3 ], args[ 4 ]]


def test_locator_points_at_the_pipe_and_aims_it_at_chrome() -> None:
    pipe = WindowsLoopbackPipe( "python.exe", argv=local_argv, cwd=None )
    pipe.port = 40001
    url = WindowsLoopbackLocator( lambda: "ws://127.0.0.1:51234/devtools/browser/key", pipe )()
    assert url == "ws://127.0.0.1:40001/devtools/browser/key"
    assert pipe.command( 51234 )[ -1 ] == "51234"


def test_relay_reaches_chrome_through_the_pipe() -> None:
    async def run() -> None:
        chrome = FakeChrome()
        chrome_app = web.Application()
        chrome_app.router.add_get( "/devtools/browser/{key}", chrome.socket )
        chrome_runner, chrome_port = await _serve( chrome_app )
        pipe = WindowsLoopbackPipe( "python.exe", argv=local_argv, cwd=None )
        await pipe.start()
        locate = WindowsLoopbackLocator( lambda: f"ws://127.0.0.1:{ chrome_port }/devtools/browser/secret-key", pipe )
        upstream = UpstreamBrowser( locate, connect_seconds=10, answer_seconds=10 )
        relay_runner, relay_port = await _serve( Relay( upstream ).app())
        try:
            async with aiohttp.ClientSession() as http:
                async with http.get( f"http://127.0.0.1:{ relay_port }/json/list" ) as r:
                    tabs = await r.json()
                assert tabs[ 0 ][ "id" ] == "T1"
                page = await http.ws_connect( tabs[ 0 ][ "webSocketDebuggerUrl" ])
                await page.send_json({ "id": 3, "method": "Runtime.evaluate", "params": { "expression": "x" * 200000 }})
                got = [ await page.receive_json( timeout=10 ), await page.receive_json( timeout=10 )]
                reply = next( m for m in got if "id" in m )
                assert reply[ "result" ][ "result" ][ "value" ] == "T1:" + "x" * 200000
                await page.close()
            assert chrome.connections == 1
        finally:
            await upstream.close()
            await relay_runner.cleanup()
            await pipe.close()
            await chrome_runner.cleanup()
    asyncio.run( run())


def test_an_unaimed_pipe_hangs_up() -> None:
    async def run() -> None:
        pipe = WindowsLoopbackPipe( "python.exe", argv=local_argv, cwd=None )
        port = await pipe.start()
        try:
            reader, writer = await asyncio.open_connection( "127.0.0.1", port )
            assert await asyncio.wait_for( reader.read(), 5 ) == b""
            writer.close()
        finally:
            await pipe.close()
    asyncio.run( run())
