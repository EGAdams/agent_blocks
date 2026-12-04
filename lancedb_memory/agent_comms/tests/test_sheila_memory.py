"""Real LanceDB and SSSF integration against temporary directories."""
import asyncio
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

from agent_comms.executors.sheila_memory import (MemoryOperation, MemoryQuestions, SheilaMemory,
                                                 build_sheila_memory)
from agent_comms.models import Envelope, TaskResult


def setUpModule():
    build_sheila_memory(Path(__file__).resolve().parents[3])     # puts the repository's shared adws/ on the path


def envelope(sender: str, suffix: str) -> Envelope:
    return Envelope(id=suffix, correlation_id=f"correlation-{suffix}", sender=sender,
                    recipient="sheila", task_type="inspect", kind="request", text="synthetic fixture")


class MemoryTest(unittest.TestCase):
    def test_different_envelopes_recall_same_sender_memory_only(self):
        build_sheila_memory(Path(__file__).resolve().parents[3])
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            memory = SheilaMemory(root / "memory", root / "trace")
            fact = "The bench calibration badge is copper sparrow."
            saved = asyncio.run(memory.remember(envelope("alice", "first"),
                                                {"sheila": "memory_remember", "fact": fact}))
            self.assertTrue(saved.ok, saved)
            self.assertEqual(set(saved.details["memory_adw_ids"]), {"observe", "embedding", "store"})
            rebuilt = SheilaMemory(memory.root, memory.trace_dir)
            request = {"sheila": "memory_recall", "question": "What is the bench calibration badge?"}
            recalled = asyncio.run(rebuilt.recall(envelope("alice", "second"), request))
            self.assertIn(fact, recalled.text)
            self.assertEqual(set(recalled.details["memory_adw_ids"]), {"embedding", "recall", "store", "compose"})
            other = asyncio.run(rebuilt.recall(envelope("bob", "third"), request))
            self.assertEqual(other.details["recalled_turns"], 0)
            refused = asyncio.run(rebuilt.remember(envelope("alice", "fourth"),
                {"sheila": "memory_remember", "fact": "password=example-fixture-value"}))
            self.assertFalse(refused.ok)
            failed_id = refused.details["memory_adw_ids"]["observe"][0]
            with sqlite3.connect(memory.trace_dir / "sssf.db") as con:
                status, = con.execute("select status from sessions where adw_id = ?", (failed_id,)).fetchone()
                self.assertEqual(status, "fail")
                for event_type, payload in con.execute("select type,payload_json from events"):
                    self.assertNotIn(fact, payload)
                    self.assertNotIn("example-fixture-value", payload)
                    if event_type in {"tool_call", "tool_result"}:
                        self.assertTrue(json.loads(payload)["adw_debug"]["call_id"])


class RecordingSteps:
    """An IStepSink that keeps what the Object Debugger's event feed would be shown."""

    def __init__(self):
        self.adw_id, self.lines = "", []

    def step(self, task, phase, message):
        self.lines.append((task, self.adw_id, phase, message))


class ScriptedPi:
    performer = "pi:read-only"

    def __init__(self, answer, ok=True):
        self.answer, self.ok, self.seen = answer, ok, []

    async def execute(self, envelope):
        self.seen.append((envelope.task_type, envelope.text))
        return TaskResult(ok=self.ok, text=self.answer, performer=self.performer)


def converse(memory, pi, sender, suffix, question):
    operation = MemoryOperation("memory_converse", memory, MemoryQuestions(pi, memory))
    return operation.run({"sheila": "memory_converse", "question": question}, envelope(sender, suffix))


class ConversationObservationTest(unittest.TestCase):
    def test_a_conversation_is_kept_once_and_recalled_in_a_later_conversation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            steps = RecordingSteps()
            memory = SheilaMemory(root / "memory", root / "trace", steps)
            pi = ScriptedPi("The spare fuse is in drawer violet nine.")
            result = converse(memory, pi, "alice", "first", "Where is the spare fuse?")
            self.assertTrue(result.ok, result)
            self.assertTrue(result.details["memory_observed"])
            self.assertEqual(set(result.details["memory_adw_ids"]),
                             {"embedding", "store", "recall", "compose", "observe"})
            # The same request redelivered (same correlation id) leaves one copy.
            again = converse(memory, pi, "alice", "first", "Where is the spare fuse?")
            self.assertTrue(again.details["memory_observed"])
            # A converse task runs as implement, yet Pi only ever answers through her read-only executor.
            self.assertEqual({task_type for task_type, _ in pi.seen}, {"inspect"})

            rebuilt = SheilaMemory(memory.root, memory.trace_dir)
            later = asyncio.run(rebuilt.recall(envelope("alice", "second"),
                                               {"sheila": "memory_recall", "question": "spare fuse drawer?"}))
            self.assertIn("drawer violet nine", later.text)
            self.assertEqual(later.text.count("drawer violet nine"), 1)
            other = asyncio.run(rebuilt.recall(envelope("bob", "third"),
                                               {"sheila": "memory_recall", "question": "spare fuse drawer?"}))
            self.assertEqual(other.details["recalled_turns"], 0)

            nexus = memory.root / "nexus"
            self.assertEqual(len(list(nexus.glob("*.json"))), 2)
            self.assertEqual(nexus.stat().st_mode & 0o077, 0)

            # Every component's ADW was shown to the event feed with its own adw id, and no memory text.
            shown = {line[3].split()[0] for line in steps.lines}
            self.assertEqual(shown, {f"adw_sheila_memory_{name}"
                                     for name in ("embedding", "store", "recall", "compose", "observe")})
            for task, adw_id, phase, message in steps.lines:
                self.assertEqual(task, "first")
                self.assertIn(adw_id, message)
                self.assertNotIn("violet", message)
            observed = [line for line in steps.lines if line[3].startswith("adw_sheila_memory_observe")]
            self.assertEqual([line[2] for line in observed], ["command", "result", "command", "result"])
            self.assertIn('"already_kept": 2', observed[-1][3])

    def test_a_read_question_never_records_and_a_credential_is_never_kept(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            memory = SheilaMemory(root / "memory", root / "trace")
            asked = MemoryOperation("memory_ask", memory, MemoryQuestions(ScriptedPi("plain answer"), memory))
            self.assertFalse(asked.writes({}))
            result = asked.run({"sheila": "memory_ask", "question": "anything?"}, envelope("alice", "read"))
            self.assertNotIn("observe", result.details["memory_adw_ids"])
            self.assertTrue(MemoryOperation("memory_converse", memory, None).writes({}))

            leaked = converse(memory, ScriptedPi("password=example-fixture-value"), "alice", "secret", "token?")
            self.assertTrue(leaked.ok)
            self.assertFalse(leaked.details["memory_observed"])
            failed = converse(memory, ScriptedPi("pi timed out", ok=False), "alice", "failed", "slow?")
            self.assertFalse(failed.details["memory_observed"])
            self.assertNotIn("observe", failed.details["memory_adw_ids"])
            self.assertEqual(memory.root.joinpath("nexus").exists(), False)
            with sqlite3.connect(memory.trace_dir / "sssf.db") as con:
                for (payload,) in con.execute("select payload_json from events"):
                    self.assertNotIn("example-fixture-value", payload)


if __name__ == "__main__":
    unittest.main()
