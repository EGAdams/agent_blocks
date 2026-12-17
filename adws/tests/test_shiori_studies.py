import os
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from dad_text_study import Study, Verse, study_frame
from shiori_studies import ShioriStudies


class ShioriStudyTests(unittest.TestCase):
    def test_jealousy_aliases_keep_the_existing_storage_key(self):
        existing_key = sha256(b'["jealousy", "kjv"]').hexdigest()
        for topic in ("jealousy", "jealousy and envy", "jealousy_and_envy"):
            with self.subTest(topic=topic):
                self.assertEqual(ShioriStudies._key(topic, "KJV"), existing_key)

    def test_persistence_deduplication_isolation_and_pager_preview(self):
        verse = Verse(
            reference="Psalm 1:1", text="Fictional text for a storage test.",
            match="related concept", context="Synthetic explanation.",
            source="https://example.invalid/test-edition",
        )
        study = Study(topic="Storage Test", translation="Test Edition", verses=[verse])
        with TemporaryDirectory() as directory:
            root = Path(directory) / "shiori"
            self.assertEqual(ShioriStudies(root).save(study), 1)
            duplicate = verse.model_copy(update={"reference": " PSALM 1:01 "})
            additional = verse.model_copy(update={"reference": "Psalm 1:2"})
            append = study.model_copy(update={"verses": [duplicate, additional, additional]})
            self.assertEqual(ShioriStudies(root).save(append), 1)
            reopened = ShioriStudies(root).get("storage test", "TEST EDITION")
            self.assertEqual(reopened.verses, [verse, additional])
            self.assertIsNone(ShioriStudies(root).get("Storage Test", "KJV"))
            self.assertIsNone(ShioriStudies(Path(directory) / "other").get(
                "Storage Test", "Test Edition"))
            frame = study_frame(reopened.display(), os.terminal_size((80, 30)), 0)
            self.assertIn("Psalm 1:1", "\n".join(frame["frame"]))
            root.chmod(0o755)
            with self.assertRaises(PermissionError):
                ShioriStudies(root).get("Storage Test", "Test Edition")
