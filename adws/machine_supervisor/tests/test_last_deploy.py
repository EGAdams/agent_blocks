"""The failed-deployment check, over ledger lines written here."""
import datetime as dt
import json

from machine_supervisor.checks.last_deploy import unfinished

NOW = dt.datetime(2026, 12, 4, 21, 0, tzinfo=dt.timezone.utc)


def row(minutes_ago, ok, project="dashboard", operation="deploy", line="checks failed"):
    at = (NOW - dt.timedelta(minutes=minutes_ago)).isoformat()
    return json.dumps({"at": at, "adw_id": "abcd1234", "project": project, "operation": operation, "ok": ok, "line": line})


def test_a_deployment_left_failed_is_reported_with_its_reason():
    found = unfinished([row(300, True), row(60, False)], NOW)
    assert len(found) == 1 and "dashboard" in found[0] and "checks failed" in found[0]


def test_a_later_success_clears_it_and_reading_the_ledger_does_not():
    assert unfinished([row(60, False), row(40, True)], NOW) == []
    assert len(unfinished([row(60, False), row(40, True, operation="status")], NOW)) == 1


def test_one_still_being_worked_on_refused_or_old_is_not_a_failure():
    assert unfinished([row(5, False)], NOW) == []
    assert unfinished([row(60, False, line="refused: say what is being deployed")], NOW) == []
    assert unfinished([row(60 * 24 * 8, False)], NOW) == []
    assert unfinished(["{half a li"], NOW) == []
