from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from subprocess import run
from urllib.error import HTTPError

import pytest

from machine_supervisor.adapters.workspace_archive import WorkspaceArchive
from machine_supervisor.operations.workspace_retention import WorkspaceRetention


def request_id(number):
    return f"rq_{number:024x}"


def test_archive_verifies_and_restores_the_full_workspace(tmp_path):
    storage = WorkspaceArchive(tmp_path / "work", tmp_path / "archive")
    project = storage.work / request_id(1) / "agent_blocks"
    (project / ".git").mkdir(parents=True)
    (project / ".git/HEAD").write_text("ref: refs/heads/supervisor/test\n")
    (project / "untracked.bin").write_bytes(bytes(range(256)))
    (project / "untracked.bin").chmod(0o700)
    (project / "link").symlink_to("untracked.bin")
    (project / "hardlink").hardlink_to(project / "untracked.bin")
    (project / "empty").mkdir()
    folder = project.parent
    assert storage.archive(folder, 0) is None
    archive = storage.archive(folder, float("inf"))
    assert archive == storage.location(folder.name) and archive.stat().st_mode & 0o777 == 0o600
    assert not folder.exists()
    assert storage.restore(folder.name) == folder
    assert (project / "untracked.bin").read_bytes() == bytes(range(256))
    assert (project / "untracked.bin").stat().st_mode & 0o777 == 0o700
    assert (project / "hardlink").samefile(project / "untracked.bin")
    assert (project / "link").readlink() == Path("untracked.bin")
    assert (project / "empty").is_dir()
    assert (project / ".git/HEAD").read_text().startswith("ref: refs/")
    assert archive.exists()


def test_failed_archive_verification_leaves_the_original(tmp_path, monkeypatch):
    storage = WorkspaceArchive(tmp_path / "work", tmp_path / "archive")
    folder = storage.work / request_id(2)
    folder.mkdir(parents=True)
    (folder / "changes").write_text("keep this")
    tar = storage._tar

    def fail_compare(*args):
        if args[1] == "--compare":
            raise RuntimeError("verification failed")
        tar(*args)

    monkeypatch.setattr(storage, "_tar", fail_compare)
    with pytest.raises(RuntimeError, match="verification failed"):
        storage.archive(folder, float("inf"))
    assert (folder / "changes").read_text() == "keep this"
    assert storage.location(folder.name) is None


@pytest.mark.skipif(not Path("/usr/bin/borg").is_file(), reason="Borg is optional")
def test_borg_converts_tar_and_replaces_a_restored_workspace(tmp_path):
    storage = WorkspaceArchive(tmp_path / "work", tmp_path / "archive")
    folder = storage.work / request_id(3)
    folder.mkdir(parents=True)
    (folder / "changes").write_text("keep this")
    (folder / "hardlink").hardlink_to(folder / "changes")
    legacy = storage.archive(folder, float("inf"))
    repo = storage.borg.repository
    run(["/usr/bin/borg", "init", "--encryption=none", str(repo)], env=storage.borg._env(), check=True)

    marker = storage.compact_legacy(folder.name)
    assert marker == storage.location(folder.name)
    original_snapshot = marker.read_text()
    assert not legacy.exists()
    assert storage.restore(folder.name) == folder
    assert (folder / "hardlink").samefile(folder / "changes")
    assert (folder / "changes").read_text() == "keep this"
    (folder / "changes").write_text("new work")
    assert storage.archive(folder, float("inf")) == marker
    assert marker.read_text() != original_snapshot
    result = run(["/usr/bin/borg", "list", "--short", str(repo)], env=storage.borg._env(),
                 capture_output=True, text=True, check=True)
    assert result.stdout == marker.read_text()
    assert storage.restore(folder.name) == folder
    assert (folder / "hardlink").read_text() == "new work"


def test_archive_does_not_cross_a_mount_point(tmp_path, monkeypatch):
    storage = WorkspaceArchive(tmp_path / "work", tmp_path / "archive")
    folder = storage.work / request_id(2)
    (folder / "mount space").mkdir(parents=True)
    original = Path.read_text
    mount = str(folder / "mount space").replace(" ", r"\040")

    def read(path, *args, **kwargs):
        return (f"10 1 8:1 / {mount} rw - ext4 /dev/test rw\n" if path == Path("/proc/self/mountinfo")
                else original(path, *args, **kwargs))

    monkeypatch.setattr(Path, "read_text", read)
    with pytest.raises(RuntimeError, match="mount point"):
        storage.archive(folder, float("inf"))
    assert (folder / "mount space").is_dir()


def test_sweep_confirms_state_and_skips_active_busy_or_unknown_requests(tmp_path):
    now = datetime(2026, 12, 12, tzinfo=timezone.utc)
    old, closed, active, busy, unknown, recent, returned = [request_id(n) for n in range(7)]
    stale = dict(state="open", phase="blocked", child_tasks=[], last_progress_at=now.timestamp() - 2 * 86400)
    rows = {old: stale, active: {**stale, "child_tasks": [{"state": "running"}]}, busy: stale,
            recent: {**stale, "last_progress_at": now.timestamp()}, returned: stale}
    calls, saved = [], []

    class Source:
        def summaries(self):
            return [dict(row, request_id=key) for key, row in rows.items()]

        def request(self, key):
            calls.append(key)
            if key == unknown:
                raise HTTPError("https://example.invalid", 404, "not found", {}, None)
            row = ({"state": "completed", "child_tasks": []} if key == closed else
                   {**stale, "phase": "recovering"} if key == returned else rows[key])
            return dict(row, request_id=key)

    class Storage:
        def folders(self):
            return [tmp_path / key for key in (old, closed, active, busy, unknown, recent, returned)]

        def archive(self, folder, untouched_since):
            saved.append(folder.name)
            return tmp_path / f"{folder.name}.tar.gz"

    class Lock:
        @contextmanager
        def hold(self, name):
            yield name != f"request-{busy}"

    class Clock:
        def now(self):
            return now

    class Log:
        def line(self, text):
            pass

    operation = WorkspaceRetention(Source(), Storage(), tmp_path / "sweep", Lock(), Clock(), Log())
    assert operation.run() == ([old, closed], [])
    assert calls == [old, closed, unknown, returned]
    assert operation.run() == ([], [])
    assert saved == [old, closed]
