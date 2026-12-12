from types import SimpleNamespace

import pytest
from object_trace.adapters.sqlite_store import SqliteTraceStore
from object_trace.tracer import ObjectTracer

from machine_supervisor import adw


@pytest.mark.parametrize(("ok", "state", "expected"), [
    (True, "queued", "succeeded"),
    (False, "retryable_failure", "failed"),
])
def test_supervisor_operation_is_visible_under_its_adw_and_bridge_task(monkeypatch, tmp_path, ok, state, expected):
    store = SqliteTraceStore(tmp_path / "trace.db")
    monkeypatch.setattr(adw, "default_tracer", lambda: ObjectTracer(store))
    kit = SimpleNamespace(steps=SimpleNamespace(), catalog=SimpleNamespace(me=lambda: SimpleNamespace(name="SQMC")),
                          log=SimpleNamespace(quiet=lambda: None, line=lambda _: None))
    monkeypatch.setattr(adw, "Kit", lambda: kit)
    adw_id, run = adw.start("mailbox read", quiet=True, task_id="t_example")
    adw.finish(None, ok, "operation report", adw_id=adw_id, verified=False, state=state, trace=run.run_trace)
    obj = store.object(f"adw.run:{adw_id}")
    assert (obj.run_id, obj.task_id, obj.state) == (adw_id, "t_example", expected)
    assert obj.outputs == {"state": state, "verified": False, "retryable": not ok}
