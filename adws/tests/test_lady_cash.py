import os
from pathlib import Path
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from lady_cash import Chrome, Command, NAME
from lady_cash_agent import LadyCash
from agent_bridge_worker.models import OutcomeKind


class BrowserTests(unittest.TestCase):
    def setUp(self):
        self.task = SimpleNamespace(agent=NAME, workspace=NAME, sender="chatgpt-bridge",
                                    prompt='{"command":"home"}', operation="implement",
                                    approval_mode="workspace_write")
        self.control = Mock(return_value={"accepted": True})
        self.event = Mock()
        self.agent = LadyCash(self.event, self.control)

    def test_scope_and_input(self):
        for change in [dict(prompt='{"command":"home","url":"file:///"}'),
                       dict(prompt='{"command":"eval"}'), dict(sender="other"),
                       dict(workspace="dad-computer"), dict(approval_mode="read_only")]:
            task = SimpleNamespace(**(vars(self.task) | change))
            self.assertEqual(self.agent.run(task, None, None).kind, OutcomeKind.REFUSED)
        self.control.assert_not_called()

    def test_monitor(self):
        for error, state in [(None, "completed"), (TimeoutError(), "failed")]:
            self.control.side_effect = error
            out = self.agent.run(self.task, None, None)
            self.assertEqual([p["state"] for p in out.details["lifecycle"]], ["running", state])
            self.assertFalse(out.details["verified"])
        self.assertEqual(self.event.call_count, 4)

    @patch("lady_cash.subprocess.check_output")
    def test_center(self, output):
        chrome = Mock()
        chrome.call.side_effect = [{"targetInfos": [{"type": "page", "targetId": "a"}]},
                                   {"bounds": dict(width=584, height=446, left=28, top=17)}]
        output.return_value = '[{"success":true},{"success":true},{"success":true},{"success":true}]'
        self.assertEqual(Chrome.execute(chrome, Command(command="approved"))["rect"], [584,446,28,17])
        self.assertIn("gaps left current set 28", output.call_args.args[0][1])

    @unittest.skipUnless(os.getenv("LADY_CASH_E2E"), "isolated Chrome")
    def test_private_chrome(self):
        with tempfile.TemporaryDirectory() as tmp:
            browser = Chrome(Path(tmp), headless=True)
            try:
                time.sleep(1)
                def run(cmd):
                    return browser.execute(Command(command=cmd))
                self.assertIn("rect", run("status"))
                self.assertTrue(run("blank")["accepted"])
                time.sleep(.3)
                self.assertEqual(run("zoom-in")["scale"], 1.25)
                self.assertEqual(run("zoom-out")["scale"], 1)
                self.assertEqual(run("zoom-reset")["scale"], 1)
                for cmd in ("up", "down"):
                    self.assertTrue(run(cmd)["accepted"])
                self.assertFalse((Path(tmp) / "DevToolsActivePort").exists())
            finally:
                browser.call("Browser.close")
                browser.proc.wait(5)
                browser.pipe.close()
