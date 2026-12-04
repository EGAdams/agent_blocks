"""Inventory reads the viewer catalog without touching photos or selection."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from dad_home.viewer_control import SelectionStore, ViewerCommand, run
from dad_home.web.picture_viewer import EQUIPMENT

JPEG = b"\xff\xd8\xffsample"


class InventoryTest(unittest.TestCase):
    def test_live_inventory_and_selection(self):
        with TemporaryDirectory() as temporary:
            base = Path(temporary)
            root = base / "images"
            equipment = root / EQUIPMENT
            first = equipment / "Peavey_115-TF_Speaker_1"
            second = equipment / "Peavey_115-TF_Speaker_2"
            for folder in (first, second, equipment / "Needs_Review", root / "Review",
                           root / "Family", equipment / "non_equipment"):
                folder.mkdir(parents=True)
            outside = base / "outside"
            outside.mkdir()
            external = outside / "external.jpg"
            external.write_bytes(JPEG)
            photo = first / "one.jpg"
            photo.write_bytes(JPEG)
            (first / "linked.jpg").symlink_to(external)
            (first / "hard.jpg").hardlink_to(external)
            (first / "fake.jpg").write_bytes(b"text")
            (equipment / "Outside").symlink_to(outside, target_is_directory=True)
            (root / "bundle.zip").write_bytes(b"archive")
            (root / "Family" / "private.jpg").write_bytes(JPEG)
            state = base / "state"
            env = dict(os.environ, DAD_HOME_IMAGE_ROOT=str(root),
                       DAD_HOME_VIEWER_STATE_DIR=str(state))

            def command(action):
                completed = subprocess.run(
                    [sys.executable, "-m", "dad_home.viewer_control"],
                    input=json.dumps({"action": action}), text=True, capture_output=True,
                    check=True, env=env,
                )
                return json.loads(completed.stdout)

            initial = command("inventory")
            self.assertEqual(initial["basis"], "photo_folders")
            self.assertEqual(initial["review_folders"],
                             [f"{EQUIPMENT}/Needs_Review", f"{EQUIPMENT}/non_equipment", "Review"])
            self.assertEqual([(x["model"], x["photo_count"]) for x in initial["entries"]],
                             [("115-TF", 1), ("115-TF", 0)])
            self.assertFalse(state.exists())

            added = equipment / "Unmarked_Mixer_(blue)"
            added.mkdir()
            (second / "two.jpg").write_bytes(JPEG)
            current = command("list")
            self.assertEqual([x["photo_count"] for x in current["entries"]], [1, 1, 0])
            entry = current["entries"][-1]
            self.assertIsNone(entry["model"])
            self.assertEqual(entry["model_status"], "unknown")
            self.assertEqual(initial["entries"][0]["id"], current["entries"][0]["id"])

            before = {p: (hashlib.sha256(p.read_bytes()).digest(), p.stat().st_mtime_ns)
                      for p in root.rglob("*") if p.is_file() and not p.is_symlink()}
            store = SelectionStore(state)
            for item in current["entries"]:
                result = run(ViewerCommand(action="select", equipment=item["id"]), root, store)
                self.assertEqual(result["id"], item["id"])
                self.assertEqual(result["image_count"], item["photo_count"])
            selection = (state / "selection.json").read_bytes()
            self.assertEqual(command("inventory"), current)
            self.assertEqual(run(ViewerCommand(action="select", equipment=f"{EQUIPMENT}/../Family"),
                                 root, store)["status"], "not_found")
            self.assertEqual((state / "selection.json").read_bytes(), selection)
            linked_root = base / "linked_root"
            linked_root.symlink_to(root, target_is_directory=True)
            with self.assertRaises(OSError):
                run(ViewerCommand(action="inventory"), linked_root, store)
            self.assertEqual(before, {p: (hashlib.sha256(p.read_bytes()).digest(), p.stat().st_mtime_ns)
                                      for p in before})
