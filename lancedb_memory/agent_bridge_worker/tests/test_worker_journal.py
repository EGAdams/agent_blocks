"""What the worker writes to its journal. Lives here, not beside the Machine
Supervisor, because `adw_bridge_worker` needs this environment's packages."""
from agent_bridge_worker.models import RunReport


def test_email_journal_does_not_echo_the_result():
    from adw_bridge_worker import describe, log_summary

    report = RunReport(task_id="example", agent="dad-email", state="succeeded", summary="private draft")
    assert "private draft" not in describe(report) and "private draft" not in log_summary(report)
    assert "succeeded" in describe(report)
