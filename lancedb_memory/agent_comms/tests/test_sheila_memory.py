"""Real LanceDB and SSSF integration against temporary directories."""
import asyncio
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

from agent_comms.executors.sheila_memory import SheilaMemory, build_sheila_memory
from agent_comms.models import Envelope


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


if __name__ == "__main__":
    unittest.main()
