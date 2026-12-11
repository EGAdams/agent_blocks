"""N8nResumeNotifier: resume one n8n Wait node by its webhook suffix.

Only resume URLs on the configured n8n base are ever called, so a request can't
turn the bridge into a way of POSTing anywhere else. A refusal (n8n not yet
waiting on that node) is a False, and the bridge tries again later.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from urllib.parse import urlsplit, urlunsplit


class N8nResumeNotifier:
    """Implements IResumeNotifier."""

    def __init__( self, n8n_base: str, timeout: float = 10 ):
        base = urlsplit( n8n_base )
        self._origin = ( base.scheme, base.netloc )
        self._timeout = timeout

    def allowed( self, resume_url: str ) -> bool:
        parts = urlsplit( resume_url )
        return ( parts.scheme, parts.netloc ) == self._origin and parts.path.startswith( "/webhook-waiting/" )

    def deliver( self, resume_url: str, suffix: str, body: dict ) -> bool:
        if not self.allowed( resume_url ):
            return False
        parts = urlsplit( resume_url )             # any query n8n put on the URL (a signature) is kept
        target = urlunsplit(( parts.scheme, parts.netloc, f"{ parts.path.rstrip( '/' )}/{ suffix }",
                              parts.query, "" ))
        request = urllib.request.Request( target,
                                          data=json.dumps( body ).encode(), method="POST",
                                          headers={ "Content-Type": "application/json" })
        try:
            with urllib.request.urlopen( request, timeout=self._timeout ) as reply:
                return 200 <= reply.status < 300
        except ( urllib.error.URLError, OSError, ValueError ):
            return False
