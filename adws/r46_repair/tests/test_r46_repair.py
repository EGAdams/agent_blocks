"""R46 repair parts against a fake desktop. No Windows program runs."""
import asyncio

import pytest

from chrome_relay.attention import bring_chrome_forward
from chrome_relay.locate import ChromeNotReachable
from chrome_relay.upstream import UpstreamBrowser
from r46_repair.bank import BankOnScreen
from r46_repair.desktop import DesktopFailed
from r46_repair.interop import report

URL = "https://www.53.com/content/fifth-third/en/login.html"


class FakeDesktop:
    def __init__( self, windows=(), appears=True, front=True ):
        self.windows, self.appears, self.front, self.ran = list( windows ), appears, front, []

    def run( self, spec ):
        self.ran.append( spec )
        if spec[ "op" ] == "windows":
            return { "windows": self.windows }
        if spec[ "op" ] == "launch":
            if self.appears:
                self.windows.append({ "process": "chrome", "title": "login - Fifth Third Bank", "handle": 7 })
            return {}
        return { "window": { "foreground": self.front, "title": "login - Fifth Third Bank" }}


def test_opens_the_login_page_and_verifies_the_foreground():
    desktop = FakeDesktop()
    assert BankOnScreen( desktop, sleep=lambda s: None ).show( "Fifth Third", URL )[ "opened" ]
    assert [ s[ "arguments" ] for s in desktop.ran if s[ "op" ] == "launch" ] == [[ URL ]]


def test_an_open_bank_window_is_focused_not_opened_twice():
    desktop = FakeDesktop([{ "process": "chrome", "title": "Fifth Third", "handle": 3 }])
    assert not BankOnScreen( desktop ).show( "Fifth Third", URL )[ "opened" ]
    assert "launch" not in [ s[ "op" ] for s in desktop.ran ]


@pytest.mark.parametrize( "desktop", [ FakeDesktop( appears=False ), FakeDesktop( front=False )])
def test_unverified_is_a_failure( desktop ):
    with pytest.raises( DesktopFailed ):
        BankOnScreen( desktop, sleep=lambda s: None, attempts=2 ).show( "Fifth Third", URL )


def test_report_names_a_missing_entry_and_how_to_restore_it():
    found = report( FakeDesktop(), registered=False, sockets=[ "s" ], reach=( True, "" ))
    assert found[ "desktop" ] and "binfmt" in found[ "problems" ][ 0 ] and found[ "restore" ].startswith( "sudo" )


def test_chrome_is_only_focused():
    desktop = FakeDesktop()
    bring_chrome_forward( desktop )
    assert desktop.ran == [{ "op": "focus", "target": "chrome" }]


def test_a_waiting_allow_box_is_announced_once_per_connection_attempt():
    told = []

    class Waiting( UpstreamBrowser ):
        async def _connect_once( self ):
            await asyncio.sleep( 60 )

    async def scenario():
        upstream = Waiting( lambda: "", answer_seconds=0.01, waiting=lambda: told.append( 1 ))
        for _ in range( 2 ):
            with pytest.raises( ChromeNotReachable ):
                await upstream.call( "Browser.getVersion" )
        await asyncio.sleep( 0.1 )
        await upstream.close()
    asyncio.run( scenario())
    assert told == [ 1 ]
