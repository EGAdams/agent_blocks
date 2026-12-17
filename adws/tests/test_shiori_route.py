from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from adw_shiori import lookup, parse
from dad_text_study import Study, Verse
from shiori_studies import save_verified, ShioriStudies


class ShioriRouteTest(unittest.TestCase):
    def test_save_find_reopen_and_page(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            store = ShioriStudies(root / "memory")
            archives = root / "Studies"
            verse = Verse(reference="Psalm 1:1", text="Synthetic words " * 150,
                          match="related concept", context="Example", source="https://example.invalid")
            study = Study(topic="Mercy", translation="Test", verses=[verse])
            self.assertEqual(save_verified(store, archives, study), 1)
            self.assertEqual(save_verified(store, archives, study), 0)
            self.assertEqual(store.get("Mercy", "Test"), study)
            match = lookup(parse("Shiori, find synthetic words."), root, archives)
            self.assertEqual(match["matches"][0]["source"], "Mercy/study.txt")
            first = lookup(parse("Open my study on mercy"), root, archives)
            self.assertGreater(first["pages"], 1)
            second = lookup(parse('{"action":"open","query":"Mercy","page":2}'), root, archives)
            self.assertEqual(second["page"], 2)
            self.assertEqual((archives / "Mercy/study.txt").read_text().count("Psalm 1:1"), 1)

    def test_reject_paths_writes_and_links(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "Alias").symlink_to(root)
            for phrase in ("open ../private", "open Alias", "delete study", '{"action":"save","query":"x"}'):
                with self.assertRaises(ValueError):
                    lookup(parse(phrase), root, root)
