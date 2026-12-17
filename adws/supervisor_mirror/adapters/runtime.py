"""IProcessTable over /proc, IClock, and the state file with its lock."""
from __future__ import annotations

import contextlib
import fcntl
import os
import time
from pathlib import Path

from ..models import MirrorState


class ProcProcesses:
    def running(self, pid: int) -> bool:
        try:
            return b"adw_machine_" in Path(f"/proc/{pid}/cmdline").read_bytes()
        except OSError:
            return False


class SystemClock:
    def now(self) -> float:
        return time.time()


class FileStateStore:
    """Written whole and swapped in, so a stop half-way leaves the last good state."""

    def __init__(self, folder: Path) -> None:
        self._path, self._lock = folder / "mirror_state.json", folder / "mirror.lock"

    def load(self) -> MirrorState:
        try:
            return MirrorState.model_validate_json(self._path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return MirrorState()

    def save(self, state: MirrorState) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        fresh = self._path.with_suffix(".new")
        fresh.write_text(state.model_dump_json(indent=1), encoding="utf-8")
        os.replace(fresh, self._path)

    @contextlib.contextmanager
    def only_one(self):
        self._lock.parent.mkdir(parents=True, exist_ok=True)
        with open(self._lock, "a") as stream:
            try:
                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                yield False
                return
            yield True                                           # closing the file lets the lock go
