import sys
from types import SimpleNamespace
from urllib.error import HTTPError, URLError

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


def _kit(**parts):
    return SimpleNamespace(steps=SimpleNamespace(), catalog=SimpleNamespace(me=lambda: SimpleNamespace(name="SQMC")),
                           log=SimpleNamespace(quiet=lambda: None, line=lambda _: None), **parts)


@pytest.fixture
def store(monkeypatch, tmp_path):
    made = SqliteTraceStore(tmp_path / "trace.db")
    monkeypatch.setattr(adw, "default_tracer", lambda: ObjectTracer(made))
    monkeypatch.setattr(sys, "excepthook", lambda *_: None)
    return made


def _raiser(error):
    def run():
        raise error
    return SimpleNamespace(run=run)


def test_an_uncaught_exception_ends_the_run_in_the_trace(monkeypatch, store):
    monkeypatch.setattr(adw, "Kit", _kit)
    adw_id, _ = adw.start("followup", quiet=True)
    try:
        raise ValueError("broken answer")
    except ValueError as error:
        sys.excepthook(type(error), error, error.__traceback__)
    obj = store.object(f"adw.run:{adw_id}")
    assert (obj.state, obj.error["type"], obj.outputs["state"]) == ("failed", "ValueError", "permanent_failure")


@pytest.mark.parametrize("script", ["adw_machine_followup", "adw_machine_escalations"])
def test_a_bridge_that_cannot_be_reached_is_a_retryable_failure_and_not_a_crash(monkeypatch, store, capsys, script):
    module = __import__(script)
    offline = _raiser(URLError("Temporary failure in name resolution"))
    kit = _kit(followup=offline, escalation_mail=offline)
    monkeypatch.setattr(adw, "Kit", lambda: kit)
    monkeypatch.setattr(module, "Kit", lambda: kit, raising=False)
    assert module.main() == 1
    assert "name resolution" in capsys.readouterr().out
    assert kit.run_trace.object.state == "failed"
    assert kit.run_trace.object.outputs == {"state": "unreachable", "verified": False, "retryable": True}


def test_a_refusal_by_the_gateway_is_not_called_unreachable(monkeypatch, store):
    import adw_machine_escalations as module
    kit = _kit(escalation_mail=_raiser(HTTPError("https://gateway", 401, "Unauthorized", {}, None)))
    monkeypatch.setattr(adw, "Kit", lambda: kit)
    monkeypatch.setattr(module, "Kit", lambda: kit)
    with pytest.raises(HTTPError):
        module.main()
    assert not kit.run_trace.done                        # the crash hook ends it as the process goes down


def test_a_quiet_escalation_pass_is_not_a_run(monkeypatch, store):
    import adw_machine_escalations as module
    kit = _kit(escalation_mail=SimpleNamespace(run=lambda: ""))
    monkeypatch.setattr(module, "Kit", lambda: kit)
    assert module.main() == 0 and not hasattr(kit, "run_trace")
