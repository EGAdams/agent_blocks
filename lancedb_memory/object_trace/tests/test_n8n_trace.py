import json
import sqlite3
from contextlib import closing

from object_trace.adapters.n8n_history import read_executions
from object_trace.adapters.n8n_trace import record_execution
from object_trace.adapters.sqlite_store import SqliteTraceStore
from object_trace.service import InspectionApp

WORKFLOW = "CL9iw2NZ1ZtLzLQi"
RUN = "n8n:bati:19"
START = "2026-12-14T12:13:05.000+00:00"


def log(directory, name, event, at, node_type="httpRequest", workflow=WORKFLOW):
    path = directory / "n8nEventLog.log"
    data = {"eventName": f"n8n.node.{event}", "id": f"{name}-{event}-{at}",
            "ts": f"2026-12-14T12:13:{at:06.3f}+00:00",
            "payload": {"executionId": "19", "workflowId": workflow, "nodeName": name,
                        "nodeType": f"n8n-nodes-base.{node_type}", "secret": "sensitive content"}}
    with path.open("a") as file:
        file.write(json.dumps(data) + "\n")


def test_the_same_execution_shows_live_wait_then_the_original_adw_id(tmp_path):
    with closing(sqlite3.connect(tmp_path / "database.sqlite")) as db:
        db.executescript("""
            CREATE TABLE execution_entity (id, workflowId, startedAt, stoppedAt, status, deletedAt);
            CREATE TABLE execution_data (executionId, data);
        """)
        db.execute("INSERT INTO execution_entity VALUES (19, ?, ?, ?, 'waiting', NULL)",
                   (WORKFLOW, START, None))
        db.commit()
        log(tmp_path, "Wait for Person", "started", 5.01, "wait")
        log(tmp_path, "Wait for Person", "finished", 5.02, "wait")
        log(tmp_path, "Unlisted bank workflow", "started", 5.03, workflow="not-allowlisted")
        app = InspectionApp(tmp_path / "trace.db", None, None, build="test")
        with closing(SqliteTraceStore(app.db)) as store:
            execution, = read_executions(tmp_path, [WORKFLOW], 0)
            record_execution(store, "BATI", execution)
            _, _, raw = app.handle("/api/adw-sequence", {"run": [RUN]})
            page = json.loads(raw)
            assert [event["kind"] for event in page["events"] if event["phase_id"]] == ["phase_start", "waiting"]
            assert next(event for event in page["events"] if event["kind"] == "waiting")["phase_name"] == "Wait for Person"

            db.execute("UPDATE execution_entity SET stoppedAt = ?, status = 'success'",
                       ("2026-12-14T12:13:08.900+00:00",))
            # Flatted n8n result, with a safe ADW ID and private input/output that must stay local.
            flat = [{"resultData": "1"}, {"runData": "2"}, {"logged_in": "3"}, ["4"],
                    {"startTime": 1797250388000, "executionTime": 120, "data": "5"}, {"main": "6"},
                    ["7"], ["8"], {"json": "9"}, {"adw_id": "10", "state": "11", "url": "12"},
                    "cf41f0eb", "ready", "https://private.example/account"]
            db.execute("INSERT INTO execution_data VALUES (19, ?)", (json.dumps(flat),))
            db.commit()
            log(tmp_path, "Wait for Person", "started", 7.8, "wait")
            log(tmp_path, "Wait for Person", "finished", 7.9, "wait")
            log(tmp_path, "logged_in", "started", 8.0)
            log(tmp_path, "logged_in", "finished", 8.12)
            execution, = read_executions(tmp_path, [WORKFLOW], 0)
            assert [node.name for node in execution.nodes] == ["Wait for Person", "logged_in"]
            assert execution.nodes[1].adw_id == "cf41f0eb"
            record_execution(store, "BATI", execution)
            counts = store.counts()
            record_execution(store, "BATI", execution)
            assert store.counts() == counts
            _, _, raw = app.handle("/api/adw-sequence", {"run": [RUN], "after": [str(page["cursor"])]})
            assert b"cf41f0eb" in raw
            assert b"private.example" not in raw and b"sensitive content" not in raw
            page = json.loads(raw)
            assert page["runs"][0]["status"] == "success"
            assert [e["phase_name"] for e in page["events"] if e["kind"] == "phase_end"] == [
                "Wait for Person", "logged_in"]


def test_every_listed_workflow_is_accepted_and_an_unlisted_one_is_refused():
    import pytest
    from pydantic import ValidationError
    from object_trace.adapters.n8n_history import ALLOWED, Execution

    assert "CsBofaStmtBATI01" in ALLOWED
    assert "AdwObserverBATI1" in ALLOWED
    for workflow in ALLOWED:
        Execution(execution_id=1, workflow_id=workflow, started=1.0, state="succeeded", nodes=[])
    with pytest.raises(ValidationError):
        Execution(execution_id=1, workflow_id="not-allowlisted", started=1.0, state="succeeded", nodes=[])


def test_a_statement_download_shows_its_task_status_as_the_outcome(tmp_path):
    from object_trace.adapters.n8n_history import _saved_nodes

    flat = [{"resultData": "1"}, {"runData": "2"}, {"get_statement": "3"}, ["4"],
            {"startTime": 1797250388000, "executionTime": 120, "data": "5"}, {"main": "6"},
            ["7"], ["8"], {"json": "9"}, {"adw_id": "10", "state": "11", "task_status": "12", "path": "13"},
            "af2eebd8", "signed_in", "completed", "/private/statement.pdf"]
    node, = _saved_nodes(json.dumps(flat))
    assert (node.adw_id, node.outcome) == ("af2eebd8", "completed")


def test_a_manual_observer_run_stuck_in_its_trigger_shows_as_a_running_step(tmp_path):
    workflow = "AdwObserverBATI1"
    with closing(sqlite3.connect(tmp_path / "database.sqlite")) as db:
        db.executescript("""
            CREATE TABLE execution_entity (id, workflowId, startedAt, stoppedAt, status, deletedAt);
            CREATE TABLE execution_data (executionId, data);
        """)
        db.execute("INSERT INTO execution_entity VALUES (602, ?, ?, NULL, 'running', NULL)", (workflow, START))
        db.commit()
    log(tmp_path, "ADW metadata", "started", 5.01, "sseTrigger", workflow=workflow)
    path = tmp_path / "n8nEventLog.log"
    path.write_text(path.read_text().replace('"executionId": "19"', '"executionId": "602"'))
    execution, = read_executions(tmp_path, [workflow], 0)
    assert execution.state == "running"
    assert [(node.name, node.state, node.ended) for node in execution.nodes] == [("ADW metadata", "running", None)]
