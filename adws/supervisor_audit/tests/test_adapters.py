from pathlib import Path

from supervisor_audit.adapters import GatewayRequestSource


def test_inventory_reads_every_page(monkeypatch):
    source = GatewayRequestSource("https://example.invalid", Path("unused"))
    pages = {
        "/requests": {"requests": [{"request_id": "rq_first"}], "next_cursor": "rq_first"},
        "/requests?cursor=rq_first": {"requests": [{"request_id": "rq_last"}], "next_cursor": None},
    }
    monkeypatch.setattr(source, "_get", pages.__getitem__)
    assert source.open_requests() == [{"request_id": "rq_first"}, {"request_id": "rq_last"}]
