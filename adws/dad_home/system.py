"""Adapter over the operating system's command line: fixed argument lists, never a shell."""
from __future__ import annotations

import subprocess
from datetime import datetime


class SubprocessRunner:
    def run(self, args: list[str], timeout: float = 15.0) -> tuple[int, str]:
        try:
            done = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
        except (OSError, subprocess.TimeoutExpired) as error:
            return 127, f"{type(error).__name__}: {error}"
        return done.returncode, done.stdout if done.returncode == 0 else done.stdout + done.stderr


def now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")
