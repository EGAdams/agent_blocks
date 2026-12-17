import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from dad_pty_demo import CLEAR
from dad_todo_pager import main, render


class TodoPagerTests(unittest.TestCase):
    def test_voice_next_renders_all_pages_and_snapshot_only_reads(self):
        lines = [f"Task {index}" for index in range(181)]
        with TemporaryDirectory() as directory, patch.dict(os.environ, clear=True):
            session = Path(directory)
            (session / "todo.txt").write_text("\n".join(lines))
            (session / "page").write_text("1")
            written = []
            with (
                patch("dad_todo_pager.console_login", return_value=2708),
                patch("dad_todo_pager.open_console") as console,
                patch("dad_todo_pager.os.get_terminal_size", return_value=os.terminal_size((80, 30))),
                patch("dad_todo_pager.write_console", side_effect=lambda fd, login, frame: written.append(frame) or len(frame)),
                patch("sys.stdout.write") as stdout,
            ):
                recovered = []
                for page in range(1, 9):
                    main(session, "redraw" if page == 1 else "next")
                    snapshot = session / "screen.json"
                    state = json.loads(snapshot.read_text())
                    self.assertEqual(snapshot.stat().st_mode & 0o777, 0o600)
                    self.assertEqual((state["page"], state["pages"]), (page, 8))
                    self.assertEqual(state["frame"][:2], ["", ""])
                    self.assertEqual(state["frame"][-2:], ["", ""])
                    self.assertEqual(state["frame"][27], " " * 8 + state["prompt"])
                    self.assertIn("Say “More”" if page < 8 else "End of list", state["prompt"])
                    recovered.extend(row[8:] for row in state["frame"][2:27] if row)
                    self.assertEqual(written[-1], CLEAR + "\r\n".join(state["frame"][:28]).encode())
                self.assertEqual(recovered, lines)
                console.reset_mock()
                main(session, "snapshot")
                console.assert_not_called()
                stdout.assert_called_with(snapshot.read_text())
                main(session, "first")
                self.assertEqual(json.loads(snapshot.read_text())["page"], 1)

    def test_geometry_and_configured_margin_apply_after_cell_wrapping(self):
        with patch.dict(os.environ, {"DAD_TTY_BOTTOM_MARGIN": "3"}, clear=True):
            state = render("界" * 20, os.terminal_size((40, 10)), 1)
        self.assertEqual(state["frame"][2:4], [" " * 8 + "界" * 12, " " * 8 + "界" * 8])
        self.assertEqual(state["frame"][6].strip(), "Page 1/1 · End of list")
        self.assertEqual(state["frame"][7:], ["", "", ""])

    def test_snapshot_refuses_a_shared_session_directory(self):
        with TemporaryDirectory() as directory:
            session = Path(directory)
            session.chmod(0o755)
            with self.assertRaises(PermissionError):
                main(session, "snapshot")
