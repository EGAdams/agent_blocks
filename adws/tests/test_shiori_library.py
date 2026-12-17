"""Search by remembered content while leaving source records intact."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dad_home.stores import FileNoteStore
from shiori_library import library, search


class LibraryTest(unittest.TestCase):
    def test_authoritative_content_search_and_source_preservation(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            notes_path = root / "notes"
            notes = FileNoteStore(notes_path)
            note = notes.create("Sunday outline", "Steadfast mercy endures forever.")
            discarded = notes.create("Old draft", "Steadfast mercy")
            notes.trash(discarded.note_id, discarded.revision)
            (notes_path / "20260101-000000-ffff.json").symlink_to(
                notes_path / ".trash" / f"{discarded.note_id}.json"
            )
            studies = root / "Studies"
            study = studies / "Jealousy" / "study.txt"
            study.parent.mkdir(parents=True)
            study.write_text("Wrath is cruel, and anger is outrageous.", encoding="utf-8")
            (studies / "Other").symlink_to(study.parent, target_is_directory=True)

            matches = search(library(notes_path, studies), "where was steadfast mercy mentioned?")
            self.assertEqual([(m.kind, m.source) for m in matches], [("note", note.note_id)])
            matches = search(library(notes_path, studies), 'find "outrageous wrath" --')
            self.assertEqual([(m.kind, m.source) for m in matches], [("study", "Jealousy/study.txt")])
            self.assertEqual(notes.read(note.note_id).revision, note.revision)
            self.assertEqual(study.read_text(encoding="utf-8"), "Wrath is cruel, and anger is outrageous.")


if __name__ == "__main__":
    unittest.main()
