"""Cashy Dad contract and opt-in acceptance on sandboxed Google Chrome."""
from __future__ import annotations

import json
import os
from http.cookiejar import CookieJar
from urllib.request import HTTPCookieProcessor, ProxyHandler, build_opener

import pytest

import adw_cashy_dad as entry
from cashy.dad_chrome import UbuntuChrome
from cashy.documents.folder import FileDownloadVerifier
from cashy.kit import CashyKit
from cashy.models import BankProfile, Intent

from .fake_bank import STATEMENT, bank_site  # noqa: F401

REQUEST = { "cashy": "status", "machine": "DAD", "session": entry.SESSION }
SENTINEL = "SecretThatMustNeverAppear"
E2E = pytest.mark.skipif( os.getenv( "CASHY_DAD_E2E" ) != "1", reason="requires sandboxed Google Chrome on dadscomputer" )


@pytest.mark.parametrize( "fields", [
    { "machine": "BATI" },
    { "session": "r46-bridge" },
    { "cashy": "transfer" },
    { "cashy": "click_login" },
    { "cashy": "open_bank", "bank": "fifth_third" },
    { "password": SENTINEL },
    { "mfa": SENTINEL },
    { "url": "https://example.invalid/" + SENTINEL },
])
def test_refuses_wrong_binding_and_forbidden_input( fields, monkeypatch ):
    monkeypatch.setattr( entry.socket, "gethostname", lambda: entry.HOST )
    monkeypatch.setattr( entry, "UbuntuChrome", lambda: pytest.fail( "must refuse before touching Chrome" ))
    result = entry.run( json.dumps({ **REQUEST, **fields }))
    assert result.startswith( "REFUSED:" )
    assert SENTINEL not in result


def test_other_host_cannot_start_chrome( monkeypatch ):
    monkeypatch.setattr( entry.socket, "gethostname", lambda: "rosemary46" )
    monkeypatch.setattr( entry, "UbuntuChrome", lambda: pytest.fail( "must refuse before touching Chrome" ))
    assert entry.run( json.dumps( REQUEST )) == "REFUSED: cashy-dad is bound to dadscomputer."


def test_fixture_serves_account_and_statement_only_after_mock_sign_in( bank_site, tmp_path ):
    opener = build_opener( ProxyHandler({}), HTTPCookieProcessor( CookieJar()))
    statement = bank_site + "/statement/2025-09.pdf"
    with opener.open( statement ) as response:
        assert response.headers.get_content_type() == "text/html"
    with opener.open( bank_site + "/signin" ) as response:
        assert b"Sign out" in response.read()
    with opener.open( bank_site + "/accounts" ) as response:
        assert b"Checking ...6285" in response.read()
    with opener.open( statement ) as response:
        assert response.headers.get_content_type() == "application/pdf"
        pdf = tmp_path / "statement_2025-09.pdf"
        pdf.write_bytes( response.read())
    assert pdf.read_bytes().startswith( STATEMENT )
    assert not FileDownloadVerifier().problem( pdf )


@E2E
def test_dad_chrome_startup_and_navigation():
    assert entry.run( json.dumps( REQUEST )).startswith( "DONE: DAD dadscomputer session cashy-dad" )
    assert entry.run( json.dumps({ **REQUEST, "cashy": "probe" })).endswith( "Chrome started; synthetic page verified." )


@E2E
def test_dad_mock_account_and_statement( bank_site, monkeypatch, capsys ):
    assert entry.socket.gethostname().lower() == entry.HOST
    bank = BankProfile( key="synthetic", title="Synthetic", names=[ "synthetic" ],
                        login_url=bank_site + "/login", hosts=[ "127.0.0.1" ])
    chrome = UbuntuChrome()
    with chrome.session() as ( endpoint, workspace ):
        downloads = workspace / "downloads"
        downloads.mkdir( mode=0o700 )
        monkeypatch.setenv( "BROWSER_WORKFLOW_DOWNLOAD_DIR", str( downloads ))
        kit = CashyKit( port=endpoint.port, db_path=workspace / "cashy.db", data_dir=workspace,
                        transfers_file=workspace / "transfers.txt", observers=[], banks=[ bank ])
        agent = kit.agent()

        def step( kind, **fields ):
            return agent.perform([ Intent( kind=kind, **fields )], "cashy-dad-test", entry.SESSION )

        assert step( "open_bank", bank=bank.key ).state == "awaiting_user_login"
        assert not step( "list_accounts" ).ok
        browser = kit.connection.attach( kit.connection.preference()[ 0 ], bank.hosts )
        try:
            # Simulate the user transition with the fixture's local sign-in endpoint.
            browser.navigate( bank_site + "/signin?fixture=" + SENTINEL )
        finally:
            browser.release()
        assert step( "logged_in" ).state == "ready"
        result = step( "list_accounts" )
        assert result.ok and result.private[ "accounts" ][ 0 ][ "last4" ] == "6285"
        statement = agent.turn( "download my September 2025 statement", "cashy-dad-test", entry.SESSION )
        assert statement.ok, statement.text
        assert ( downloads / "statement_2025-09.pdf" ).read_bytes().startswith( STATEMENT )
        assert SENTINEL not in kit.sessions().load( entry.SESSION ).model_dump_json()
        rendered = capsys.readouterr()
        assert SENTINEL not in rendered.out + rendered.err + statement.text
    assert not workspace.exists()
