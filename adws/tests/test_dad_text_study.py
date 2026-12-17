import base64
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import ANY, patch

from dad_pty_demo import CLEAR, display_cells
from dad_text_study import Study, StudyAppend, run

ADWS = Path(__file__).resolve().parents[1]
FIXTURE = ADWS / "fixtures/dad_jealousy_kjv.json"


class TextStudyTests(unittest.TestCase):
    def test_offline_demo_and_encoded_transport(self):
        raw = FIXTURE.read_bytes()
        command = [sys.executable, str(ADWS / "dad_text_study.py"), "show", "--dry-run"]
        with patch.dict(os.environ, clear=True):
            first = json.loads(subprocess.check_output(command, input=raw))
            second = json.loads(subprocess.check_output(
                command + ["--page", "2", "--payload", base64.b64encode(raw).decode()]
            ))
        study = Study.model_validate_json(raw)
        self.assertEqual(first["prompt"], 'Page 1/2 · Say “More”')
        self.assertEqual(second["page"], 2)
        self.assertIn("Offline KJV fixture", "\n".join(first["frame"]))
        combined = "\n".join(line[8:] for frame in (first, second) for line in frame["frame"])
        for verse in study.verses:
            self.assertIn(verse.reference, combined)
            self.assertIn(verse.text.replace(" ", ""), combined.replace("\n", "").replace(" ", ""))
        for frame in (first, second):
            self.assertEqual(len(frame["frame"]), 30)
            self.assertEqual(frame["frame"][:2], ["", ""])
            self.assertEqual(frame["frame"][-2:], ["", ""])
            for line in filter(None, frame["frame"]):
                self.assertTrue(line.startswith(" " * 8))
                self.assertLessEqual(sum(map(display_cells, line)), 72)

    def test_study_navigation_readback_append_and_exit(self):
        with TemporaryDirectory() as directory, patch.dict(os.environ, clear=True):
            session = Path(directory) / "study"
            with (
                patch("dad_text_study.console_login", return_value=2708) as login,
                patch("dad_text_study.open_console"),
                patch("dad_text_study.os.get_terminal_size", return_value=os.terminal_size((80, 30))),
                patch("dad_text_study.write_console") as write,
            ):
                model = Study.model_validate_json(FIXTURE.read_bytes())
                first = run(session, "show", model)
                self.assertEqual(run(session, "back"), first)
                self.assertEqual(run(session, "next")["page"], 2)
                self.assertEqual(run(session, "next")["page"], 2)
                self.assertEqual(run(session, "back"), first)
                login.reset_mock()
                self.assertEqual(run(session, "snapshot"), first)
                login.assert_not_called()
                duplicate = model.verses[0].model_copy(update={"reference": " PROVERBS 06 : 034 "})
                fresh = duplicate.model_copy(update={"reference": "Proverbs 14:30"})
                fresh_duplicate = fresh.model_copy(update={"reference": "proverbs 14 : 30"})
                batch = StudyAppend(
                    study_id=first["study_id"], topic=model.topic, translation=model.translation,
                    verses=[duplicate, fresh, fresh_duplicate],
                )
                for changes in ({"study_id": "a" * 32}, {"topic": "Wisdom"}, {"translation": "NIV"}):
                    with self.assertRaisesRegex(ValueError, "active"):
                        run(session, "append", batch.model_copy(update=changes))
                login.assert_not_called()
                second = run(session, "next")
                added = run(session, "append", batch)
                self.assertEqual((added["page"], added["pages"], added["added"]), (2, 3, 1))
                self.assertEqual(added["frame"][:-3], second["frame"][:-3])
                self.assertEqual(added["references"], first["references"] + ["Proverbs 14:30"])
                self.assertEqual((added["topic"], added["translation"]), ("Jealousy", "KJV"))
                login.reset_mock()
                self.assertEqual(run(session, "append", batch)["added"], 0)
                login.assert_not_called()
                self.assertEqual(run(session, "next")["page"], 3)
                self.assertEqual(run(session, "back")["page"], 2)
                fresh = fresh.model_copy(update={"reference": "Galatians 5:26"})
                opened = run(session, "append", batch.model_copy(update={"verses": [fresh]}), open_new=True)
                self.assertEqual((opened["page"], opened["pages"], opened["added"]), (4, 4, 1))
                self.assertEqual(run(session, "back")["page"], 3)
                self.assertEqual(run(session, "snapshot")["study_id"], first["study_id"])
                self.assertEqual((session / "study.json").stat().st_mode & 0o777, 0o600)
                self.assertEqual(run(session, "exit"), {"closed": True, "frame": []})
                write.assert_called_with(ANY, 2708, CLEAR)
                self.assertTrue(run(session, "snapshot")["closed"])
                with self.assertRaisesRegex(ValueError, "study has ended"):
                    run(session, "next")
                replacement = run(session, "show", model)
                self.assertNotEqual(replacement["study_id"], first["study_id"])
                with self.assertRaisesRegex(ValueError, "active structured"):
                    run(session, "append", batch)

    def test_persistent_study_survives_exit_and_reopens_for_append(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            session = root / "study"
            studies = root / "Studies"
            original = Study.model_validate_json(FIXTURE.read_bytes())
            model = original.model_copy(update={"topic": "Jealousy and Envy", "verses": original.verses[:1]})
            with (
                patch("dad_text_study.console_login"),
                patch("dad_text_study.open_console"),
                patch("dad_text_study.os.get_terminal_size", return_value=os.terminal_size((80, 30))),
                patch("dad_text_study.write_console"),
            ):
                run(session, "show", model, studies=studies)
                path = studies / "jealousy_and_envy" / "study.txt"
                first = path.read_text(encoding="utf-8")
                run(session, "show", model.model_copy(update={"topic": "jealousy"}), studies=studies)
                self.assertEqual(list(studies.iterdir()), [path.parent])
                self.assertEqual(path.read_text(encoding="utf-8"), first)
                run(session, "exit")
                opened = run(session, "open", "jealousy", studies=studies)
                self.assertEqual(opened["references"], [model.verses[0].reference])
                batch = StudyAppend(study_id=opened["study_id"], topic=opened["topic"],
                                    translation=opened["translation"], verses=original.verses[:2])
                self.assertEqual(run(session, "append", batch, studies=studies)["added"], 1)
                saved = path.read_text(encoding="utf-8")
                self.assertTrue(saved.startswith(first))
                self.assertIn(original.verses[1].context, saved)
                reopened = run(session, "open", "Jealousy and Envy", studies=studies)
                self.assertEqual(reopened["references"], [verse.reference for verse in batch.verses])

    def test_initial_batch_deduplicates_normalized_references(self):
        study = Study.model_validate_json(FIXTURE.read_bytes())
        verse = next(verse for verse in study.verses if verse.reference.startswith("1 Corinthians"))
        equivalent = verse.model_copy(update={"reference": "１Corinthians 013：04"})
        study.verses.append(equivalent)
        self.assertEqual(len(study.new_verses([]).verses), 6)

    def test_untrusted_text_is_data_and_controls_are_rejected(self):
        command = [sys.executable, str(ADWS / "dad_text_study.py"), "show", "--text", "--dry-run"]
        literal = b"$(touch never-run) ; next"
        output = json.loads(subprocess.check_output(command, input=literal))
        self.assertIn(literal.decode(), "\n".join(output["frame"]))
        for raw in (b"bad\x1b[31m", b"bad\rline", "bad\u202e".encode()):
            result = subprocess.run(command, input=raw, capture_output=True)
            self.assertEqual(result.returncode, 2)
            self.assertIn(b"supply printable text", result.stderr)

    def test_translation_and_topic_are_payload_values(self):
        data = json.loads(FIXTURE.read_text())
        data["topic"] = "Wisdom"
        data["translation"] = "Requested Edition"
        model = Study.model_validate(data)
        self.assertIn("Wisdom · Requested Edition", model.display())
        self.assertIn("Proverbs 6:34 (Requested Edition)", model.display())
        del data["translation"]
        self.assertEqual(Study.model_validate(data).translation, "KJV")
