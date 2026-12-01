"""Read-only service-boundary acceptance Command; responses' private bodies are never read."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from urllib.error import HTTPError
from urllib.request import urlopen


from .operations import Step


from .models import HttpProbeResult
from .interfaces import IHttpStatusProbe


class UrlStatusProbe:
    def status(self, label: str, url: str) -> HttpProbeResult:
        try:
            with urlopen(url, timeout=4) as response:
                return HttpProbeResult(label=label, status=response.status)
        except HTTPError as error:
            return HttpProbeResult(label=label, status=error.code)
        except OSError as error:
            return HttpProbeResult(label=label, status=0, transport_error=type(error).__name__)


class IsolationCheck:
    def __init__(self, probe: IHttpStatusProbe, private: dict[str, str], own: dict[str, str]):
        self._probe, self._private, self._own = probe, private, own

    def steps(self) -> list[Step]:
        def verify(context):
            all_checks = {**self._private, **self._own}
            with ThreadPoolExecutor(max_workers=10) as pool:
                results = list(pool.map(lambda item: self._probe.status(*item), all_checks.items()))
            context['data'] = {'checks': [r.model_dump() for r in results]}
            failed = [r.label for r in results if (r.status != 200 if r.label in self._own
                                                  else r.status not in (0, 401, 403, 404))]
            if failed:
                raise RuntimeError('service isolation failed: ' + ', '.join(failed))
            context['line'] = f'{len(self._private)} private endpoints denied; {len(self._own)} Dad endpoints healthy'
            return context['line']
        return [Step('verify_service_boundaries', 'Check private services are denied and Dad Notes are healthy; never read private bodies.', verify)]
