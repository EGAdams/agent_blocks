from pathlib import Path
from urllib.error import HTTPError, URLError

import pytest

from supervisor_audit.adapters import GatewayRequestSource


def test_inventory_reads_every_page(monkeypatch):
    source = GatewayRequestSource("https://example.invalid", Path("unused"))
    pages = {
        "/requests": {"requests": [{"request_id": "rq_first"}], "next_cursor": "rq_first"},
        "/requests?cursor=rq_first": {"requests": [{"request_id": "rq_last"}], "next_cursor": None},
    }
    monkeypatch.setattr(source, "_get", pages.__getitem__)
    assert source.open_requests() == [{"request_id": "rq_first"}, {"request_id": "rq_last"}]


def test_request_read_retries_a_transient_route_failure(tmp_path, monkeypatch):
    token = tmp_path / "token"
    token.write_text("test")
    source = GatewayRequestSource("https://example.invalid", token)
    calls = []

    def read(request):
        calls.append(request)
        if len(calls) == 1:
            raise URLError("network is unreachable")
        return {"request_id": "rq_first"}

    monkeypatch.setattr(source, "_read", read)
    monkeypatch.setattr("supervisor_audit.adapters.time.sleep", lambda _seconds: None)
    assert source.request("rq_first") == {"request_id": "rq_first"}
    assert len(calls) == 2 and calls[0] is calls[1] and calls[0].get_method() == "GET"


def test_request_read_leaves_permission_errors_unchanged(tmp_path, monkeypatch):
    token = tmp_path / "token"
    token.write_text("test")
    source = GatewayRequestSource("https://example.invalid", token)
    calls = []

    def refused(request):
        calls.append(request)
        raise HTTPError(request.full_url, 403, "forbidden", {}, None)

    monkeypatch.setattr(source, "_read", refused)
    with pytest.raises(HTTPError) as error:
        source.request("rq_first")
    assert error.value.code == 403 and len(calls) == 1
