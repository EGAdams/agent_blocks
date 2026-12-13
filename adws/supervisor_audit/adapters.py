"""Concrete probe, Gateway reader and report writer. Every one of them only reads, except the report file."""
from __future__ import annotations

import json
import socket
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from .models import MachineFacts, RequestFinding


class SshMachineProbe:
    """Pipes probe.py into the machine's python3; this machine is probed without SSH."""

    def __init__( self, machines: list[ dict ], script: Path, timeout: int = 90 ):
        self._machines = { m[ "name" ]: m for m in machines }
        self._script = script
        self._timeout = timeout

    def look( self, machine: str ) -> MachineFacts:
        entry = self._machines[ machine ]
        if entry[ "hostname" ].lower() == socket.gethostname().lower():
            argv = [ "python3", "-" ]
        else:
            ssh = entry[ "ssh" ]
            argv = [ "ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", "-p", str( ssh[ "port" ]),
                     f"{ ssh[ 'user' ] }@{ ssh[ 'host' ] }", "python3", "-" ]
        try:
            done = subprocess.run( argv, input = self._script.read_text(), capture_output = True,
                                   text = True, timeout = self._timeout )
            if done.returncode:
                return MachineFacts( machine = machine, reachable = False, error = done.stderr.strip()[ -300: ])
            return MachineFacts( machine = machine, reachable = True,
                                 facts = json.loads( done.stdout.strip().splitlines()[ -1 ]))
        except ( subprocess.TimeoutExpired, ValueError, IndexError ) as error:
            return MachineFacts( machine = machine, reachable = False, error = type( error ).__name__ )


class GatewayRequestSource:
    """GET only. A client token sees every request on the REST route; the token stays on this machine."""

    def __init__( self, base_url: str, token_file: Path ):
        self._base_url = base_url.rstrip( "/" )
        self._token_file = token_file

    def _get( self, path: str ) -> dict:
        request = urllib.request.Request( self._base_url + path, headers = {
            "Authorization": "Bearer " + self._token_file.read_text().strip(),
            "Accept": "application/json", "User-Agent": "supervisor-audit/1" })
        try:
            return self._read( request )
        except urllib.error.HTTPError as error:
            if error.code not in ( 408, 502, 503, 504 ):
                raise
        except ( urllib.error.URLError, TimeoutError ):
            pass
        # Reads can safely recover from a brief route loss without waiting for the next pass.
        time.sleep( 1 )
        return self._read( request )

    @staticmethod
    def _read( request: urllib.request.Request ) -> dict:
        with urllib.request.urlopen( request, timeout = 30 ) as response:
            return json.load( response )

    def summaries( self ) -> list[ dict ]:
        rows, cursor, seen = [], None, set()
        while True:
            path = "/requests" if cursor is None else "/requests?" + urllib.parse.urlencode({"cursor": cursor})
            page = self._get(path)
            rows.extend(page["requests"])
            cursor = page.get("next_cursor")
            if cursor is None:
                return rows
            if cursor in seen:
                raise ValueError("the Gateway returned the same request cursor twice")
            seen.add(cursor)

    def request( self, request_id: str ) -> dict:
        return self._get( "/requests/" + request_id )

    def open_requests( self ) -> list[ dict ]:
        # The list includes every active task and the newest terminal work.
        return self.summaries()


class JsonReportWriter:
    def __init__( self, folder: Path ):
        self._folder = folder

    def write( self, machines: list[ MachineFacts ], requests: list[ RequestFinding ]) -> str:
        self._folder.mkdir( parents = True, exist_ok = True )
        path = self._folder / f"{ datetime.now( timezone.utc ):%Y%m%dT%H%M%SZ}.json"
        path.write_text( json.dumps( { "machines": [ m.model_dump() for m in machines ],
                                       "requests": [ r.model_dump() for r in requests ] }, indent = 1 ))
        return str( path )
