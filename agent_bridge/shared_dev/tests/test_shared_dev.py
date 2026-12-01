import json, shutil, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import shared_dev as sd


class Allowlist(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp()); (self.root / "ok").mkdir()
        (self.root / "ok" / "a.md").write_text("fine"); (self.root.parent / "outside.md").write_text("private")

    def tearDown(self):
        shutil.rmtree(self.root)

    def test_reads_regular_text_files(self):
        self.assertEqual([p.name for p in sd.expand(self.root, "ok")], ["a.md"])

    def test_traversal_is_refused(self):
        with self.assertRaises(sd.Refused):
            sd.expand(self.root, "../outside.md")

    def test_link_out_of_root_is_refused(self):
        (self.root / "ok" / "l.md").symlink_to(self.root.parent / "outside.md")
        with self.assertRaises(sd.Refused):
            sd.expand(self.root, "ok")

    def test_credential_text_is_not_published(self):
        (self.root / "ok" / "k.md").write_text("api_key = abcdefgh12345678")
        with self.assertRaises(sd.Refused):
            sd.collect({"origin_roots": {"r": str(self.root)}}, {"root": "r", "paths": ["ok"]})

    def test_binary_kinds_are_skipped(self):
        (self.root / "ok" / "x.db").write_bytes(b"\0")
        self.assertEqual([p.name for p in sd.expand(self.root, "ok")], ["a.md"])


class Published(unittest.TestCase):
    def test_snapshot_matches_manifest(self):
        self.assertEqual(sd.verify(), [])

    def test_constitution_is_present_and_required_reading(self):
        rsc = {r["id"]: r for r in sd.load()["resources"]}["gof-constitution"]
        self.assertIn("must_read_before", rsc)
        self.assertIn("Five Design Rules", (sd.SNAP / "gof-constitution" / "gof_design_constitution.md").read_text())

    def test_tampering_is_detected(self):
        f = sd.SNAP / "gof-constitution" / "gof_design_constitution.md"; original = f.read_bytes()
        try:
            f.write_bytes(original + b"x")
            self.assertIn("changed gof-constitution/gof_design_constitution.md", sd.verify())
        finally:
            f.write_bytes(original)

    def test_no_dad_private_data_is_listed(self):
        names = json.dumps(sd.load()) + json.dumps(sd.load("snapshot_manifest.json"))
        for word in ("dad_home/notes", "contacts.json", ".config/dad-email", "worker_token", "auth.json"):
            self.assertNotIn(word, names)

    def test_unknown_id_is_refused(self):
        with self.assertRaises(sd.Refused):
            sd.where("../../etc")

    def test_realtime_resources_exist(self):
        for rid in ("realtime-object-debugger-ui", "realtime-page-updaters", "realtime-monitor-kit"):
            self.assertTrue(any(p.is_file() for p in (sd.SNAP / rid).rglob("*")), rid)
        self.assertTrue((sd.REPO / "lancedb_memory/object_trace/inspector.py").is_file())

    def test_publish_refuses_off_origin_machine(self):
        real = sd.socket.gethostname; sd.socket.gethostname = lambda: "dadscomputer"
        try:
            with self.assertRaises(sd.Refused):
                sd.publish(peers=False)
        finally:
            sd.socket.gethostname = real


if __name__ == "__main__":
    unittest.main()
