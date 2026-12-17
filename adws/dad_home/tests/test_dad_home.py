"""Offline: no ADW run, no service, no network. `python -m unittest dad_home.tests.test_dad_home` from adws/."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from dad_home.kit import Kit, Settings
from dad_home.models import Answer
from dad_home.operations import catalog
from dad_home.sources import PcMonitorSource, SshConnectionsSource, WorkerQueueSource
from dad_home.stores import FileNoteStore, JsonPlanStore
from dad_home.web.server import App


def test_failed_adw_finishes_the_run():
    from dad_home.adw import run_steps

    with (patch("dad_home.adw.SssfConfigLoader"),
          patch("dad_home.adw.SessionRunFactory") as factory,
          patch("dad_home.adw.ManualContextPhaseExecutor") as executor):
        run = factory.return_value.create.return_value
        run.adw_id = "test-run"
        executor.return_value.execute.side_effect = RuntimeError("note operation failed")
        answer = run_steps([Mock()], {})
    assert not answer.ok
    run.finish.assert_called_once_with(accepted=False, reason="RuntimeError: note operation failed")


class FakeRunner:
    def __init__(self, outputs):
        self.outputs = outputs

    def run(self, args, timeout=15.0):
        return 0, self.outputs.get(" ".join(args), "")


class FakeTranscriber:
    def transcribe(self, audio):
        return "hello there"


class FakeAdws:
    def __init__(self, ok=True):
        self.calls, self.ok = [], ok

    def run(self, name, args):
        self.calls.append((name, args))
        return Answer(ok=self.ok, line="done", adw_id="abc12345")


class Base(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.notes = FileNoteStore(self.root / "notes")
        self.plan = JsonPlanStore(self.root / "plan.json")

    def app(self, adws=None):
        sources = {"monitor": PcMonitorSource(sample_seconds=0.01)}
        from dad_home.activity import TaskActivity
        kit = Kit(Settings(home=self.root), None, sources, self.notes, self.plan, {}, TaskActivity(self.root, self.root))
        return App(kit, adws or FakeAdws(), {"localhost"}, "http://127.0.0.1:1", "http://127.0.0.1:1")


class Stores(Base):
    def test_note_save_keeps_the_previous_copy(self):
        note = self.notes.create("A")
        self.notes.save(note.model_copy(update={"text": "one"}))
        self.notes.save(note.model_copy(update={"text": "two"}))
        self.assertEqual(self.notes.list()[0].text, "two")
        self.assertIn('"one"', (self.root / "notes" / f"{note.note_id}.previous").read_text())

    def test_plan_moves_between_states_and_refuses_an_unknown_state(self):
        item = self.plan.add("thing", "current")
        self.assertEqual(self.plan.move(item.item_id, "completed").state, "completed")
        with self.assertRaises(ValueError):
            self.plan.move(item.item_id, "later")
        self.assertEqual(self.plan.list()[0].state, "completed")

    def test_operations_run_step_by_step(self):
        (self.root / "a.audio").write_bytes(b"x")
        operations = catalog({}, self.notes, self.plan, FakeTranscriber(), self.root, None)
        context = {"args": {"audio": "../../a.audio"}}
        for step in operations["transcribe"].steps():
            step.act(context)
        self.assertEqual(context["data"], {"text": "hello there"})
        with self.assertRaises(ValueError):
            operations["note"].steps()[0].act({"args": {"note_id": "../x"}})


class Pages(Base):
    def test_queue_shows_names_and_never_contents(self):
        box = self.root / "po/mailboxes/dad-codex/inbox/new"
        box.mkdir(parents=True)
        (box / "task1.json").write_text("SECRET")
        data = WorkerQueueSource(self.root / "po", self.root / "none").read()
        self.assertEqual(data.tables[0].rows[0][:4], ["Post office", "dad-codex", "queued", "task1"])
        self.assertNotIn("SECRET", data.model_dump_json())

    def test_ssh_directions(self):
        runner = FakeRunner({"ss -Htn state established": "0 0 100.1.1.1:22 100.2.2.2:5000\n0 0 10.0.0.1:41000 10.0.0.9:22\n"})
        rows = SshConnectionsSource(runner, self.root / "config").read().tables[0].rows
        self.assertEqual([r[0] for r in rows], ["Incoming", "Outgoing"])

    def test_monitor_reads_this_machine(self):
        data = PcMonitorSource(sample_seconds=0.01).read()
        self.assertEqual([g.name for g in data.gauges], ["CPU", "RAM", "Hard drive"])


class Web(Base):
    def test_writes_need_the_header_a_known_host_and_a_known_operation(self):
        adws = FakeAdws()
        app = self.app(adws)
        self.assertEqual(app.post("localhost", False, "/dad/api/op/plan", b"{}").status, 403)
        self.assertEqual(app.post("evil.example", True, "/dad/api/op/plan", b"{}").status, 403)
        self.assertEqual(app.post("localhost", True, "/dad/api/op/install", b"{}").status, 404)
        self.assertEqual(adws.calls, [])
        self.assertEqual(app.post("localhost:8800", True, "/dad/api/op/plan", b"{}").status, 200)
        self.assertEqual(app.get("evil.example", "/dad/api/notes", "").status, 421)

    def test_only_a_traced_page_read_is_an_adw(self):
        adws = FakeAdws()
        app = self.app(adws)
        self.assertTrue(json.loads(app.get("localhost", "/dad/api/page/monitor", "").body)["ok"])
        self.assertEqual(adws.calls, [])
        app.get("localhost", "/dad/api/page/monitor", "trace=1")
        self.assertEqual(adws.calls, [("monitor", {})])

    def test_a_failed_transcription_keeps_the_recording(self):
        self.app(FakeAdws(ok=False)).post("localhost", True, "/dad/api/transcribe", b"audio")
        self.assertEqual(len(list((self.root / "audio").iterdir())), 1)
        self.app(FakeAdws()).post("localhost", True, "/dad/api/transcribe", b"audio")
        self.assertEqual(len(list((self.root / "audio").iterdir())), 1)


if __name__ == "__main__":
    unittest.main()


class AllowedHostsTest(unittest.TestCase):
    """After a reboot the service starts before Tailscale is up. It must still learn its own name later."""

    def test_a_name_not_known_at_start_is_learned_on_a_later_request(self):
        from dad_home.service import AllowedHosts
        answers = ["", "", "dads.example.ts.net"]
        hosts = AllowedHosts(lambda: answers.pop(0) if answers else "dads.example.ts.net")
        self.assertIn("127.0.0.1", hosts)
        self.assertNotIn("dads.example.ts.net", hosts)       # Tailscale still down
        self.assertIn("dads.example.ts.net", hosts)
        self.assertNotIn("evil.example.com", hosts)
        self.assertNotIn("", hosts)


class DebuggerReleaseTest(unittest.TestCase):
    """Putting a reviewed sequence-diagram build live: refused, installed, or put back."""

    def setUp(self):
        from dad_home.debugger_release import FILES, DebuggerRelease
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.staged, self.live, self.backups = root / "staged", root / "live", root / "backups"
        for folder, text in ((self.staged, "new"), (self.live, "old")):
            folder.mkdir()
            for name in FILES:
                (folder / name).write_text(f"{text} {name}")
        self.ran, self.healthy = [], True

        class Runner:
            def run(inner, args, timeout):
                self.ran.append(args)
                return (1, "tests failed") if self.tests_fail and args[-1].endswith(".py") else (0, "")

        def fetch(url):
            if not self.healthy:
                raise OSError("down")
            if url.endswith("/api/health"):
                return b'{"ok": true}'
            return (self.live / url.rsplit("/", 1)[1]).read_bytes()

        self.tests_fail = False
        self.release = DebuggerRelease(Runner(), self.staged, self.live, self.backups, fetch, wait=lambda s: None)

    def tearDown(self):
        self.tmp.cleanup()

    def run_steps(self):
        context = {}
        for step in self.release.steps():
            step.act(context)
        return context

    def texts(self):
        return sorted(p.read_text().split()[0] for p in self.live.iterdir())

    def test_installs_the_staged_build_and_keeps_the_old_one(self):
        context = self.run_steps()
        self.assertEqual(self.texts(), ["new", "new"])
        self.assertIn("live", context["line"])
        kept = next(self.backups.iterdir())
        self.assertTrue((kept / "adw-run-sequence.js").read_text().startswith("old"))
        self.assertIn(["systemctl", "--user", "restart", "object-inspector.service"], self.ran)

    def test_failing_checks_change_nothing(self):
        self.tests_fail = True
        with self.assertRaises(RuntimeError):
            self.run_steps()
        self.assertEqual(self.texts(), ["old", "old"])

    def test_a_missing_staged_file_changes_nothing(self):
        (self.staged / "adw-run-sequence.css").unlink()
        with self.assertRaises(RuntimeError):
            self.run_steps()
        self.assertEqual(self.texts(), ["old", "old"])

    def test_an_unhealthy_service_gets_the_old_build_back(self):
        self.healthy = False
        with self.assertRaises(RuntimeError) as failed:
            self.run_steps()
        self.assertIn("put back", str(failed.exception))
        self.assertEqual(self.texts(), ["old", "old"])


class WorkerQueueColourTest(unittest.TestCase):
    def test_every_queue_state_has_a_green_yellow_or_red_cue(self):
        import re
        static = Path(__file__).resolve().parents[1] / "web" / "static"
        found = re.search(r"const STATE_TONES = (\{[^}]*\});", (static / "app.js").read_text())
        self.assertIsNotNone(found, "app.js names no STATE_TONES")
        tones = dict(re.findall(r'"?([a-z][a-z ]*?)"?: "(go|wait|bad)"', found.group(1)))
        self.assertEqual(set(tones), set(WorkerQueueSource.STATES.values()) | {"unread reply"})
        self.assertEqual((tones["running"], tones["queued"], tones["failed"]), ("go", "wait", "bad"))
        css = (static / "app.css").read_text()
        for tone in ("go", "wait", "bad"):
            self.assertIn(f'tr[data-tone="{tone}"]', css)


class UnreadReplyAndActivityTest(unittest.TestCase):
    TASK = "20261128T151138Z_63a10fa5_from_post-office"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        inbox = self.root / "mailboxes" / "post-office" / "inbox" / "new"
        inbox.mkdir(parents=True)
        (inbox / f"20_{self.TASK}_reply.json").write_text("{}")
        working = self.root / "mailboxes" / "dad-codex" / "inbox" / "in_process"
        working.mkdir(parents=True)
        (working / "50_20261128T151200Z_aaaaaaaa_from_chatgpt-bridge.json").write_text("{}")

    def tearDown(self):
        self.tmp.cleanup()

    def say(self, task, phase, message):
        with open(self.root / "events.jsonl", "a") as log:
            log.write(json.dumps({"name": "task.output", "task_id": task, "agent": "dad-codex",
                                  "at": "2026-11-28T15:12:00Z", "details": {"phase": phase, "message": message}}) + "\n")

    def test_a_reply_nobody_read_is_called_that_and_not_queued(self):
        page = WorkerQueueSource(self.root, self.root / "none").read()
        states = {row[1]: row[2] for row in page.tables[0].rows}
        self.assertEqual(states, {"post-office": "unread reply", "dad-codex": "running"})
        self.assertTrue(page.tables[0].expandable)
        self.assertTrue(page.tables[1].expandable)

    def test_one_tasks_actions_are_read_and_then_only_the_new_ones(self):
        from dad_home.activity import TaskActivity
        activity = TaskActivity(self.root, self.root / "handoffs")
        self.say(self.TASK, "command", "$ uptime")
        self.say("20261128T000000Z_bbbbbbbb_from_other", "command", "$ not this one")
        self.say(self.TASK, "output", "APP_PASSWORD=fixture-password")
        first = activity.read(f"20_{self.TASK}_reply", None)
        texts = [line["text"] for line in first["lines"]]
        self.assertEqual(texts[0], "command: $ uptime")
        self.assertEqual(len(texts), 2)
        self.assertNotIn("fixture-password", texts[1])
        self.assertEqual(activity.read(f"20_{self.TASK}_reply", first["cursor"])["lines"], [])
        self.say(self.TASK, "finished", "codex exited 0")
        again = activity.read(f"20_{self.TASK}_reply", first["cursor"])
        self.assertEqual([line["text"] for line in again["lines"]], ["finished: codex exited 0"])

    def test_anything_but_a_task_name_is_refused(self):
        from dad_home.activity import TaskActivity
        for bad in ("../../etc/passwd", "", "no-id-here"):
            with self.assertRaises(ValueError):
                TaskActivity(self.root, self.root / "handoffs").read(bad, None)

    def queued(self, text):
        task = "20261128T160000Z_cccccccc_from_chatgpt-bridge"
        folder = self.root / "mailboxes" / "dad-codex" / "inbox" / "new"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"50_{task}.json").write_text(json.dumps({
            "id": task, "sender": "chatgpt-bridge", "recipient": "dad-codex", "task_type": "implement", "text": text}))
        from dad_home.activity import TaskActivity
        return TaskActivity(self.root, self.root / "handoffs").read(f"50_{task}", None)

    def test_a_waiting_task_with_no_actions_is_described(self):
        read = self.queued("Fix the colours.\nKeep the words.")
        self.assertEqual(read["lines"], [])
        about = read["about"]
        self.assertEqual((about["from"], about["to"], about["kind"]), ("chatgpt-bridge", "dad-codex", "implement"))
        self.assertEqual(about["text"], "Fix the colours.\nKeep the words.")

    def test_a_description_that_looks_like_a_credential_is_withheld_and_a_long_one_is_cut(self):
        self.assertNotIn("fixture-password", self.queued("deploy\nAPP_PASSWORD=fixture-password")["about"]["text"])
        self.assertLess(len(self.queued("a" * 9000)["about"]["text"]), 2100)

    def test_a_task_whose_file_is_gone_has_no_description(self):
        from dad_home.activity import TaskActivity
        read = TaskActivity(self.root, self.root / "handoffs").read("50_20261128T170000Z_dddddddd_from_x", None)
        self.assertIsNone(read["about"])

    def failed(self, error):
        task = "20261128T180000Z_eeeeeeee_from_chatgpt-bridge"
        for box, extra in (("completed", {}), ("failed", {"error": error})):    # an older copy has no reason
            folder = self.root / "mailboxes" / "dad-codex" / "inbox" / box
            folder.mkdir(parents=True, exist_ok=True)
            (folder / f"50_{task}.json").write_text(json.dumps({"sender": "chatgpt-bridge", "recipient": "dad-codex",
                                                                "task_type": "implement", "text": "do it", **extra}))
        from dad_home.activity import TaskActivity
        return TaskActivity(self.root, self.root / "handoffs"), f"50_{task}"

    def test_a_failed_task_says_why_filtered_and_only_on_the_first_look(self):
        activity, name = self.failed("BLOCKED: EG must approve")
        first = activity.read(name, None)
        self.assertEqual(first["about"]["error"], "BLOCKED: EG must approve")
        self.assertIsNone(activity.read(name, first["cursor"])["about"])
        activity, name = self.failed("login APP_PASSWORD=fixture-password refused")
        self.assertNotIn("fixture-password", activity.read(name, None)["about"]["error"])
