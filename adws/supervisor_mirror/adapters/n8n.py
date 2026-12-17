"""IN8n over this machine's own n8n. Two requests and no others: is it up, and here is one run."""
from __future__ import annotations

import urllib.error
import urllib.request

from ..interfaces import N8nUnavailable
from ..models import Beat

PATH = "machine-supervisor-run"
_DIRECT = urllib.request.build_opener(urllib.request.ProxyHandler({}))     # never by way of a proxy


class HttpN8n:
    def __init__(self, base: str, timeout: float = 15) -> None:
        self._base, self._timeout = base.rstrip("/"), timeout

    def alive(self) -> None:
        self._send(urllib.request.Request(f"{self._base}/healthz"))

    def post(self, beat: Beat) -> None:
        self._send(urllib.request.Request(f"{self._base}/webhook/{PATH}", method="POST",
                                          data=beat.model_dump_json().encode("utf-8"),
                                          headers={"Content-Type": "application/json"}))

    def _send(self, request: urllib.request.Request) -> None:
        try:
            with _DIRECT.open(request, timeout=self._timeout) as answer:
                answer.read(4096)
        except urllib.error.HTTPError as error:
            hint = " (is the workflow published?)" if error.code == 404 else ""
            raise N8nUnavailable(f"n8n answered {error.code} for {request.selector}{hint}") from error
        except OSError as error:                                 # URLError, a timeout, a dropped connection
            raise N8nUnavailable(f"n8n at {self._base} did not answer: {getattr(error, 'reason', error)}") from error
