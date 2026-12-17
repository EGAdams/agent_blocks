#!/usr/bin/env python3
"""Cashy Dad's local/Post Office entry point. Reads one JSON request on stdin."""
from __future__ import annotations

import socket
import sys
import time
from pathlib import Path
from typing import Literal
from urllib.parse import quote

from pydantic import BaseModel, ConfigDict, ValidationError

from browser_workflows.errors import BrowserWorkflowError

from cashy.dad_chrome import DadChromeError, UbuntuChrome

HOST = "dadscomputer"
SESSION = "cashy-dad"
READY_TITLE = "Cashy Dad synthetic page"


class Request( BaseModel ):
    model_config = ConfigDict( extra="forbid" )

    cashy: Literal[ "status", "probe" ]
    machine: Literal[ "DAD", "dadscomputer" ]
    session: Literal[ "cashy-dad" ]


def run( raw: str ) -> str:
    if socket.gethostname().lower() != HOST:
        return "REFUSED: cashy-dad is bound to dadscomputer."
    if len( raw ) > 4096:
        return "REFUSED: Cashy Dad request is too long."
    try:
        request = Request.model_validate_json( raw )
    except ValidationError:
        return "REFUSED: use cashy status or probe with machine DAD and session cashy-dad. Live sign-in is unavailable."
    chrome = UbuntuChrome()
    prefix = "DAD dadscomputer session cashy-dad"
    try:
        if request.cashy == "status":
            return f"DONE: { prefix }; { chrome.version() } binary found; headless; live sign-in unavailable."
        sys.path.insert( 1, str( Path( __file__ ).resolve().parents[ 1 ] / "lancedb_memory" ))
        from cashy.kit import CashyKit
        from cdp_browser.targets import HttpTargetDirectory, LoopbackOnly

        with chrome.session() as ( endpoint, workspace ):
            targets = HttpTargetDirectory( LoopbackOnly())
            page = targets.open_page( endpoint, "data:text/html," + quote( f"<title>{ READY_TITLE }</title><h1>{ READY_TITLE }</h1>" ))
            kit = CashyKit( port=endpoint.port, db_path=workspace / "cashy.db", data_dir=workspace, transfers_file=workspace / "transfers.txt", observers=[] )
            browser = kit.connection.attach( page.id, [] )
            try:
                verified = False
                deadline = time.monotonic() + 3
                while browser.target_id == page.id and time.monotonic() < deadline:
                    if browser.body_text().strip() == READY_TITLE:
                        verified = True
                        break
                    time.sleep( 0.1 )
            finally:
                browser.release()
            if not verified:
                return "REFUSED: synthetic page could not be verified."
        return f"DONE: { prefix }; Chrome started; synthetic page verified."
    except DadChromeError as exc:
        return f"REFUSED: { prefix }; { exc }"
    except OSError:
        return f"REFUSED: { prefix }; local Chrome runtime unavailable."
    except BrowserWorkflowError:
        return f"REFUSED: { prefix }; browser probe failed."


if __name__ == "__main__":
    try:
        verdict = run( sys.stdin.read( 4097 ))
    except Exception:
        # The Post Office receives only a verdict. Internal errors may carry page or request data.
        verdict = "REFUSED: Cashy Dad diagnostic failed."
    print( verdict )
    sys.exit( 0 if verdict.startswith( "DONE:" ) else 1 )
