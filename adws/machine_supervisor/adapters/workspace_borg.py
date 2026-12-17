"""Local Borg storage with shared chunks and one published snapshot per request."""
from __future__ import annotations

import os
import re
from collections.abc import Callable
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from .runtime import child_env, run


class BorgWorkspaceStore:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.repository = root / "borg"

    def location(self, request_id: str) -> Path | None:
        marker = self.root / f"{request_id}.borg"
        if marker.is_symlink():
            raise RuntimeError("workspace snapshot reference is a symlink")
        return marker if marker.is_file() else None

    def store(self, folder: Path, verify_source: Callable[[], None]) -> Path:
        request_id = folder.name
        marker = self.root / f"{request_id}.borg"
        previous = self._name(marker) if self.location(request_id) else None
        name = f"{request_id}-{uuid4().hex}"
        try:
            self._borg("create", "--compression", "zstd,3", "--files-cache", "disabled",
                       self._archive(name), request_id, cwd=folder.parent)
            with TemporaryDirectory(prefix=".verify-", dir=self.root) as directory:
                stage = Path(directory)
                self._extract(name, stage)
                self._compare(folder, stage / request_id)
            verify_source()
        except (RuntimeError, OSError):
            # Cleanup after a failed compare is best effort. The prior reference still points at its snapshot.
            run(["/usr/bin/borg", "delete", self._archive(name)], 30, env=self._env())
            raise
        with TemporaryDirectory(prefix=".reference-", dir=self.root) as directory:
            path = Path(directory) / marker.name
            with path.open("x", encoding="ascii") as stream:
                os.fchmod(stream.fileno(), 0o600)
                stream.write(name + "\n")
                stream.flush()
                os.fsync(stream.fileno())
            path.replace(marker)
            fd = os.open(self.root, os.O_DIRECTORY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        if previous:
            self._borg("delete", self._archive(previous), cwd=self.root)
            self._borg("compact", str(self.repository), cwd=self.root)
        return marker

    def restore(self, marker: Path, root: Path) -> None:
        self._extract(self._name(marker), root)

    def _extract(self, name: str, root: Path) -> None:
        self._borg("extract", "--numeric-ids", self._archive(name), cwd=root)

    def _archive(self, name: str) -> str:
        return f"{self.repository}::{name}"

    @staticmethod
    def _name(marker: Path) -> str:
        name = marker.read_text(encoding="ascii").strip()
        if not re.fullmatch(re.escape(marker.stem) + r"-[0-9a-f]{32}", name):
            raise RuntimeError("invalid workspace snapshot reference")
        return name

    @staticmethod
    def _compare(original: Path, restored: Path) -> None:
        done = run(["/usr/bin/rsync", "-aHAXnic", "--delete", "--modify-window=-1",
                    "--", f"{original}/", f"{restored}/"], 300)
        if not done.ok or done.out:
            raise RuntimeError(f"workspace snapshot verification failed: {done.said[:350]}")

    def _borg(self, *args: str, cwd: Path) -> None:
        if self.repository.is_symlink() or not (self.repository / "config").is_file():
            raise RuntimeError("workspace Borg repository is unavailable")
        done = run(["/usr/bin/borg", "--lock-wait", "30", *args], 300, env=self._env(), cwd=str(cwd))
        if not done.ok:
            raise RuntimeError(f"borg {args[0]}: {done.said[:350]}")

    def _env(self) -> dict[str, str]:
        env = {key: value for key, value in child_env().items() if not key.startswith("BORG_")}
        # Keep this service's cache private and accounted for alongside the repository.
        env.update(BORG_CACHE_DIR=str(self.root / ".cache"), BORG_SECURITY_DIR=str(self.root / ".security"))
        return env
