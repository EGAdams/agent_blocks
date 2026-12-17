"""Run directly for the local benchmark. Never open the real console."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

import dad_diagnostics as d
from agent_bridge_worker.tests.test_computer_status_agent import task, Commands, Clock, DAD
from agent_bridge_worker.computer_status_agent import ComputerStatusAgent


def invoke(command="uptime", display=None, event=None, **extra):
    agent = d.DadDiagnostics(ComputerStatusAgent(Commands(), Clock(), DAD), "test-worker-credential",
                             display or Mock(return_value=22), event)
    prompt = json.dumps(dict(computer="diagnostic", machine="DAD", command=command, **extra))
    return agent.run(task(prompt), Path.cwd(), lambda: "continue")


class DiagnosticTests(unittest.TestCase):
    def test_refuses_input_and_keeps_status(self):
        with patch.object(d, "capture") as run:
            for value in ("id", "df -h ", "uptime; id", ["df", "-h"], "lsblk\n"):
                assert invoke(value).kind == "refused"
            assert invoke(argv=[]).kind == "refused"
            run.assert_not_called()
        agent = d.DadDiagnostics(ComputerStatusAgent(Commands(), Clock(), DAD), "")
        result = agent.run(task('{"computer":"status","machine":"DAD"}'), Path.cwd(), lambda: "continue")
        assert result.kind == "succeeded"


    def test_safe_shared_output(self):
        for raw in (b"test-worker-credential", b"password=x", b"\x1b[H", b"l_" + b"0" * 40):
            display = Mock(return_value=20)
            with patch.object(d, "capture", return_value=(0, raw, 1, "")):
                result = invoke(display=display)
            assert result.body == result.details["output"] == "[output withheld]\n"
            display.assert_called_once_with("uptime", result.body)


    def test_display_failure_keeps_exit_status(self):
        with patch.object(d, "capture", return_value=(2, b"failed", 1, "")):
            result = invoke(display=Mock(side_effect=PermissionError))
        assert result.details["exit_status"] == 2 and result.details["tty_bytes"] is None
        assert result.body == "failed\n"


    def test_limits(self):
        for code, reason in (("print('x'*9000)", "output limit"), ("import time; time.sleep(5)", "timeout")):
            with patch.dict(d.COMMANDS, uptime=(sys.executable, "-c", code)), patch.object(d, "TIMEOUT", .25):
                result = invoke()
            assert result.details["error"] == reason and len(result.body) < 100


    def test_lifecycle_events(self):
        for script, expected in [
            ("print('ok')", ["running", "running", "completed"]),
            ("import os, signal; os.kill(os.getpid(), signal.SIGSTOP)", ["running", "stopped", "failed"]),
            ("print('Password: private-marker')", ["running", "running", "waiting for input", "failed"]),
        ]:
            events = []
            with patch.dict(d.COMMANDS, uptime=(sys.executable, "-c", script)), patch.object(d, "TIMEOUT", .5):
                result = invoke(event=lambda task, kind, msg: events.append(json.loads(msg)))
            self.assertEqual(events, result.details["lifecycle"])
            self.assertEqual([e["state"] for e in events], expected)
            self.assertGreater(result.details["pid"], 0)
            self.assertIsNotNone(result.details["exit_status"])
            self.assertGreaterEqual(events[-1]["elapsed_ms"], events[0]["elapsed_ms"])
            self.assertNotIn("private-marker", str(result.details))
            self.assertNotIn("private-marker", str(events))

    def test_redraw(self):
        with patch.object(d.tty, "console_login", return_value=1), patch.object(d.tty, "mirror") as mirror:
            d.redraw("df -h", "abc\n")
        mirror.assert_called_once_with(1, d.tty.CLEAR + (d.PROMPT + b"\r\n") * 2 +
                                       d.PROMPT + b"df -h\r\nabc\r\n" + d.PROMPT)


if __name__ == "__main__":
    def simulate(login, frame):
        return len(d.tty.format_display(frame, columns=80))

    with patch.object(d.tty, "console_login", return_value=1), patch.object(d.tty, "mirror", simulate):
        for command in d.COMMANDS:
            results = [invoke(command, d.redraw).details for _ in range(10)]
            print(command, {r["exit_status"] for r in results}, {r["error"] for r in results},
                  [(key, max(r[key] or 0 for r in results)) for key in ("first_output_ms", "total_ms")])
