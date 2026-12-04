"""HttpTaskEvents: ITaskEventSource over the gateway's `/monitor/stream`, one answer that stays open."""
from __future__ import annotations

import http.client
import json
import urllib.error
import urllib.request
from collections.abc import Iterator

from ..live.interfaces import TaskEvent
from ..ports import GatewayError

SILENCE = 60.0          # the gateway speaks every 20 s, so a minute of nothing means the line is dead


class HttpTaskEvents:
    def __init__( self, base_url: str, token: str, timeout_seconds: float = SILENCE ) -> None:
        if not ( base_url.startswith( "https://" ) or base_url.startswith( "http://127.0.0.1" )):
            raise ValueError( "the gateway must be HTTPS (plain HTTP is allowed only on loopback)" )
        self._url, self._token, self._timeout = base_url.rstrip( "/" ) + "/monitor/stream", token, timeout_seconds

    def __repr__( self ) -> str:            # never show the token
        return f"HttpTaskEvents({ self._url!r })"

    def events( self, after: int | None ) -> Iterator[ TaskEvent | int ]:
        request = urllib.request.Request( self._url + ( "" if after is None else f"?after={ after }" ))
        request.add_header( "Authorization", f"Bearer { self._token }" )
        request.add_header( "User-Agent", "agent-bridge-live/1" )
        try:
            with urllib.request.urlopen( request, timeout=self._timeout ) as answer:
                for line in answer:
                    message = json.loads( line )
                    if message[ "type" ] == "task":
                        yield TaskEvent.model_validate( message )
                    else:
                        yield int( message[ "seq" ])
                    if message[ "type" ] == "bye":
                        return
            raise GatewayError( 0, "unreachable", "the stream ended without saying so" )
        except urllib.error.HTTPError as error:
            raise GatewayError( error.code, "http_error", str( error.reason or "" )) from None
        except ( OSError, http.client.HTTPException, ValueError ) as error:
            raise GatewayError( 0, "unreachable", str( error ) or type( error ).__name__ ) from None
