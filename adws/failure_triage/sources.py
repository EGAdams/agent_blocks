"""IFailureSource adapters, both read-only: the post office's failed envelopes are opened for reading and nothing
else, and the gateway's failures are read with GET under the monitor token, which can change nothing."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from .interfaces import IMonitorFeed
from .models import Failure


def _when( value: str | None, fallback: float ) -> datetime:
    if value:
        try:
            parsed = datetime.fromisoformat( value.replace( "Z", "+00:00" ))
            return parsed if parsed.tzinfo else parsed.replace( tzinfo=timezone.utc )
        except ValueError:
            pass
    return datetime.fromtimestamp( fallback, tz=timezone.utc )


class FailedMailboxSource:
    """Every request in `mailboxes/<agent>/inbox/failed/`. The envelope carries agent, error and request,
    which is everything triage needs; the mechanic's cases and the Bridge supervisor state carry less."""
    name = "failed-mailboxes"

    def __init__( self, mailboxes: Path ) -> None:
        self._root = mailboxes
        self.unreadable: list[ str ] = []

    def read( self ) -> list[ Failure ]:
        self.unreadable = []
        found: list[ Failure ] = []
        for path in sorted( self._root.glob( "*/inbox/failed/*.json" )):
            try:
                data = json.loads( path.read_text())
                if data.get( "kind", "request" ) != "request":
                    continue
                found.append( Failure(
                    task_id=str( data[ "id" ]), agent=str( data[ "recipient" ]), sender=str( data.get( "sender", "" )),
                    task_type=str( data.get( "task_type", "" )), error=str( data.get( "error" ) or "(no error recorded)" ),
                    failed_at=_when( data.get( "completed_at" ), path.stat().st_mtime ),
                    request=str( data.get( "text", "" ))[ :200 ],
                    bridge_task_id=str(( data.get( "context" ) or {}).get( "bridge_task_id", "" ))))
            except ( OSError, ValueError, KeyError ) as exc:
                self.unreadable.append( f"{ path.name }: { type( exc ).__name__ }" )
        return found


class HttpMonitorFeed:
    """IMonitorFeed over HTTPS with the gateway's read-only monitor token (the one Bridge Live reads with)."""
    USER_AGENT = "failure-triage/1"        # the host's mod_security answers 406 to a request with none

    def __init__( self, base_url: str, token: str, timeout_seconds: float = 30.0 ) -> None:
        if not ( base_url.startswith( "https://" ) or base_url.startswith( "http://127.0.0.1" )):
            raise ValueError( "the gateway must be HTTPS (plain HTTP is allowed only on loopback)" )
        self._base, self._token, self._timeout = base_url.rstrip( "/" ), token, timeout_seconds

    def __repr__( self ) -> str:            # never show the token
        return f"HttpMonitorFeed({ self._base!r })"

    def get( self, path: str, query: dict[ str, str ]) -> dict:
        import urllib.error
        import urllib.parse
        import urllib.request
        request = urllib.request.Request( self._base + path + ( "?" + urllib.parse.urlencode( query ) if query else "" ))
        request.add_header( "Authorization", f"Bearer { self._token }" )
        request.add_header( "User-Agent", self.USER_AGENT )
        try:
            with urllib.request.urlopen( request, timeout=self._timeout ) as answer:
                return json.loads( answer.read().decode( "utf-8" ))
        except urllib.error.HTTPError as error:
            raise OSError( f"the gateway answered { error.code }" ) from None
        except ValueError as error:
            raise OSError( f"the gateway's answer was not JSON ({ error })" ) from None


class GatewayFailureSource:
    """Every task that failed on the Star Trek Bridge, and every submit a prompt contract refused, from the gateway's
    `GET /monitor/failures`. Read-only. Failures before `since` (the day this source was installed) are history and
    are never read, so the first pass does not route or mail a week of old failures; past that, the window is the
    last `days`, so a gateway cluster's count is its failures in that window."""
    name  = "gateway"
    PAGES = 5

    def __init__( self, feed: IMonitorFeed, since: int, now: float, days: float = 7 ) -> None:
        self._feed, self._since, self._now, self._days = feed, since, now, days
        self.unreadable: list[ str ] = []

    def read( self ) -> list[ Failure ]:
        self.unreadable = []
        since = max( self._since, int( self._now - self._days * 86400 ))
        seen: dict[ str, Failure ] = {}
        for _ in range( self.PAGES ):
            page = self._feed.get( "/monitor/failures", { "since": str( since ), "limit": "200" })
            for record in page.get( "failures", []):
                try:
                    failure = self._failure( record )
                    seen[ failure.task_id ] = failure
                except ( KeyError, TypeError, ValueError ) as exc:
                    self.unreadable.append( f"gateway record: { type( exc ).__name__ }" )
            if page.get( "complete", True ):
                break
            # both lists come oldest first and capped: restart at the earlier of their two newest times
            newest = {}
            for record in page.get( "failures", []):
                group = "contract" if record.get( "kind" ) == "prompt_contract" else "task"
                newest[ group ] = max( newest.get( group, 0 ), int( record.get( "failed_at" ) or 0 ))
            nxt = min( newest.values()) if newest else since
            if nxt <= since:
                self.unreadable.append( "gateway: more failures than one page holds in one second; some were not read" )
                break
            since = nxt
        return list( seen.values())

    @staticmethod
    def _failure( r: dict ) -> Failure:
        notice = r.get( "notice" ) or {}
        later  = r.get( "later_success" ) or {}
        ident  = r.get( "task_id" ) or notice.get( "alert_id" )
        if not ident:
            raise ValueError( "no task or alert id" )
        return Failure(
            task_id=str( ident ), agent=str( r[ "agent" ] or "(none)" ), sender=str( r.get( "client" ) or "" ),
            task_type=str( r.get( "operation" ) or "" ), error=str( r.get( "error" ) or "(no error recorded)" ),
            failed_at=datetime.fromtimestamp( int( r[ "failed_at" ]), tz=timezone.utc ),
            bridge_task_id=str( r.get( "task_id" ) or "" ), source="gateway", kind=str( r.get( "kind" ) or "" ),
            machine=str( r.get( "machine" ) or "" ), workspace=str( r.get( "workspace" ) or "" ),
            action=str( r.get( "recommended_action" ) or "" ), notice=str( notice.get( "state" ) or "" ),
            resolved_task=str( later.get( "task_id" ) or "" ),
            resolved_at=datetime.fromtimestamp( int( later[ "completed_at" ]), tz=timezone.utc ) if later.get( "completed_at" ) else None )
