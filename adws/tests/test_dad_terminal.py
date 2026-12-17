import fcntl
import os
from pathlib import Path
import pty
import select
import signal
import struct
import sys
import tempfile
import termios
import time
import unittest
from unittest.mock import patch

import dad_terminal as terminal
import dad_diagnostics as diagnostics


class DadTerminalTests(unittest.TestCase):
    def test_prompt_ends_child_before_deadline(self):
        request = diagnostics.Diagnostic(computer="diagnostic", machine="DAD", command="uptime")
        script = "import time; print('[sudo] password for dad:', flush=True); time.sleep(10)"
        with patch.dict(diagnostics.COMMANDS, uptime=(sys.executable, "-c", script)):
            start = time.monotonic()
            code, _, _, reason = diagnostics.capture(request, start)
            self.assertEqual(reason, "authentication required")
            self.assertLess(time.monotonic() - start, 1)
            self.assertNotEqual(code, 0)

    def test_visible_only_on_dedicated_tty2_pane(self):
        with (patch.dict(os.environ, TMUX_PANE="%9"),
              patch.object(terminal, "ACTIVE_VT") as vt,
              patch.object(os, "ttyname", return_value="/dev/pts/5"),
              patch.object(os, "tcgetpgrp", return_value=os.getpgrp()),
              patch.object(terminal.subprocess, "check_output") as clients):
            clients.return_value = "/dev/tty2 recovery %9 /dev/pts/5\n"
            vt.read_text.return_value = "tty2"
            self.assertTrue(terminal.visible())
            clients.return_value = "/dev/tty2 recovery %0 /dev/pts/1\n"
            self.assertFalse(terminal.visible())

    def test_private_viewer(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(terminal, "state_directory", return_value=Path(tmp)):
            pid, master = pty.fork()
            if not pid:
                try:
                    os.environ["TMUX_PANE"] = "%99"
                    terminal.visible = lambda: not Path(tmp, "hidden").exists()
                    fcntl.ioctl(1, termios.TIOCSWINSZ, struct.pack("HHHH", 29, 80, 0, 0))
                    terminal.serve()
                finally:
                    os._exit(0)
            try:
                self.assertTrue(select.select([master], [], [], 2)[0])
                self.assertIn(b"ready", os.read(master, 4096))
                self.assertEqual(Path(tmp, "dad-terminal.sock").stat().st_mode & 0o777, 0o600)
                self.assertEqual(terminal.exchange(), 1)
                count = terminal.exchange("uptime", "x" * 2000)
                data = os.read(master, 4096)
                self.assertEqual(count, len(data))
                self.assertTrue(data.startswith(terminal.CLEAR + b"\r\n" * 2 +
                    (b"        dads-computer \r\n" * 2) + b"        dads-computer uptime"))
                self.assertLessEqual(len(data.splitlines()), 27)
                self.assertTrue(all(len(line) <= 72 for line in data.splitlines()))
                for command, output in [("sudo", ""), ("uptime", "\x1b[2J")]:
                    with self.assertRaises(ValueError):
                        terminal.exchange(command, output)
                Path(tmp, "hidden").touch()
                self.assertEqual(terminal.exchange("uptime", "hidden"), 0)
                self.assertFalse(select.select([master], [], [], .05)[0])
            finally:
                os.kill(pid, signal.SIGTERM)
                os.waitpid(pid, 0)
                os.close(master)
