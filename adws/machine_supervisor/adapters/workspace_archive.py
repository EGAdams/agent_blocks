"""Keep request work on local disk, with a verified cold copy before removing a checkout."""
from __future__ import annotations

import os
import re
import stat
from collections.abc import Callable
from pathlib import Path
from tempfile import TemporaryDirectory

from .runtime import child_env, run
from .workspace_borg import BorgWorkspaceStore

REQUEST_ID = re.compile(r"rq_[0-9a-f]{24}")


class WorkspaceArchive:
    def __init__(self, work: Path, archive: Path) -> None:
        self.work, self._archive = work, archive
        self.borg = BorgWorkspaceStore(archive)

    def folders(self) -> list[Path]:
        if not self.work.is_dir() or self.work.is_symlink():
            return []
        return sorted(folder for folder in self.work.iterdir() if REQUEST_ID.fullmatch(folder.name)
                      and not folder.is_symlink() and folder.is_dir())

    def location(self, request_id: str) -> Path | None:
        if not REQUEST_ID.fullmatch(request_id) or self._archive.is_symlink():
            return None
        return self.borg.location(request_id) or self._legacy(request_id)

    def _legacy(self, request_id: str) -> Path | None:
        path = self._archive / f"{request_id}.tar.gz"
        return path if path.is_file() and not path.is_symlink() else None

    def archive(self, folder: Path, untouched_since: float) -> Path | None:
        """Caller holds the request lock. Leave recently changed trees and special files in place."""
        before = self._snapshot(folder)
        if any(max(entry[-2:]) > untouched_since * 1_000_000_000 for entry in before.values()):
            return None
        self._ensure_private()

        def verify_source() -> None:
            if before != self._snapshot(folder):
                raise RuntimeError("workspace changed during archival")

        if self.borg.repository.exists() or self.borg.repository.is_symlink():
            target = self.borg.store(folder, verify_source)
        else:
            target = self._save_tar(folder, verify_source)
        # Rename first. An interrupted removal can only leave a hidden retired copy beside the verified archive.
        with TemporaryDirectory(prefix=f".retired-{folder.name}-", dir=self.work) as retired:
            folder.rename(Path(retired) / folder.name)
            self._sync_directory(self.work)
        return target

    def _ensure_private(self) -> None:
        self._archive.mkdir(mode=0o700, parents=True, exist_ok=True)
        if self._archive.is_symlink() or self._archive.stat().st_mode & 0o077:
            raise RuntimeError("workspace archive directory must be private")

    def _save_tar(self, folder: Path, verify_source: Callable[[], None]) -> Path:
        target = self._archive / f"{folder.name}.tar.gz"
        with TemporaryDirectory(dir=self._archive, prefix=f".{folder.name}.") as temporary:
            path = Path(temporary) / target.name
            self._tar(path, "--create", self.work, folder.name)
            self._tar(path, "--compare", self.work)
            verify_source()
            with path.open("rb") as stream:
                os.fchmod(stream.fileno(), 0o600)
                os.fsync(stream.fileno())
            os.replace(path, target)
            self._sync_directory(self._archive)
        return target

    def compact_legacy(self, request_id: str) -> Path | None:
        """Caller holds the request lock. Replace a tar only after a verified Borg restore."""
        if not REQUEST_ID.fullmatch(request_id):
            return None
        self._ensure_private()
        source = self._legacy(request_id)
        if source is None:
            return None
        with TemporaryDirectory(dir=self._archive, prefix=".convert-") as staging:
            root = Path(staging)
            self._tar(source, "--extract", root, "--", request_id)
            target = self.borg.location(request_id)
            if target:
                with TemporaryDirectory(dir=self._archive, prefix=".verify-") as restored:
                    self.borg.restore(target, Path(restored))
                    self._tar(source, "--compare", Path(restored))
            else:
                target = self.borg.store(root / request_id, lambda: self._tar(source, "--compare", root))
        source.unlink()
        self._sync_directory(self._archive)
        return target

    def restore(self, request_id: str) -> Path | None:
        """Restore into a temporary directory before publishing the workspace. Keep the compressed copy."""
        path = self.location(request_id)
        if path is None:
            return None
        folder = self.work / request_id
        if folder.is_symlink() or self.work.is_symlink():
            raise RuntimeError("refusing to restore through a workspace symlink")
        if folder.exists():
            if not folder.is_dir():
                raise RuntimeError("workspace path already exists and is not a directory")
            return folder
        self.work.mkdir(mode=0o700, parents=True, exist_ok=True)
        with TemporaryDirectory(prefix=f".restore-{request_id}-", dir=self.work) as staging:
            root = Path(staging)
            if path.suffix == ".borg":
                self.borg.restore(path, root)
            else:
                self._tar(path, "--extract", root, "--", request_id)
                self._tar(path, "--compare", root)
            if not (root / request_id).is_dir() or (root / request_id).is_symlink():
                raise RuntimeError("archive did not restore a request directory")
            (root / request_id).rename(folder)
            self._sync_directory(self.work)
        return folder

    @staticmethod
    def _snapshot(folder: Path) -> dict[Path, tuple[int, ...]]:
        found = {folder: folder.lstat()}
        if not stat.S_ISDIR(found[folder].st_mode):
            raise RuntimeError("workspace moved or became a symlink")
        # Recursive removal must not cross a mount, including a same-device bind mount.
        root = folder.resolve()
        for entry in Path("/proc/self/mountinfo").read_text().splitlines():
            mount = Path(re.sub(r"\\([0-7]{3})", lambda match: chr(int(match[1], 8)), entry.split()[4]))
            if mount.is_relative_to(root):
                raise RuntimeError("workspace contains a mount point")

        def visit(parent: Path) -> None:
            with os.scandir(parent) as entries:
                for entry in entries:
                    path = Path(entry.path)
                    info = found[path] = entry.stat(follow_symlinks=False)
                    if stat.S_ISDIR(info.st_mode):
                        visit(path)
                    elif not stat.S_ISREG(info.st_mode) and not stat.S_ISLNK(info.st_mode):
                        raise RuntimeError("workspace contains an open socket or special file")
        visit(folder)
        # Reads during archive creation can change atime. Compare the other fields.
        return {path: (*info[:7], info.st_mtime_ns, info.st_ctime_ns) for path, info in found.items()}

    @staticmethod
    def _tar(path: Path, action: str, root: Path, *args: str) -> None:
        done = run(["/usr/bin/tar", action, "--file", str(path), "--directory", str(root),
                    "--use-compress-program=/usr/bin/gzip -1", "--acls", "--xattrs", *args],
                   300, env=child_env({"TAR_OPTIONS": ""}))
        if not done.ok:
            raise RuntimeError(f"tar {action}: {done.said[:350]}")

    @staticmethod
    def _sync_directory(folder: Path) -> None:
        fd = os.open(folder, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
